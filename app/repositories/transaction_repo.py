import uuid
from datetime import datetime

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.transaction import Transaction
from app.schemas.transaction import TransactionFilters


def _attach_category_name(transaction: Transaction, category_name: str | None) -> Transaction:
    # category_name isn't a real column -- bolted on post-query so TransactionOut
    # (from_attributes=True) can read it like any other attribute.
    transaction.category_name = category_name
    return transaction


async def get_by_id(db: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction | None:
    result = await db.execute(
        select(Transaction, Category.name)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
    )
    row = result.first()
    if row is None:
        return None
    transaction, category_name = row
    return _attach_category_name(transaction, category_name)


async def find_by_upi_reference(
    db: AsyncSession, user_id: uuid.UUID, upi_reference_number: str
) -> Transaction | None:
    result = await db.execute(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.upi_reference_number == upi_reference_number,
            Transaction.deleted_at.is_(None),
        )
    )
    return result.scalar_one_or_none()


async def list_transactions(
    db: AsyncSession, user_id: uuid.UUID, filters: TransactionFilters
) -> tuple[list[Transaction], int]:
    conditions = [Transaction.user_id == user_id, Transaction.deleted_at.is_(None)]
    if filters.date_from:
        conditions.append(Transaction.date >= filters.date_from)
    if filters.date_to:
        conditions.append(Transaction.date <= filters.date_to)
    if filters.category_id:
        conditions.append(Transaction.category_id == filters.category_id)
    if filters.type:
        conditions.append(Transaction.type == filters.type)
    if filters.search:
        like = f"%{filters.search}%"
        conditions.append(or_(Transaction.merchant_name.ilike(like), Transaction.description.ilike(like)))

    count_result = await db.execute(select(func.count()).select_from(Transaction).where(and_(*conditions)))
    total = count_result.scalar_one()

    result = await db.execute(
        select(Transaction, Category.name)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(and_(*conditions))
        .order_by(Transaction.date.desc())
        .limit(filters.limit)
        .offset(filters.offset)
    )
    items = [_attach_category_name(transaction, category_name) for transaction, category_name in result.all()]
    return items, total


async def create(db: AsyncSession, transaction: Transaction) -> Transaction:
    db.add(transaction)
    await db.flush()
    return transaction


async def update(db: AsyncSession, transaction: Transaction, **fields) -> Transaction:
    for key, value in fields.items():
        setattr(transaction, key, value)
    await db.flush()
    return transaction


async def soft_delete(db: AsyncSession, transaction: Transaction) -> None:
    # deleted_at is TIMESTAMP WITHOUT TIME ZONE like every other column here --
    # a tz-aware value makes asyncpg refuse to bind it.
    transaction.deleted_at = datetime.utcnow()
    await db.flush()


async def soft_delete_by_account(db: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID) -> None:
    """Used when an account is deleted -- every transaction recorded under it is
    soft-deleted too, so it stops counting toward totals, budgets, and analytics
    instead of silently sticking around with a now-dangling account_id."""
    await db.execute(
        update(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.account_id == account_id,
            Transaction.deleted_at.is_(None),
        )
        .values(deleted_at=datetime.utcnow())
    )


async def sum_by_type_in_range(
    db: AsyncSession, user_id: uuid.UUID, type_: str, date_from: datetime, date_to: datetime
) -> float:
    result = await db.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user_id,
            Transaction.type == type_,
            Transaction.deleted_at.is_(None),
            Transaction.date >= date_from,
            Transaction.date <= date_to,
        )
    )
    return float(result.scalar_one())
