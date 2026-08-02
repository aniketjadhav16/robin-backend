import uuid

from app.db.session import AsyncSessionLocal
from app.services import insight_service, notification_service


async def generate_insights_for_user(user_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        insights = await insight_service.generate_insights_for_user(db, user_id)
        for insight in insights:
            await notification_service.create_notification(
                db,
                user_id,
                type_="ai_insight",
                title="New financial insight",
                body=insight.content,
                action_link="/insights",
            )
        await db.commit()
