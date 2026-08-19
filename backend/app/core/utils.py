"""项目级共享工具函数。"""

from datetime import datetime, timezone


def next_month_first_day() -> datetime:
    """返回下个月第一天的 UTC 零点（用于订阅额度刷新时间）。"""
    now = datetime.now(timezone.utc)
    if now.month == 12:
        return datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
    return datetime(now.year, now.month + 1, 1, tzinfo=timezone.utc)
