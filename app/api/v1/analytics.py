from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.supabase_auth import AuthenticatedUser
from app.schemas.analytics import (
    BudgetVsActualItem,
    MonthlySummary,
    SpendingTrendPoint,
    TopMerchantItem,
)
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/monthly-summary", response_model=MonthlySummary)
async def monthly_summary(
    month: date | None = Query(default=None, description="Any date within the target month"),
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await analytics_service.get_monthly_summary(db, user.id, month)


@router.get("/spending-trend", response_model=list[SpendingTrendPoint])
async def spending_trend(
    days: int = Query(default=30, ge=1, le=365),
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await analytics_service.get_spending_trend(db, user.id, days)


@router.get("/budget-vs-actual", response_model=list[BudgetVsActualItem])
async def budget_vs_actual(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await analytics_service.get_budget_vs_actual(db, user.id)


@router.get("/top-merchants", response_model=list[TopMerchantItem])
async def top_merchants(
    limit: int = Query(default=10, ge=1, le=50),
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await analytics_service.get_top_merchants(db, user.id, limit)
