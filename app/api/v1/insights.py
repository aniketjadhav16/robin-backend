import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.rate_limit import limiter
from app.core.supabase_auth import AuthenticatedUser
from app.schemas.insight import InsightOut
from app.services import insight_service
from app.workers.insight_tasks import generate_insights_for_user

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("", response_model=list[InsightOut])
async def list_insights(
    unread_only: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await insight_service.list_insights(db, user.id, unread_only)


@router.post("/generate", status_code=202)
@limiter.limit("5/minute")
async def trigger_insight_generation(
    request: Request,
    background_tasks: BackgroundTasks,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Kicks off insight generation in the background; poll GET /insights for results."""
    background_tasks.add_task(generate_insights_for_user, user.id)
    return {"status": "scheduled"}


@router.post("/{insight_id}/read", response_model=InsightOut)
async def mark_insight_read(
    insight_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await insight_service.mark_read(db, user.id, insight_id)
