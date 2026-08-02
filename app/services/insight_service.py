import uuid
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import ensure_found
from app.integrations import groq_client
from app.models.category import Category
from app.models.insight import AIInsight
from app.models.transaction import Transaction
from app.services import budget_service, profile_service
from app.utils.date_utils import month_bounds


async def _build_spending_summary(db: AsyncSession, user_id: uuid.UUID) -> dict:
    period_start, period_end = month_bounds(date.today())
    result = await db.execute(
        select(Transaction, Category.name)
        .join(Category, Transaction.category_id == Category.id, isouter=True)
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.deleted_at.is_(None),
            Transaction.date >= period_start,
            Transaction.date <= period_end,
        )
    )
    rows = result.all()

    by_category: dict[str, float] = {}
    by_merchant: dict[str, float] = {}
    total = 0.0
    for transaction, category_name in rows:
        amount = float(transaction.amount)
        total += amount
        key = category_name or "Uncategorized"
        by_category[key] = by_category.get(key, 0.0) + amount
        if transaction.merchant_name:
            by_merchant[transaction.merchant_name] = (
                by_merchant.get(transaction.merchant_name, 0.0) + amount
            )

    budget_progress = await budget_service.list_budget_progress(db, user_id)
    budgets = [
        {
            "category": bp.category_name,
            "limit": float(bp.budget.amount_limit),
            "spent": bp.spent,
            "used_pct": bp.used_pct,
        }
        for bp in budget_progress
    ]

    profile = await profile_service.get_or_create_profile(db, user_id)
    monthly_income = float(profile.monthly_income) if profile.monthly_income else None

    return {
        "currency": profile.currency,
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "total_spent": round(total, 2),
        "spend_by_category": by_category,
        "top_merchants": dict(sorted(by_merchant.items(), key=lambda kv: -kv[1])[:5]),
        "budgets": budgets,
        "monthly_income": monthly_income,
        "current_balance": round(monthly_income - total, 2) if monthly_income else None,
    }


async def generate_insights_for_user(db: AsyncSession, user_id: uuid.UUID) -> list[AIInsight]:
    summary = await _build_spending_summary(db, user_id)
    if summary["total_spent"] == 0:
        return []

    try:
        raw_insights = await groq_client.generate_insights(summary)
    except Exception:
        return []

    if not raw_insights:
        return []

    category_lookup: dict[str, uuid.UUID] = {}
    cat_result = await db.execute(
        select(Category.id, Category.name).where(
            (Category.user_id == user_id) | (Category.user_id.is_(None))
        )
    )
    category_lookup = {name: cid for cid, name in cat_result.all()}

    # A "refresh" should reflect only the latest spending picture -- without
    # this, every generation just piles more rows on top and the list grows
    # forever instead of replacing what's shown.
    await db.execute(delete(AIInsight).where(AIInsight.user_id == user_id))

    created: list[AIInsight] = []
    for item in raw_insights:
        insight = AIInsight(
            user_id=user_id,
            type=item.get("type", "pattern"),
            content=item.get("content", ""),
            related_category_id=category_lookup.get(item.get("related_category_name")),
            severity=item.get("severity", "info"),
        )
        db.add(insight)
        created.append(insight)

    await db.commit()
    for insight in created:
        await db.refresh(insight)
    return created


async def list_insights(db: AsyncSession, user_id: uuid.UUID, unread_only: bool = False) -> list[AIInsight]:
    conditions = [AIInsight.user_id == user_id]
    if unread_only:
        conditions.append(AIInsight.is_read.is_(False))
    result = await db.execute(select(AIInsight).where(*conditions).order_by(AIInsight.created_at.desc()))
    return list(result.scalars().all())


async def mark_read(db: AsyncSession, user_id: uuid.UUID, insight_id: uuid.UUID) -> AIInsight:
    result = await db.execute(
        select(AIInsight).where(AIInsight.id == insight_id, AIInsight.user_id == user_id)
    )
    insight = ensure_found(result.scalar_one_or_none())
    insight.is_read = True
    await db.commit()
    await db.refresh(insight)
    return insight
