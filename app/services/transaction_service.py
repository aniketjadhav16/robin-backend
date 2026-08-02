import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import ensure_found
from app.models.category import Category
from app.models.transaction import Transaction
from app.repositories import transaction_repo
from app.schemas.transaction import TransactionCreate, TransactionFilters, TransactionUpdate
from app.services import account_service, categorization_service


async def _attach_category_name(db: AsyncSession, transaction: Transaction) -> Transaction:
    category_name = None
    if transaction.category_id is not None:
        category = await db.get(Category, transaction.category_id)
        category_name = category.name if category else None
    transaction.category_name = category_name
    return transaction


async def list_transactions(
    db: AsyncSession, user_id: uuid.UUID, filters: TransactionFilters
) -> tuple[list[Transaction], int]:
    return await transaction_repo.list_transactions(db, user_id, filters)


async def get_transaction(db: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction:
    return ensure_found(await transaction_repo.get_by_id(db, user_id, transaction_id))


async def create_transaction(db: AsyncSession, user_id: uuid.UUID, data: TransactionCreate) -> Transaction:
    payload = data.model_dump()
    if payload.get("category_id") is None:
        payload["category_id"] = await categorization_service.suggest_category(
            db,
            user_id,
            payload.get("merchant_name"),
            payload.get("description"),
            payload["amount"],
            payload["type"],
        )
    if payload.get("account_id") is None:
        payload["account_id"] = await account_service.get_default_account_id(db, user_id)

    transaction = Transaction(user_id=user_id, source="manual", status="confirmed", **payload)
    await transaction_repo.create(db, transaction)
    await account_service.adjust_balance(
        db, transaction.account_id, account_service.signed_amount(transaction.amount, transaction.type)
    )
    await db.commit()
    await db.refresh(transaction)
    return await _attach_category_name(db, transaction)


async def update_transaction(
    db: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID, data: TransactionUpdate
) -> Transaction:
    transaction = await get_transaction(db, user_id, transaction_id)
    fields = data.model_dump(exclude_unset=True)

    new_category_id = fields.get("category_id")
    if new_category_id and new_category_id != transaction.category_id:
        await categorization_service.record_correction(
            db, user_id, transaction.merchant_name, new_category_id
        )

    # Reverse the old amount/type/account effect on the balance before
    # applying the update, then re-apply it with whatever changed --
    # otherwise editing an amount or re-assigning the account silently
    # leaves the account balance stale.
    old_account_id = transaction.account_id
    old_signed = account_service.signed_amount(transaction.amount, transaction.type)

    await transaction_repo.update(db, transaction, **fields)

    new_account_id = transaction.account_id
    new_signed = account_service.signed_amount(transaction.amount, transaction.type)
    if old_account_id != new_account_id or old_signed != new_signed:
        await account_service.adjust_balance(db, old_account_id, -old_signed)
        await account_service.adjust_balance(db, new_account_id, new_signed)

    await db.commit()
    await db.refresh(transaction)
    return await _attach_category_name(db, transaction)


async def delete_transaction(db: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID) -> None:
    transaction = await get_transaction(db, user_id, transaction_id)
    await account_service.adjust_balance(
        db, transaction.account_id, -account_service.signed_amount(transaction.amount, transaction.type)
    )
    await transaction_repo.soft_delete(db, transaction)
    await db.commit()
