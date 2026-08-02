import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import ensure_found
from app.models.account import Account
from app.repositories import transaction_repo
from app.schemas.account import AccountCreate, AccountUpdate


async def list_accounts(db: AsyncSession, user_id: uuid.UUID) -> list[Account]:
    result = await db.execute(select(Account).where(Account.user_id == user_id))
    return list(result.scalars().all())


async def create_account(db: AsyncSession, user_id: uuid.UUID, data: AccountCreate) -> Account:
    account = Account(user_id=user_id, **data.model_dump())
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account


async def get_account(db: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID) -> Account:
    result = await db.execute(select(Account).where(Account.id == account_id, Account.user_id == user_id))
    return ensure_found(result.scalar_one_or_none())


async def update_account(
    db: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID, data: AccountUpdate
) -> Account:
    account = await get_account(db, user_id, account_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(account, key, value)
    await db.commit()
    await db.refresh(account)
    return account


async def delete_account(db: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID) -> None:
    account = await get_account(db, user_id, account_id)
    # The FK is ON DELETE SET NULL, so without this every transaction recorded
    # under this account would silently survive with account_id=None and keep
    # counting toward totals/analytics -- deleting an account is expected to
    # take its transactions with it.
    await transaction_repo.soft_delete_by_account(db, user_id, account_id)
    await db.delete(account)
    await db.commit()


async def get_default_account_id(db: AsyncSession, user_id: uuid.UUID) -> uuid.UUID | None:
    """Falls back to the user's primary account (or their oldest account, if
    none is marked primary) so transactions created without an explicit
    account -- e.g. every screenshot confirmation today -- still move the
    balance shown on the dashboard instead of silently going untracked.
    """
    result = await db.execute(
        select(Account.id)
        .where(Account.user_id == user_id)
        .order_by(Account.is_primary.desc(), Account.created_at.asc())
        .limit(1)
    )
    return result.scalar_one_or_none()


def signed_amount(amount: float, type_: str) -> float:
    # transaction.amount is a Numeric column -- SQLAlchemy hands back a
    # Decimal at runtime regardless of the Mapped[float] type hint, and
    # Decimal doesn't support arithmetic with plain floats.
    amount = float(amount)
    return amount if type_ == "income" else -amount


async def adjust_balance(db: AsyncSession, account_id: uuid.UUID | None, delta: float) -> None:
    if account_id is None or delta == 0:
        return
    account = await db.get(Account, account_id)
    if account is None:
        return
    account.balance = float(account.balance) + float(delta)
    await db.flush()
