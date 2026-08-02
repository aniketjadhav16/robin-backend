import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import ensure_found
from app.models.goal import SavingsGoal
from app.models.notification import Notification
from app.utils.currency_utils import format_amount


async def create_notification(
    db: AsyncSession,
    user_id: uuid.UUID,
    type_: str,
    title: str,
    body: str,
    action_link: str | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id, type=type_, title=title, body=body, action_link=action_link
    )
    db.add(notification)
    await db.flush()
    return notification


async def notify_budget_threshold_breach(
    db: AsyncSession, user_id: uuid.UUID, category_name: str, used_pct: float, currency: str = "INR"
) -> Notification:
    notification = await create_notification(
        db,
        user_id,
        type_="budget_alert",
        title=f"{category_name} budget alert",
        body=f"You've used {used_pct:.0f}% of your {category_name} budget this period.",
        action_link="/budgets",
    )
    await db.commit()
    return notification


async def notify_goal_milestone(db: AsyncSession, user_id: uuid.UUID, goal: SavingsGoal) -> Notification:
    notification = await create_notification(
        db,
        user_id,
        type_="goal_milestone",
        title=f"Goal reached: {goal.name}",
        body=f"You've reached your target of {format_amount(float(goal.target_amount))} for {goal.name}!",
        action_link="/goals",
    )
    await db.commit()
    return notification


async def list_notifications(
    db: AsyncSession, user_id: uuid.UUID, unread_only: bool = False
) -> list[Notification]:
    conditions = [Notification.user_id == user_id]
    if unread_only:
        conditions.append(Notification.is_read.is_(False))
    result = await db.execute(
        select(Notification).where(*conditions).order_by(Notification.created_at.desc())
    )
    return list(result.scalars().all())


async def mark_read(db: AsyncSession, user_id: uuid.UUID, notification_id: uuid.UUID) -> Notification:
    result = await db.execute(
        select(Notification).where(Notification.id == notification_id, Notification.user_id == user_id)
    )
    notification = ensure_found(result.scalar_one_or_none())
    notification.is_read = True
    await db.commit()
    await db.refresh(notification)
    return notification
