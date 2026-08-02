import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, DuplicateTransactionError
from app.core.permissions import ensure_found
from app.models.category import Category
from app.models.screenshot import PaymentScreenshot
from app.models.transaction import Transaction
from app.repositories import transaction_repo
from app.schemas.screenshot import ScreenshotConfirm
from app.services import account_service, categorization_service


async def create_screenshot_record(
    db: AsyncSession, user_id: uuid.UUID, image_path: str
) -> PaymentScreenshot:
    screenshot = PaymentScreenshot(user_id=user_id, image_path=image_path, status="processing")
    db.add(screenshot)
    await db.commit()
    await db.refresh(screenshot)
    return screenshot


async def get_screenshot(
    db: AsyncSession, user_id: uuid.UUID, screenshot_id: uuid.UUID
) -> PaymentScreenshot:
    result = await db.execute(
        select(PaymentScreenshot).where(
            PaymentScreenshot.id == screenshot_id, PaymentScreenshot.user_id == user_id
        )
    )
    return ensure_found(result.scalar_one_or_none())


async def list_screenshots(db: AsyncSession, user_id: uuid.UUID) -> list[PaymentScreenshot]:
    result = await db.execute(
        select(PaymentScreenshot)
        .where(PaymentScreenshot.user_id == user_id)
        .order_by(PaymentScreenshot.created_at.desc())
    )
    return list(result.scalars().all())


async def mark_extraction_result(
    db: AsyncSession,
    screenshot_id: uuid.UUID,
    raw_extracted_json: dict,
    confidence_level: str,
    status: str = "pending_review",
) -> None:
    result = await db.execute(select(PaymentScreenshot).where(PaymentScreenshot.id == screenshot_id))
    screenshot = result.scalar_one_or_none()
    if screenshot is None:
        return
    screenshot.raw_extracted_json = raw_extracted_json
    screenshot.confidence_level = confidence_level
    screenshot.status = status
    await db.commit()


async def confirm_screenshot(
    db: AsyncSession, user_id: uuid.UUID, screenshot_id: uuid.UUID, data: ScreenshotConfirm
) -> Transaction:
    screenshot = await get_screenshot(db, user_id, screenshot_id)
    # "failed" is allowed too -- the frontend lets the user manually fill in
    # details when automatic extraction didn't work, and that manual entry
    # still needs to be confirmable.
    if screenshot.status not in ("pending_review", "failed"):
        raise AppError(f"Screenshot is not ready for confirmation (status={screenshot.status})")

    if data.upi_reference_number:
        duplicate = await transaction_repo.find_by_upi_reference(db, user_id, data.upi_reference_number)
        if duplicate:
            raise DuplicateTransactionError()

    payload = data.model_dump()
    # Screenshot confirmations have no category picker in the UI, so without
    # this the transaction lands with category_id=None and silently never
    # counts against any budget (budget "spent" is matched by category_id).
    if payload.get("category_id") is None:
        payload["category_id"] = await categorization_service.suggest_category(
            db, user_id, payload.get("merchant_name"), None, payload["amount"], payload["type"]
        )
    # Same gap as category_id -- there's no account picker on the OCR review
    # screen either, so without this the balance shown on the dashboard never
    # moves for screenshot-confirmed transactions.
    if payload.get("account_id") is None:
        payload["account_id"] = await account_service.get_default_account_id(db, user_id)

    transaction = Transaction(user_id=user_id, source="screenshot", status="confirmed", **payload)
    await transaction_repo.create(db, transaction)
    await account_service.adjust_balance(
        db, transaction.account_id, account_service.signed_amount(transaction.amount, transaction.type)
    )

    screenshot.status = "confirmed"
    screenshot.transaction_id = transaction.id

    await db.commit()
    await db.refresh(transaction)
    if transaction.category_id is not None:
        category = await db.get(Category, transaction.category_id)
        transaction.category_name = category.name if category else None
    else:
        transaction.category_name = None
    return transaction


async def reject_screenshot(
    db: AsyncSession, user_id: uuid.UUID, screenshot_id: uuid.UUID
) -> PaymentScreenshot:
    screenshot = await get_screenshot(db, user_id, screenshot_id)
    screenshot.status = "rejected"
    await db.commit()
    await db.refresh(screenshot)
    return screenshot
