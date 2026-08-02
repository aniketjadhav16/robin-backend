import uuid
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.budget import Budget
from app.models.transaction import Transaction


async def get_by_id(db: AsyncSession, user_id: uuid.UUID, budget_id: uuid.UUID) -> Budget | None:
    result = await db.execute(select(Budget).where(Budget.id == budget_id, Budget.user_id == user_id))
    return result.scalar_one_or_none()


async def get_by_category_and_period(
    db: AsyncSession, user_id: uuid.UUID, category_id: uuid.UUID, period: str
) -> Budget | None:
    result = await db.execute(
        select(Budget).where(
            Budget.user_id == user_id, Budget.category_id == category_id, Budget.period == period
        )
    )
    return result.scalar_one_or_none()


async def list_by_user(db: AsyncSession, user_id: uuid.UUID) -> list[Budget]:
    result = await db.execute(select(Budget).where(Budget.user_id == user_id))
    return list(result.scalars().all())


async def create(db: AsyncSession, budget: Budget) -> Budget:
    db.add(budget)
    await db.flush()
    return budget


async def update(db: AsyncSession, budget: Budget, **fields) -> Budget:
    for key, value in fields.items():
        setattr(budget, key, value)
    await db.flush()
    return budget


async def delete(db: AsyncSession, budget: Budget) -> None:
    await db.delete(budget)
    await db.flush()


async def sum_spent_in_period(
    db: AsyncSession,
    user_id: uuid.UUID,
    category_id: uuid.UUID,
    period_start: date,
    period_end: date,
) -> float:
    result = await db.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user_id,
            Transaction.category_id == category_id,
            Transaction.type == "expense",
            Transaction.deleted_at.is_(None),
            Transaction.date >= datetime.combine(period_start, datetime.min.time()),
            Transaction.date <= datetime.combine(period_end, datetime.max.time()),
        )
    )
    return float(result.scalar_one())
