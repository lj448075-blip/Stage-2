"""后台异步任务：合同文本解析。

该模块在 FastAPI BackgroundTasks 中运行，独立于请求生命周期。
直接使用 core 模块创建自己的 DB/Redis 连接。
"""

import asyncio
import logging
import traceback
from datetime import datetime, timezone

from redis.asyncio import Redis
from sqlalchemy import select

from app.core.config import settings
from app.core.database import async_session_factory
from app.core.redis import get_redis_pool
from app.models.contract import Contract
from app.services.ocr_service import OCRService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

# Redis 状态 key 过期时间：24 小时后自动清理
_STATUS_TTL = 86400


async def parse_contract_task(
    contract_id: str, file_path: str, file_type: str
) -> None:
    """后台解析合同文本：设置状态、提取文本、写入结果。

    Args:
        contract_id: 合同 UUID
        file_path: DB 中存储的相对文件路径
        file_type: "docx" | "pdf" | "image"
    """
    redis = Redis(connection_pool=get_redis_pool())
    status_key = f"contract:parse:{contract_id}"
    absolute_path = str(StorageService.get_absolute_path(file_path))

    async with async_session_factory() as db:
        try:
            # 短暂等待确保主事务已提交（BackgroundTasks 可能与依赖清理存在竞态）
            await asyncio.sleep(0.5)

            # 重试获取合同记录（避免竞态条件）
            contract = None
            for attempt in range(5):
                contract = await db.scalar(
                    select(Contract).where(Contract.id == contract_id)
                )
                if contract is not None:
                    break
                await asyncio.sleep(0.5)
            if contract is None:
                logger.warning("后台任务: 合同 %s 不存在", contract_id)
                return

            contract.status = "parsing"
            await db.commit()

            await redis.hset(
                status_key,
                mapping={
                    "status": "parsing",
                    "started_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            await redis.expire(status_key, _STATUS_TTL)

            # ── 重试提取 ──
            ocr_service = OCRService.get_instance()
            parsed_text: str = ""
            last_error: str | None = None

            for attempt in range(settings.OCR_MAX_RETRIES + 1):
                try:
                    parsed_text = await asyncio.wait_for(
                        ocr_service.extract_text(absolute_path, file_type),
                        timeout=settings.OCR_TIMEOUT_SECONDS,
                    )
                    last_error = None
                    break
                except asyncio.TimeoutError:
                    last_error = f"解析超时（{settings.OCR_TIMEOUT_SECONDS}秒）"
                    logger.warning(
                        "合同 %s 解析超时 (attempt %d/%d)",
                        contract_id,
                        attempt + 1,
                        settings.OCR_MAX_RETRIES + 1,
                    )
                    if attempt < settings.OCR_MAX_RETRIES:
                        await redis.hset(
                            status_key,
                            mapping={"status": "parsing", "retry": str(attempt + 1)},
                        )
                except Exception:
                    tb = traceback.format_exc()
                    last_error = "合同文件解析失败，请确保文件格式正确或联系客服"
                    logger.error(
                        "合同 %s 提取异常 (attempt %d/%d):\n%s",
                        contract_id,
                        attempt + 1,
                        settings.OCR_MAX_RETRIES + 1,
                        tb,
                    )
                    if attempt < settings.OCR_MAX_RETRIES:
                        await redis.hset(
                            status_key,
                            mapping={"status": "parsing", "retry": str(attempt + 1)},
                        )

            # ── 写回结果 ──
            contract = await db.scalar(
                select(Contract).where(Contract.id == contract_id)
            )

            if last_error is None:
                if contract:
                    contract.parsed_text = parsed_text
                    contract.status = "pending_review"
                    await db.commit()

                await redis.hset(
                    status_key,
                    mapping={
                        "status": "pending_review",
                        "completed_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
                await redis.expire(status_key, _STATUS_TTL)
                logger.info("合同 %s 解析完成, 文本长度 %d", contract_id, len(parsed_text))
            else:
                if contract:
                    contract.status = "review_failed"
                    await db.commit()

                # 使用面向用户的错误信息
                error_summary = last_error
                await redis.hset(
                    status_key,
                    mapping={
                        "status": "failed",
                        "error": error_summary,
                        "failed_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
                await redis.expire(status_key, _STATUS_TTL)
                logger.error("合同 %s 解析失败: %s", contract_id, error_summary)

        except Exception:
            logger.exception("合同 %s 后台任务异常", contract_id)
            try:
                await redis.hset(
                    status_key,
                    mapping={
                        "status": "failed",
                        "error": "系统内部错误",
                        "failed_at": datetime.now(timezone.utc).isoformat(),
                    },
                )
                await redis.expire(status_key, _STATUS_TTL)
            except Exception:
                pass
        finally:
            await redis.aclose()
