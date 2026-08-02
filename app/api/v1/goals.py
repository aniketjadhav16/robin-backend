import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.supabase_auth import AuthenticatedUser
from app.schemas.goal import ContributionCreate, ContributionOut, GoalCreate, GoalOut, GoalUpdate
from app.services import goal_service

router = APIRouter(prefix="/goals", tags=["goals"])


@router.get("", response_model=list[GoalOut])
async def list_goals(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await goal_service.list_goals(db, user.id)


@router.post("", response_model=GoalOut, status_code=201)
async def create_goal(
    data: GoalCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await goal_service.create_goal(db, user.id, data)


@router.get("/{goal_id}", response_model=GoalOut)
async def get_goal(
    goal_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await goal_service.get_goal(db, user.id, goal_id)


@router.patch("/{goal_id}", response_model=GoalOut)
async def update_goal(
    goal_id: uuid.UUID,
    data: GoalUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await goal_service.update_goal(db, user.id, goal_id, data)


@router.delete("/{goal_id}", status_code=204)
async def delete_goal(
    goal_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await goal_service.delete_goal(db, user.id, goal_id)


@router.post("/{goal_id}/contributions", response_model=ContributionOut, status_code=201)
async def add_contribution(
    goal_id: uuid.UUID,
    data: ContributionCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await goal_service.add_contribution(db, user.id, goal_id, data)
