import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.supabase_auth import AuthenticatedUser
from app.schemas.budget import BudgetCreate, BudgetOut, BudgetProgress, BudgetSuggestion, BudgetUpdate
from app.services import budget_service

router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.get("", response_model=list[BudgetProgress])
async def list_budgets(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await budget_service.list_budget_progress(db, user.id)


@router.post("/suggestions", response_model=list[BudgetSuggestion])
async def suggest_budgets(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await budget_service.suggest_budgets(db, user.id)


@router.post("", response_model=BudgetOut, status_code=201)
async def create_budget(
    data: BudgetCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await budget_service.create_budget(db, user.id, data)


@router.patch("/{budget_id}", response_model=BudgetOut)
async def update_budget(
    budget_id: uuid.UUID,
    data: BudgetUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await budget_service.update_budget(db, user.id, budget_id, data)


@router.delete("/{budget_id}", status_code=204)
async def delete_budget(
    budget_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await budget_service.delete_budget(db, user.id, budget_id)
