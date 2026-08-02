import uuid
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.budget import Budget
from app.models.category import Category
from app.models.transaction import Transaction
from app.repositories import budget_repo
from app.schemas.analytics import (
    BudgetVsActualItem,
    CategoryBreakdownItem,
    MonthlySummary,
    SpendingTrendPoint,
    TopMerchantItem,
)
from app.utils.currency_utils import round_money
from app.utils.date_utils import month_bounds, period_bounds


def _day_bounds(d: date) -> tuple[datetime, datetime]:
    return datetime.combine(d, datetime.min.time()), datetime.combine(d, datetime.max.time())


async def get_monthly_summary(
    db: AsyncSession, user_id: uuid.UUID, reference: date | None = None
) -> MonthlySummary:
    period_start, period_end = month_bounds(reference or date.today())
    range_start, range_end = _day_bounds(period_start)[0], _day_bounds(period_end)[1]

    totals_result = await db.execute(
        select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
            Transaction.date >= range_start,
            Transaction.date <= range_end,
        )
        .group_by(Transaction.type)
    )
    totals = {type_: float(total) for type_, total in totals_result.all()}
    total_income = totals.get("income", 0.0)
    total_expense = totals.get("expense", 0.0)

    breakdown_result = await db.execute(
        select(Category.id, Category.name, func.sum(Transaction.amount), func.count(Transaction.id))
        .join(Category, Transaction.category_id == Category.id, isouter=True)
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.deleted_at.is_(None),
            Transaction.date >= range_start,
            Transaction.date <= range_end,
        )
        .group_by(Category.id, Category.name)
        .order_by(func.sum(Transaction.amount).desc())
    )
    breakdown = []
    for category_id, category_name, total, count in breakdown_result.all():
        total = float(total)
        pct = round_money((total / total_expense) * 100) if total_expense else 0.0
        breakdown.append(
            CategoryBreakdownItem(
                category_id=category_id,
                category_name=category_name or "Uncategorized",
                total=round_money(total),
                pct_of_total=pct,
                transaction_count=count,
            )
        )

    return MonthlySummary(
        period_start=period_start,
        period_end=period_end,
        total_income=round_money(total_income),
        total_expense=round_money(total_expense),
        net_savings=round_money(total_income - total_expense),
        category_breakdown=breakdown,
    )


async def get_spending_trend(
    db: AsyncSession, user_id: uuid.UUID, days: int = 30
) -> list[SpendingTrendPoint]:
    range_end = date.today()
    range_start = range_end - timedelta(days=days - 1)
    start_dt, end_dt = _day_bounds(range_start)[0], _day_bounds(range_end)[1]

    result = await db.execute(
        select(func.date(Transaction.date), func.coalesce(func.sum(Transaction.amount), 0))
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.deleted_at.is_(None),
            Transaction.date >= start_dt,
            Transaction.date <= end_dt,
        )
        .group_by(func.date(Transaction.date))
    )
    by_day = {d: float(total) for d, total in result.all()}

    return [
        SpendingTrendPoint(date=day, total_expense=round_money(by_day.get(day, 0.0)))
        for day in (range_start + timedelta(days=i) for i in range((range_end - range_start).days + 1))
    ]


async def get_budget_vs_actual(db: AsyncSession, user_id: uuid.UUID) -> list[BudgetVsActualItem]:
    budgets_result = await db.execute(select(Budget).where(Budget.user_id == user_id))
    budgets = list(budgets_result.scalars().all())
    if not budgets:
        return []

    category_ids = {b.category_id for b in budgets}
    names_result = await db.execute(select(Category.id, Category.name).where(Category.id.in_(category_ids)))
    category_names = dict(names_result.all())

    items = []
    for budget in budgets:
        period_start, period_end = period_bounds(budget.period, budget.start_date)
        actual = await budget_repo.sum_spent_in_period(
            db, user_id, budget.category_id, period_start, period_end
        )
        amount_limit = float(budget.amount_limit)
        items.append(
            BudgetVsActualItem(
                category_id=budget.category_id,
                category_name=category_names.get(budget.category_id, "Unknown"),
                budgeted=round_money(amount_limit),
                actual=round_money(actual),
                remaining=round_money(amount_limit - actual),
                used_pct=round_money((actual / amount_limit) * 100) if amount_limit else 0.0,
            )
        )
    return items


async def get_top_merchants(db: AsyncSession, user_id: uuid.UUID, limit: int = 10) -> list[TopMerchantItem]:
    result = await db.execute(
        select(
            Transaction.merchant_name,
            func.sum(Transaction.amount),
            func.count(Transaction.id),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.deleted_at.is_(None),
            Transaction.merchant_name.is_not(None),
        )
        .group_by(Transaction.merchant_name)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(limit)
    )
    return [
        TopMerchantItem(merchant_name=name, total=round_money(float(total)), transaction_count=count)
        for name, total, count in result.all()
    ]
