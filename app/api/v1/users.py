from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.supabase_auth import AuthenticatedUser
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services import profile_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=ProfileOut)
async def read_current_user(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    profile = await profile_service.get_or_create_profile(db, user.id)
    return ProfileOut.model_validate(profile).model_copy(update={"email": user.email})


@router.patch("/me", response_model=ProfileOut)
async def update_current_user(
    data: ProfileUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await profile_service.update_profile(db, user.id, data)
    return ProfileOut.model_validate(profile).model_copy(update={"email": user.email})
