import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.rate_limit import limiter
from app.core.supabase_auth import AuthenticatedUser
from app.integrations.supabase_storage_client import storage_client
from app.schemas.screenshot import ScreenshotConfirm, ScreenshotOut
from app.schemas.transaction import TransactionOut
from app.services import screenshot_service
from app.workers.notification_tasks import check_budget_thresholds
from app.workers.screenshot_tasks import process_screenshot

router = APIRouter(prefix="/screenshots", tags=["screenshots"])

ALLOWED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg"}
MAX_SIZE_BYTES = 10 * 1024 * 1024


@router.post("/upload", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("10/minute")
async def upload_screenshot(
    request: Request,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Never calls the vision LLM inline -- saves to storage, creates a
    `processing` row, schedules extraction, and returns immediately. The
    frontend polls GET /{id} for the result.
    """
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Only PNG/JPEG images are supported")

    content = await file.read()
    if len(content) > MAX_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Image exceeds the 10MB size limit")

    image_path = storage_client.build_path(str(user.id), file.filename or "screenshot.jpg")
    await storage_client.upload(image_path, content, file.content_type)

    screenshot = await screenshot_service.create_screenshot_record(db, user.id, image_path)
    background_tasks.add_task(process_screenshot, screenshot.id, content, file.content_type)

    return {"id": screenshot.id, "status": screenshot.status}


@router.get("", response_model=list[ScreenshotOut])
async def list_screenshots(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await screenshot_service.list_screenshots(db, user.id)


@router.get("/{screenshot_id}", response_model=ScreenshotOut)
async def get_screenshot(
    screenshot_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await screenshot_service.get_screenshot(db, user.id, screenshot_id)


@router.post("/{screenshot_id}/confirm", response_model=TransactionOut)
async def confirm_screenshot(
    screenshot_id: uuid.UUID,
    data: ScreenshotConfirm,
    background_tasks: BackgroundTasks,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    transaction = await screenshot_service.confirm_screenshot(db, user.id, screenshot_id, data)
    if transaction.type == "expense":
        background_tasks.add_task(check_budget_thresholds, user.id)
    return transaction


@router.post("/{screenshot_id}/reject", response_model=ScreenshotOut)
async def reject_screenshot(
    screenshot_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await screenshot_service.reject_screenshot(db, user.id, screenshot_id)
