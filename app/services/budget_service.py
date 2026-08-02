import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.permissions import ensure_found
from app.models.budget import Budget
from app.models.category import Category
from app.repositories import budget_repo
from app.schemas.budget import BudgetCreate, BudgetOut, BudgetProgress, BudgetSuggestion, BudgetUpdate
from app.utils.currency_utils import round_money
from app.utils.date_utils import period_bounds


async def list_budgets(db: AsyncSession, user_id: uuid.UUID) -> list[Budget]:
    return await budget_repo.list_by_user(db, user_id)


async def create_budget(db: AsyncSession, user_id: uuid.UUID, data: BudgetCreate) -> Budget:
    existing = await budget_repo.get_by_category_and_period(db, user_id, data.category_id, data.period)
    if existing:
        raise AppError("A budget for this category and period already exists", status_code=409)
    budget = Budget(user_id=user_id, **data.model_dump())
    await budget_repo.create(db, budget)
    await db.commit()
    await db.refresh(budget)
    return budget


async def update_budget(
    db: AsyncSession, user_id: uuid.UUID, budget_id: uuid.UUID, data: BudgetUpdate
) -> Budget:
    budget = ensure_found(await budget_repo.get_by_id(db, user_id, budget_id))
    await budget_repo.update(db, budget, **data.model_dump(exclude_unset=True))
    await db.commit()
    await db.refresh(budget)
    return budget


async def delete_budget(db: AsyncSession, user_id: uuid.UUID, budget_id: uuid.UUID) -> None:
    budget = ensure_found(await budget_repo.get_by_id(db, user_id, budget_id))
    await budget_repo.delete(db, budget)
    await db.commit()


async def get_budget_progress(
    db: AsyncSession,
    user_id: uuid.UUID,
    budget: Budget,
    category_name: str,
    reference: date | None = None,
) -> BudgetProgress:
    period_start, period_end = period_bounds(budget.period, budget.start_date, reference)
    spent = await budget_repo.sum_spent_in_period(db, user_id, budget.category_id, period_start, period_end)
    amount_limit = float(budget.amount_limit)
    remaining = round_money(amount_limit - spent)
    used_pct = round_money((spent / amount_limit) * 100) if amount_limit else 0.0
    return BudgetProgress(
        budget=BudgetOut.model_validate(budget),
        category_name=category_name,
        spent=round_money(spent),
        remaining=remaining,
        used_pct=used_pct,
        period_start=period_start,
        period_end=period_end,
        is_over_threshold=used_pct >= float(budget.alert_threshold_pct),
    )


async def list_budget_progress(db: AsyncSession, user_id: uuid.UUID) -> list[BudgetProgress]:
    budgets = await list_budgets(db, user_id)
    if not budgets:
        return []

    category_ids = {b.category_id for b in budgets}
    result = await db.execute(select(Category.id, Category.name).where(Category.id.in_(category_ids)))
    category_names = dict(result.all())

    return [
        await get_budget_progress(db, user_id, budget, category_names.get(budget.category_id, "Unknown"))
        for budget in budgets
    ]


async def suggest_budgets(db: AsyncSession, user_id: uuid.UUID) -> list[BudgetSuggestion]:
    """AI-generated budget suggestions for expense categories the user hasn't
    budgeted yet. Only ever called from an explicit user action (never on page
    load) since it costs an LLM call.
    """
    from app.integrations import groq_client
    from app.services import analytics_service, profile_service

    existing = await list_budgets(db, user_id)
    budgeted_category_ids = {b.category_id for b in existing}

    categories_result = await db.execute(
        select(Category.id, Category.name).where(
            Category.type == "expense", (Category.user_id == user_id) | (Category.user_id.is_(None))
        )
    )
    unbudgeted = [(cid, name) for cid, name in categories_result.all() if cid not in budgeted_category_ids]
    if not unbudgeted:
        return []

    summary = await analytics_service.get_monthly_summary(db, user_id)
    profile = await profile_service.get_or_create_profile(db, user_id)
    financial_summary = {
        "monthly_income": float(profile.monthly_income) if profile.monthly_income else None,
        "current_month_spending_by_category": {
            c.category_name: c.total for c in summary.category_breakdown
        },
        "unbudgeted_categories": [name for _, name in unbudgeted],
    }

    raw_suggestions = await groq_client.suggest_budgets(financial_summary)

    name_to_id = {name: cid for cid, name in unbudgeted}
    results = []
    for s in raw_suggestions:
        name = s.get("category_name")
        amount = s.get("suggested_amount")
        category_id = name_to_id.get(name)
        if category_id is None or not isinstance(amount, (int, float)) or amount <= 0:
            continue
        results.append(
            BudgetSuggestion(category_id=category_id, category_name=name, suggested_amount=round_money(float(amount)))
        )
    return results
