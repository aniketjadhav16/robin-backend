import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations import groq_client
from app.models.category import Category, PayeeCategoryMap


def _normalize_payee(merchant_name: str | None) -> str | None:
    if not merchant_name:
        return None
    return merchant_name.strip().lower()


async def suggest_category(
    db: AsyncSession,
    user_id: uuid.UUID,
    merchant_name: str | None,
    description: str | None,
    amount: float,
    type_: str,
) -> uuid.UUID | None:
    """Checks the learned payee->category mapping first; falls back to an LLM
    suggestion against the user's own categories only when there's no history
    for this payee yet.
    """
    payee = _normalize_payee(merchant_name)
    if payee:
        result = await db.execute(
            select(PayeeCategoryMap).where(
                PayeeCategoryMap.user_id == user_id, PayeeCategoryMap.payee_identifier == payee
            )
        )
        mapping = result.scalar_one_or_none()
        if mapping:
            return mapping.category_id

    categories_result = await db.execute(
        select(Category).where(
            (Category.user_id == user_id) | (Category.user_id.is_(None)), Category.type == type_
        )
    )
    categories = list(categories_result.scalars().all())
    if not categories:
        return None

    try:
        suggestion = await groq_client.categorize_transaction(
            merchant_name, description, amount, [c.name for c in categories]
        )
    except Exception:
        return None

    suggested_name = suggestion.get("category_name")
    for category in categories:
        if category.name == suggested_name:
            return category.id
    return None


async def record_correction(
    db: AsyncSession, user_id: uuid.UUID, merchant_name: str | None, category_id: uuid.UUID
) -> None:
    payee = _normalize_payee(merchant_name)
    if not payee:
        return

    result = await db.execute(
        select(PayeeCategoryMap).where(
            PayeeCategoryMap.user_id == user_id, PayeeCategoryMap.payee_identifier == payee
        )
    )
    mapping = result.scalar_one_or_none()
    if mapping:
        mapping.category_id = category_id
        mapping.confidence_score = 1.0
    else:
        db.add(
            PayeeCategoryMap(
                user_id=user_id, payee_identifier=payee, category_id=category_id, confidence_score=1.0
            )
        )
    await db.flush()
