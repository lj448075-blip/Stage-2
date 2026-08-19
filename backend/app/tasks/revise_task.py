"""后台异步任务：AI 合同智能修改。

在 FastAPI BackgroundTasks 中运行，通过 Redis 向前端推送实时进度。
"""

import asyncio
import json
import logging
import time
import traceback
from datetime import datetime, timezone

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.constants import REVISE_STAGES, REVISE_STATUS_TTL
from app.core.database import async_session_factory
from app.core.redis import get_redis_pool
from app.models.contract import Contract
from app.models.review import ReviewResult
from app.services.dify_service import DifyService
from app.services.review_service import ReviewService

logger = logging.getLogger(__name__)


async def revise_contract_task(
    contract_id: str,
) -> None:
    """后台 AI 合同智能修改任务。

    生命周期：
        pending → analyzing → revising → comparing → done/failed
    """
    redis = Redis(connection_pool=get_redis_pool())
    status_key = f"contract:revise:{contract_id}"

    async with async_session_factory() as db:
        try:
            await asyncio.sleep(0.5)

            contract = await _get_contract(db, contract_id)
            if contract is None:
                return

            if not contract.parsed_text:
                await _fail(redis, status_key, "合同文本为空，无法修改")
                return

            r_svc = ReviewService(db)
            latest_review = await r_svc.get_latest_review(contract_id)
            if latest_review is None or latest_review.status != "done":
                await _fail(redis, status_key, "合同尚未完成审核，无法进行智能修改")
                return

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
                }
                for r in risk_items
            ]

            started_at = time.monotonic()

            # ── 阶段 1: 分析风险条款 ──
            await _update_stage(redis, status_key, "analyzing")
            await asyncio.sleep(0.8)

            # ── 阶段 2: AI 智能修改 ──
            await _update_stage(redis, status_key, "revising")

            last_error: Exception | None = None
            revise_output = None
            for attempt in range(2):
                try:
                    revise_output = await DifyService.revise_contract(
                        contract_text=contract.parsed_text,
                        risk_items=risk_dicts,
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
                raise last_error

            # ── 阶段 3: 生成修改对比 ──
            await _update_stage(redis, status_key, "comparing")
            await asyncio.sleep(0.5)

            # ── 写入结果 ──
            duration = int(time.monotonic() - started_at)
            result_data = {
                "contract_id": contract_id,
                "original_text": contract.parsed_text,
                "revised_text": revise_output.get("revised_text", contract.parsed_text),
                "revision_summary": revise_output.get("revision_summary", ""),
                "changed_items": revise_output.get("changed_items", []),
                "duration_seconds": duration,
            }

            await redis.hset(
                status_key,
                mapping={
                    "status": "done",
                    "stage": REVISE_STAGES["done"],
                    "result": json.dumps(result_data, ensure_ascii=False),
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            await redis.expire(status_key, REVISE_STATUS_TTL)
            logger.info(
                "合同 %s AI 修改完成, %d 处修改, 耗时 %ds",
                contract_id,
                len(result_data["changed_items"]),
                duration,
            )

        except Exception:
            logger.exception("合同 %s AI 修改任务异常", contract_id)
            await _fail(
                redis,
                status_key,
                traceback.format_exc().strip().split("\n")[-1] or "系统内部错误",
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


async def _update_stage(
    redis: Redis,
    status_key: str,
    stage: str,
) -> None:
    await redis.hset(
        status_key,
        mapping={"status": stage, "stage": REVISE_STAGES.get(stage, stage)},
    )
    await redis.expire(status_key, REVISE_STATUS_TTL)


async def _fail(
    redis: Redis,
    status_key: str,
    error_message: str,
) -> None:
    try:
        await redis.hset(
            status_key,
            mapping={
                "status": "failed",
                "stage": REVISE_STAGES["failed"],
                "error": error_message,
                "failed_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        await redis.expire(status_key, REVISE_STATUS_TTL)
    except Exception:
        pass
