import uuid

from app.db.session import AsyncSessionLocal
from app.services import budget_service, notification_service


async def check_budget_thresholds(user_id: uuid.UUID, currency: str = "INR") -> None:
    """Scheduled after a transaction is created/updated to raise a notification
    the moment a budget crosses its alert threshold.
    """
    async with AsyncSessionLocal() as db:
        for progress in await budget_service.list_budget_progress(db, user_id):
            if progress.is_over_threshold:
                await notification_service.notify_budget_threshold_breach(
                    db, user_id, progress.category_name, progress.used_pct, currency
                )
