import logging
import uuid

from app.db.session import AsyncSessionLocal
from app.services import ocr_service, screenshot_service

logger = logging.getLogger("robin.screenshots")


async def process_screenshot(screenshot_id: uuid.UUID, image_bytes: bytes, media_type: str) -> None:
    """Invoked via FastAPI BackgroundTasks today; isolated here so it can move
    onto a real task queue (Celery + Redis) later without touching the router
    that schedules it. Takes the raw bytes directly (already read once during
    upload) instead of re-downloading from storage.

    Everything is inside one try/except -- a failure writing the result (not
    just the extraction call) must still flip status to "failed", otherwise
    the row stays "processing" forever and the frontend polls indefinitely.
    """
    try:
        extracted = await ocr_service.extract_transaction_data(image_bytes, media_type)
        confidence = str(extracted.get("confidence") or "low")[:10]
        async with AsyncSessionLocal() as db:
            await screenshot_service.mark_extraction_result(
                db, screenshot_id, extracted, confidence_level=confidence, status="pending_review"
            )
    except Exception as exc:
        logger.exception("Screenshot extraction failed for %s", screenshot_id)
        async with AsyncSessionLocal() as db:
            await screenshot_service.mark_extraction_result(
                db, screenshot_id, {"error": str(exc)}, confidence_level="low", status="failed"
            )
