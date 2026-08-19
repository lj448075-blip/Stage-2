"""后台异步任务：AI 合同审核。

在 FastAPI BackgroundTasks 中运行，通过 Redis 向前端推送实时进度。
"""

import asyncio
import logging
import time
import traceback
from datetime import datetime, timezone

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.constants import REVIEW_STAGES, REVIEW_STATUS_TTL
from app.core.database import async_session_factory
from app.core.redis import get_redis_pool
from app.models.contract import Contract
from app.models.review import ReviewResult
from app.services.dify_service import DifyService
from app.services.review_service import ReviewService

logger = logging.getLogger(__name__)


async def review_contract_task(
    contract_id: str,
    review_id: str,
) -> None:
    """后台 AI 合同审核任务。

    生命周期：
        pending → segmenting → identifying → matching_law → generating → done/failed
    """
    redis = Redis(connection_pool=get_redis_pool())
    status_key = f"contract:review:{contract_id}"

    async with async_session_factory() as db:
        try:
            await asyncio.sleep(0.5)  # 等主事务提交

            # 获取合同和审核记录
            contract = await _get_contract(db, contract_id)
            review = await _get_review(db, review_id)
            if contract is None or review is None:
                return

            if not contract.parsed_text:
                await _fail(redis, status_key, db, review, "合同文本为空，无法审核")
                return

            svc = ReviewService(db)
            started_at = time.monotonic()

            # ── 阶段 1: 条款分段 ──
            await _update_stage(redis, status_key, db, review, "segmenting")

            # ── 阶段 2: 风险识别 ──
            await _update_stage(redis, status_key, db, review, "identifying")

            # ── 阶段 3: 法条匹配 ──
            await _update_stage(redis, status_key, db, review, "matching_law")

            # ── 阶段 4: 生成建议 ──
            await _update_stage(redis, status_key, db, review, "generating")

            # ── 执行 Dify 审核 ──
            #    重试一次（排除网络瞬时错误）
            last_error: Exception | None = None
            review_output = None
            for attempt in range(2):
                try:
                    review_output = await DifyService.run_review(
                        contract_text=contract.parsed_text,
                        contract_type=contract.type,
                        contract_name=contract.name,
                    )
                    last_error = None
                    break
                except RuntimeError as e:
                    last_error = e
                    if attempt < 1:
                        await asyncio.sleep(2)
                        continue

            if last_error is not None:
                raise last_error  # 重试后仍失败

            # ── 写入结果 ──
            duration = int(time.monotonic() - started_at)
            overall = review_output.get("overall_assessment", "")
            items = review_output.get("risk_items", [])

            await svc.complete_review(review_id, overall, items, duration)

            # 同步更新合同状态
            contract.status = "review_done"
            await db.commit()

            await redis.hset(
                status_key,
                mapping={
                    "review_id": review_id,
                    "status": "done",
                    "stage": REVIEW_STAGES["done"],
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            await redis.expire(status_key, REVIEW_STATUS_TTL)
            logger.info(
                "合同 %s 审核完成, %d 条风险, 耗时 %ds",
                contract_id,
                len(items),
                duration,
            )

        except Exception:
            logger.exception("合同 %s 审核任务异常", contract_id)
            await _fail(
                redis,
                status_key,
                db,
                None,
                traceback.format_exc().strip().split("\n")[-1] or "系统内部错误",
                review_id=review_id,
            )

        finally:
            await redis.aclose()


# ── 内部辅助 ────────────────────────────────────────────────────


async def _get_contract(db: AsyncSession, contract_id: str) -> Contract | None:
    for _ in range(5):
        c = await db.scalar(select(Contract).where(Contract.id == contract_id))
        if c is not None:
            return c
        await asyncio.sleep(0.5)
    return None


async def _get_review(db: AsyncSession, review_id: str) -> ReviewResult | None:
    for _ in range(5):
        r = await db.scalar(select(ReviewResult).where(ReviewResult.id == review_id))
        if r is not None:
            return r
        await asyncio.sleep(0.5)
    return None


async def _update_stage(
    redis: Redis,
    status_key: str,
    db: AsyncSession,
    review: ReviewResult,
    stage: str,
) -> None:
    review.status = stage
    await db.commit()
    await redis.hset(
        status_key,
        mapping={"review_id": review.id, "status": stage, "stage": REVIEW_STAGES.get(stage, stage)},
    )
    await redis.expire(status_key, REVIEW_STATUS_TTL)


async def _fail(
    redis: Redis,
    status_key: str,
    db: AsyncSession,
    review: ReviewResult | None,
    error_message: str,
    *,
    review_id: str | None = None,
) -> None:
    try:
        if review is not None:
            review.status = "failed"
            review.overall_assessment = error_message
        elif review_id is not None:
            svc = ReviewService(db)
            await svc.fail_review(review_id, error_message)
        await db.commit()
    except Exception:
        logger.exception("记录审核失败状态时异常")

    try:
        await redis.hset(
            status_key,
            mapping={
                "status": "failed",
                "stage": REVIEW_STAGES["failed"],
                "error": error_message,
                "review_id": review.id if review else (review_id or ""),
                "failed_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        await redis.expire(status_key, REVIEW_STATUS_TTL)
    except Exception:
        pass
