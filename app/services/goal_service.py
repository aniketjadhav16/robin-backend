import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import ensure_found
from app.models.goal import GoalContribution, SavingsGoal
from app.schemas.goal import ContributionCreate, GoalCreate, GoalUpdate
from app.utils.currency_utils import round_money


def _with_progress(goal: SavingsGoal) -> SavingsGoal:
    goal.progress_pct = (
        round_money((float(goal.current_amount) / float(goal.target_amount)) * 100)
        if goal.target_amount
        else 0.0
    )
    return goal


async def list_goals(db: AsyncSession, user_id: uuid.UUID) -> list[SavingsGoal]:
    result = await db.execute(select(SavingsGoal).where(SavingsGoal.user_id == user_id))
    return [_with_progress(g) for g in result.scalars().all()]


async def get_goal(db: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID) -> SavingsGoal:
    result = await db.execute(
        select(SavingsGoal).where(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id)
    )
    return _with_progress(ensure_found(result.scalar_one_or_none()))


async def create_goal(db: AsyncSession, user_id: uuid.UUID, data: GoalCreate) -> SavingsGoal:
    goal = SavingsGoal(user_id=user_id, **data.model_dump())
    db.add(goal)
    await db.commit()
    await db.refresh(goal)
    return _with_progress(goal)


async def update_goal(
    db: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID, data: GoalUpdate
) -> SavingsGoal:
    goal = await get_goal(db, user_id, goal_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(goal, key, value)
    await db.commit()
    await db.refresh(goal)
    return _with_progress(goal)


async def delete_goal(db: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID) -> None:
    goal = await get_goal(db, user_id, goal_id)
    await db.delete(goal)
    await db.commit()


async def add_contribution(
    db: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID, data: ContributionCreate
) -> GoalContribution:
    goal = await get_goal(db, user_id, goal_id)
    contribution = GoalContribution(goal_id=goal.id, **data.model_dump())
    db.add(contribution)

    goal.current_amount = round_money(float(goal.current_amount) + data.amount)
    just_completed = goal.status == "active" and float(goal.current_amount) >= float(goal.target_amount)
    if just_completed:
        goal.status = "completed"

    await db.commit()
    await db.refresh(contribution)

    if just_completed:
        from app.services import notification_service

        await notification_service.notify_goal_milestone(db, user_id, goal)

    return contribution
