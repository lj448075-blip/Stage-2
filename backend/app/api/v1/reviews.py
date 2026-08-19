import os
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from fastapi.responses import FileResponse
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis
from app.core.config import settings
from app.core.constants import REVIEW_STAGES, REVISE_STAGES
from app.core.exceptions import AppException, NotFoundException
from app.middleware.rate_limit import _RATE_LIMITS, rate_limit_response
from app.models.review import RiskItem
from app.models.user import User
from app.schemas.review import (
    ReviewResponse,
    ReviewStatusResponse,
    ReviewSummaryResponse,
    RiskItemResponse,
    RiskItemStatusUpdate,
)
from pydantic import BaseModel
from app.services.contract_service import ContractService
from app.services.pdf_service import PdfService
from app.services.review_service import ReviewService
from app.tasks.review_task import review_contract_task

router = APIRouter()


# ── 触发审核 ─────────────────────────────────────────────────────


@router.post("/contracts/{contract_id}/review", response_model=ReviewResponse, status_code=202)
async def start_review(
    contract_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """对指定合同发起 AI 审核。

    返回 202 表示审核已加入后台队列，前端应开始轮询状态端点。

    注意：AI 审核受套餐额度限制，管理员不受限制。
    """
    c_svc = ContractService(db)
    contract = await c_svc.get_contract(contract_id, current_user.id)

    if not contract.parsed_text:
        raise AppException(
            "合同尚未解析完成，无法审核",
            status_code=400,
            error_code="CONTRACT_NOT_PARSED",
        )

    if contract.status == "reviewing":
        raise AppException(
            "合同正在审核中，请等待审核完成",
            status_code=409,
            error_code="REVIEW_IN_PROGRESS",
        )

    # 校验审核额度（管理员不受限制）
    await c_svc.check_and_get_quota(current_user)

    # 创建审核记录
    r_svc = ReviewService(db)
    review = await r_svc.create_review(contract_id)

    # 更新合同状态
    contract.status = "reviewing"

    # 消耗审核额度（管理员不消耗）
    await c_svc.increment_quota_used(current_user)

    # 显式提交（后台任务需要读到已提交的记录）
    await db.commit()

    # 入队后台审核任务
    background_tasks.add_task(
        review_contract_task,
        contract_id=contract_id,
        review_id=review.id,
    )

    # 带上 risk_items 空列表
    # 用 to_dict 避免 Session 懒加载问题
    return ReviewResponse(
        id=review.id,
        contract_id=review.contract_id,
        status=review.status,
        risk_items=[],
        created_at=review.created_at,
    )


# ── 审核进度轮询 ─────────────────────────────────────────────────


@router.get("/contracts/{contract_id}/review/status", response_model=ReviewStatusResponse)
async def get_review_status(
    contract_id: str,
    request: Request,
    redis: Redis = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """轮询审核进度 — 前端每 4s 调用一次。

    从 Redis 读取后台任务写入的实时阶段状态。
    """
    # 轮询端点限流: 每用户 120次/分钟
    max_req, window = _RATE_LIMITS["polling"]
    result = await rate_limit_response(request, "polling", current_user.id, max_req, window)
    if result is not None:
        return result

    c_svc = ContractService(db)
    contract = await c_svc.get_contract(contract_id, current_user.id)

    status_key = f"contract:review:{contract_id}"
    redis_status = await redis.hgetall(status_key)

    if not redis_status:
        # 检查 DB 中是否有已完成/失败的审核
        r_svc = ReviewService(db)
        latest = await r_svc.get_latest_review(contract_id)
        if latest is not None and latest.status in ("done", "failed"):
            return ReviewStatusResponse(
                contract_id=contract_id,
                review_id=latest.id,
                status=latest.status,
                stage=REVIEW_STAGES.get(latest.status, latest.status),
                error_message=latest.overall_assessment if latest.status == "failed" else None,
            )
        return ReviewStatusResponse(
            contract_id=contract_id,
            status="pending",
            stage=REVIEW_STAGES["pending"],
        )

    return ReviewStatusResponse(
        contract_id=contract_id,
        review_id=redis_status.get("review_id"),
        status=redis_status.get("status", "pending"),
        stage=redis_status.get("stage", REVIEW_STAGES.get(redis_status.get("status", ""), "")),
        error_message=redis_status.get("error"),
    )


# ── 审核结果 ─────────────────────────────────────────────────────


@router.get("/contracts/{contract_id}/reviews", response_model=list[ReviewSummaryResponse])
async def list_reviews(
    contract_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取合同的所有历史审核记录（摘要，不含风险详情）。"""
    c_svc = ContractService(db)
    await c_svc.get_contract(contract_id, current_user.id)

    r_svc = ReviewService(db)
    reviews = await r_svc.get_reviews_for_contract(contract_id)

    result: list[ReviewSummaryResponse] = []
    for r in reviews:
        risk_items = await r_svc.get_risk_items(r.id)
        counts = ReviewService.count_by_level(risk_items)
        result.append(
            ReviewSummaryResponse(
                id=r.id,
                contract_id=r.contract_id,
                status=r.status,
                duration_seconds=r.duration_seconds,
                overall_assessment=r.overall_assessment,
                risk_count_high=counts.get("high", 0),
                risk_count_medium=counts.get("medium", 0),
                risk_count_low=counts.get("low", 0),
                created_at=r.created_at,
            )
        )
    return result


@router.get("/reviews/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取单次审核的完整详情（含所有风险条目）。"""
    r_svc = ReviewService(db)
    review = await r_svc.get_review(review_id)

    # 所有权校验：通过相同用户 ID 的 contract 间接校验
    c_svc = ContractService(db)
    await c_svc.get_contract(review.contract_id, current_user.id)

    risk_items = await r_svc.get_risk_items(review.id)

    return ReviewResponse(
        id=review.id,
        contract_id=review.contract_id,
        status=review.status,
        duration_seconds=review.duration_seconds,
        overall_assessment=review.overall_assessment,
        risk_items=[
            RiskItemResponse.model_validate(item) for item in risk_items
        ],
        created_at=review.created_at,
    )


# ── 风险条目操作 ─────────────────────────────────────────────────


@router.patch("/reviews/risk-items/{risk_item_id}", response_model=RiskItemResponse)
async def update_risk_item_status(
    risk_item_id: str,
    body: RiskItemStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新单条风险的标记状态 + 用户备注。"""
    r_svc = ReviewService(db)

    # 所有权校验：链路 risk_item → review → contract → user_id
    item = await db.scalar(select(RiskItem).where(RiskItem.id == risk_item_id))
    if item is None:
        raise NotFoundException("风险条目不存在")

    review = await r_svc.get_review(item.review_result_id)
    c_svc = ContractService(db)
    await c_svc.get_contract(review.contract_id, current_user.id)

    # 更新
    await r_svc.update_risk_item_status(risk_item_id, body)

    # 重新读取返回
    updated = await db.scalar(select(RiskItem).where(RiskItem.id == risk_item_id))
    return RiskItemResponse.model_validate(updated)


# ── PDF 报告下载 ─────────────────────────────────────────────────


@router.get("/contracts/{contract_id}/report")
async def download_report(
    contract_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """生成并下载合同审核报告的 PDF 文件。"""
    c_svc = ContractService(db)
    contract = await c_svc.get_contract(contract_id, current_user.id)

    r_svc = ReviewService(db)
    latest_review = await r_svc.get_latest_review(contract_id)
    if latest_review is None or latest_review.status != "done":
        raise AppException(
            "合同尚未完成审核，无法生成报告",
            status_code=400,
            error_code="REVIEW_NOT_DONE",
        )

    risk_items = await r_svc.get_risk_items(latest_review.id)
    risk_dicts = [
        {
            "risk_level": r.risk_level,
            "risk_type": r.risk_type,
            "description": r.description,
            "original_text": r.original_text,
            "legal_basis": r.legal_basis,
            "suggestion": r.suggestion,
            "suggested_clause": r.suggested_clause,
            "user_status": r.user_status,
            "user_note": r.user_note,
        }
        for r in risk_items
    ]

    # 输出文件名
    date_str = contract.signed_date.strftime("%Y%m%d") if contract.signed_date else datetime.now(timezone.utc).strftime("%Y%m%d")
    safe_name = "".join(c for c in contract.name if c.isalnum() or c in "._- ")[:50]
    filename = f"{safe_name}_{date_str}_审核报告.pdf"

    # 输出路径
    output_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        settings.UPLOAD_DIR,
        "reports",
    )
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"{latest_review.id}.pdf")

    await PdfService.generate_review_report(
        contract_name=contract.name,
        contract_type=contract.type,
        review_data={
            "id": latest_review.id,
            "duration_seconds": latest_review.duration_seconds,
            "overall_assessment": latest_review.overall_assessment,
            "created_at": latest_review.created_at.isoformat() if latest_review.created_at else None,
        },
        risk_items=risk_dicts,
        output_path=output_path,
    )

    return FileResponse(
        path=output_path,
        filename=filename,
        media_type="application/pdf",
    )


# ── AI 智能修改合同 ──────────────────────────────────────────────


@router.post("/contracts/{contract_id}/revise", status_code=202)
async def start_revise(
    contract_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
):
    """触发 AI 智能修改合同（异步模式）。

    返回 202 表示修改任务已启动，前端应开始轮询状态端点。
    """
    from app.tasks.revise_task import revise_contract_task

    c_svc = ContractService(db)
    contract = await c_svc.get_contract(contract_id, current_user.id)

    if not contract.parsed_text:
        raise AppException(
            "合同文本尚未解析完成，无法修改",
            status_code=400,
            error_code="CONTRACT_NOT_PARSED",
        )

    r_svc = ReviewService(db)
    latest_review = await r_svc.get_latest_review(contract_id)
    if latest_review is None or latest_review.status != "done":
        raise AppException(
            "合同尚未完成审核，无法进行智能修改",
            status_code=400,
            error_code="REVIEW_NOT_DONE",
        )

    status_key = f"contract:revise:{contract_id}"
    existing = await redis.hgetall(status_key)
    if existing and existing.get("status") in ("pending", "analyzing", "revising", "comparing"):
        raise AppException(
            "合同正在修改中，请等待修改完成",
            status_code=409,
            error_code="REVISE_IN_PROGRESS",
        )

    await redis.hset(
        status_key,
        mapping={
            "status": "pending",
            "stage": REVISE_STAGES["pending"],
        },
    )
    from app.core.constants import REVISE_STATUS_TTL
    await redis.expire(status_key, REVISE_STATUS_TTL)

    background_tasks.add_task(
        revise_contract_task,
        contract_id=contract_id,
    )

    return {
        "contract_id": contract_id,
        "status": "pending",
        "stage": REVISE_STAGES["pending"],
    }


@router.get("/contracts/{contract_id}/revise/status")
async def get_revise_status(
    contract_id: str,
    request: Request,
    redis: Redis = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """轮询 AI 修改进度 — 前端每 3s 调用一次。

    从 Redis 读取后台任务写入的实时阶段状态。
    当 status 为 done 时，同时返回 result 数据。
    """
    max_req, window = _RATE_LIMITS["polling"]
    result = await rate_limit_response(request, "polling", current_user.id, max_req, window)
    if result is not None:
        return result

    c_svc = ContractService(db)
    await c_svc.get_contract(contract_id, current_user.id)

    status_key = f"contract:revise:{contract_id}"
    redis_status = await redis.hgetall(status_key)

    if not redis_status:
        return {
            "contract_id": contract_id,
            "status": "idle",
            "stage": "未开始修改",
        }

    status = redis_status.get("status", "pending")
    stage = redis_status.get("stage", REVISE_STAGES.get(status, status))

    response_data = {
        "contract_id": contract_id,
        "status": status,
        "stage": stage,
    }

    if status == "failed":
        response_data["error_message"] = redis_status.get("error", "修改失败")

    if status == "done":
        import json
        result_str = redis_status.get("result", "")
        if result_str:
            try:
                response_data["result"] = json.loads(result_str)
            except json.JSONDecodeError:
                pass

    return response_data


class ApplyRevisionRequest(BaseModel):
    revised_text: str


@router.post("/contracts/{contract_id}/apply-revision")
async def apply_revision(
    contract_id: str,
    body: ApplyRevisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """将 AI 修改后的内容应用为新版本。

    会创建一个新的合同版本（version +1），并将修改后的文本保存为当前版本。
    """
    c_svc = ContractService(db)

    # 更新合同内容，同时自动递增版本号并创建版本历史记录
    result = await c_svc.update_contract_content(contract_id, current_user.id, body.revised_text)

    await db.commit()

    return {
        "message": "已应用修改，创建新版本",
        "version": result.get("version"),
        "contract_id": contract_id,
    }

