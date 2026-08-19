from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.subscription import SubscriptionResponse
from app.services.contract_service import ContractService

router = APIRouter()


@router.get("/me", response_model=SubscriptionResponse)
async def get_my_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取当前用户的订阅信息及剩余审核额度（自动处理跨月刷新）。

    管理员不受套餐限制，但仍返回真实的订阅数据用于套餐页面展示。
    """
    from app.core.exceptions import AppException
    from app.core.utils import next_month_first_day
    from app.models.order import Subscription
    from datetime import datetime, timezone
    from sqlalchemy import select
    import uuid

    svc = ContractService(db)

    try:
        sub = await svc.get_subscription(current_user.id)
        return sub
    except AppException as e:
        if e.error_code == "NO_SUBSCRIPTION":
            # 兼容旧账号：没有订阅记录的自动创建免费版订阅
            sub = Subscription(
                id=uuid.uuid4().hex,
                user_id=current_user.id,
                plan_id="free",
                status="active",
                monthly_quota=3,
                monthly_used=0,
                started_at=datetime.now(timezone.utc),
                quota_refresh_at=next_month_first_day(),
            )
            db.add(sub)
            await db.commit()
            await db.refresh(sub)
            return sub
        raise
