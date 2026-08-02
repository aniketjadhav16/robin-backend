from fastapi import APIRouter

from app.api.v1 import (
    accounts,
    analytics,
    budgets,
    categories,
    chat,
    goals,
    insights,
    notifications,
    screenshots,
    transactions,
    users,
)

api_router = APIRouter()
api_router.include_router(users.router)
api_router.include_router(accounts.router)
api_router.include_router(categories.router)
api_router.include_router(transactions.router)
api_router.include_router(screenshots.router)
api_router.include_router(budgets.router)
api_router.include_router(goals.router)
api_router.include_router(analytics.router)
api_router.include_router(insights.router)
api_router.include_router(chat.router)
api_router.include_router(notifications.router)
