"""阿里云号码认证服务（Dypnsapi）封装 — 短信验证码发送与校验。

核心流程：
1. 前端调用 /auth/send-sms-code，传入 phone_number
2. sms_service 调用阿里云 SendSmsVerifyCode API 发送验证码
3. 验证码 + 过期时间存入 Redis
4. 前端提交时调用 /auth/login/sms 或 /users/me/bind-phone
5. sms_service 从 Redis 取出验证码校验

安全措施：
- 单号码 60s 内仅允许发送一次（SMSSendRateLimiter）
- 单号码每日上限 10 条
- 验证码 5 分钟过期
- 验证码校验 5 次失败后作废
"""

import hashlib
import hmac
import json
import logging
import random
import time
from base64 import b64encode
from datetime import datetime, timezone
from urllib.parse import quote

from redis.asyncio import Redis

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.redis import get_redis_pool

logger = logging.getLogger(__name__)


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha1).digest()


class SmsService:
    """阿里云短信验证码服务。

    优先使用阿里云 SDK（alibabacloud_dypnsapi20170525）；若 SDK 不可用
    或 AK 未配置，自动降级为控制台输出 + Redis 存储（开发模式）。
    """

    _SDK_AVAILABLE: bool | None = None

    @staticmethod
    def generate_code(length: int = 6) -> str:
        """生成 6 位数字验证码。"""
        return "".join(str(random.randint(0, 9)) for _ in range(length))

    @staticmethod
    async def send_verification_code(phone_number: str) -> dict | None:
        """向指定手机号发送短信验证码。

        返回 dict 包含阿里云响应（开发模式下返回 None）。
        验证码自动写入 Redis，5 分钟过期。
        """
        phone = phone_number.strip()
        if not phone or len(phone) < 11:
            raise AppException("手机号格式不正确", status_code=400, error_code="INVALID_PHONE")

        pool = get_redis_pool()
        redis = Redis(connection_pool=pool)
        try:
            # 频控：单号码 60s 内仅允许发送一次
            rate_key = f"sms:rate:{phone}"
            if await redis.exists(rate_key):
                ttl = await redis.ttl(rate_key)
                raise AppException(
                    f"验证码已发送，请 {ttl} 秒后再试",
                    status_code=429,
                    error_code="SMS_RATE_LIMIT",
                )

            # 单号码每日上限 10 条
            daily_key = f"sms:daily:{phone}"
            daily_count = await redis.get(daily_key)
            if daily_count and int(daily_count) >= 10:
                raise AppException(
                    "该号码今日发送次数已达上限，请明天再试",
                    status_code=429,
                    error_code="SMS_DAILY_LIMIT",
                )

            code = SmsService.generate_code()

            # 调用阿里云发送（或开发模式降级）
            if not settings.ALIBABA_ACCESS_KEY_ID or not settings.ALIBABA_ACCESS_KEY_SECRET:
                logger.info(f"[DEV] SMS code for {phone}: {code}")
            else:
                await SmsService._send_via_sdk(phone, code)

            # 验证码存入 Redis，5 分钟过期
            code_key = f"sms:code:{phone}"
            await redis.setex(code_key, settings.SMS_CODE_EXPIRE_SECONDS, code)
            # 重置错误计数
            await redis.delete(f"sms:errors:{phone}")

            # 更新频控
            await redis.setex(rate_key, settings.SMS_CODE_RESEND_SECONDS, "1")
            # 更新每日计数（到当天 23:59:59 过期）
            now = datetime.now(timezone.utc)
            seconds_until_midnight = int(
                (now.replace(hour=23, minute=59, second=59, microsecond=0) - now).total_seconds()
            ) + 1
            if not daily_count:
                await redis.setex(daily_key, seconds_until_midnight, "1")
            else:
                await redis.incr(daily_key)
                # 如果 key 没有 TTL（异常情况），补设
                if await redis.ttl(daily_key) < 0:
                    await redis.expire(daily_key, seconds_until_midnight)

            return None
        finally:
            await redis.aclose()

    @staticmethod
    async def verify_code(phone_number: str, code: str) -> bool:
        """校验短信验证码。校验成功后删除验证码；失败 5 次后作废。"""
        phone = phone_number.strip()
        code = code.strip()
        if not phone or not code:
            raise AppException("手机号和验证码不能为空", status_code=400, error_code="INVALID_PARAMS")

        pool = get_redis_pool()
        redis = Redis(connection_pool=pool)
        try:
            code_key = f"sms:code:{phone}"
            stored_code = await redis.get(code_key)

            if stored_code is None:
                raise AppException(
                    "验证码不存在或已过期，请重新获取",
                    status_code=400,
                    error_code="SMS_CODE_EXPIRED",
                )

            # 开发模式：仅在 DEBUG 开启且 AK 未配置时允许万能验证码 888888
            is_dev_bypass = (
                settings.DEBUG
                and code == "888888"
                and (not settings.ALIBABA_ACCESS_KEY_ID or not settings.ALIBABA_ACCESS_KEY_SECRET)
            )

            if code != stored_code and not is_dev_bypass:
                # 错误计数 +1，5 次后作废
                errors_key = f"sms:errors:{phone}"
                errors = await redis.incr(errors_key)
                await redis.expire(errors_key, settings.SMS_CODE_EXPIRE_SECONDS)
                remaining = 5 - errors
                if remaining <= 0:
                    await redis.delete(code_key)
                    raise AppException(
                        "验证码错误次数过多，已作废，请重新获取",
                        status_code=400,
                        error_code="SMS_CODE_MAX_RETRIES",
                    )
                raise AppException(
                    f"验证码错误，还剩 {remaining} 次机会",
                    status_code=400,
                    error_code="SMS_CODE_WRONG",
                )

            # 校验成功，删除验证码和错误计数
            await redis.delete(code_key, f"sms:errors:{phone}")
            return True
        finally:
            await redis.aclose()

    @staticmethod
    async def _send_via_sdk(phone: str, code: str) -> None:
        """通过阿里云 Dypnsapi SDK 发送验证码。"""
        try:
            from alibabacloud_dypnsapi20170525.client import Client as DypnsapiClient
            from alibabacloud_tea_openapi import models as open_api_models
            from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
            from alibabacloud_tea_util import models as util_models

            config = open_api_models.Config(
                access_key_id=settings.ALIBABA_ACCESS_KEY_ID,
                access_key_secret=settings.ALIBABA_ACCESS_KEY_SECRET,
            )
            config.endpoint = "dypnsapi.aliyuncs.com"
            client = DypnsapiClient(config)

            template_param = json.dumps({"code": code, "min": str(settings.SMS_CODE_EXPIRE_SECONDS // 60)})
            request = dypnsapi_models.SendSmsVerifyCodeRequest(
                sign_name=settings.SMS_SIGN_NAME,
                template_code=settings.SMS_TEMPLATE_CODE,
                phone_number=phone,
                template_param=template_param,
            )
            runtime = util_models.RuntimeOptions()

            resp = await client.send_sms_verify_code_with_options_async(request, runtime)
            logger.info(f"SMS sent to {phone[:3]}****{phone[-4:]}: {resp.body.to_map()}")
        except ImportError:
            logger.warning("alibabacloud_dypnsapi20170525 not installed, falling back to dev mode")
            logger.info(f"[DEV] SMS code for {phone}: {code}")
        except Exception as e:
            logger.error(f"SMS send failed for {phone[:3]}****{phone[-4:]}: {e}")
            # 阿里云 SDK 调用失败时，如果是开发阶段，仍写入 Redis 方便测试
            if settings.DEBUG:
                logger.info(f"[DEV-FALLBACK] SMS code for {phone}: {code}")
                return
            raise AppException("短信发送失败，请稍后重试", status_code=500, error_code="SMS_SEND_FAILED")
