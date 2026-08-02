"""Seeds system default categories (user_id=None) if they don't already exist.

Run once after migrations: `python -m app.db.init_db`
"""
import asyncio

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.category import Category

DEFAULT_CATEGORIES = [
    ("Food & Dining", "utensils", "#F97316", "expense"),
    ("Shopping", "shopping-bag", "#8B5CF6", "expense"),
    ("Transport", "car", "#3B82F6", "expense"),
    ("Bills & Utilities", "receipt", "#EF4444", "expense"),
    ("Entertainment", "film", "#EC4899", "expense"),
    ("Health", "heart-pulse", "#10B981", "expense"),
    ("Groceries", "shopping-cart", "#F59E0B", "expense"),
    ("Rent", "home", "#6366F1", "expense"),
    ("Others", "more-horizontal", "#6B7280", "expense"),
    ("Salary", "wallet", "#22C55E", "income"),
    ("Investments", "trending-up", "#14B8A6", "income"),
    ("Other Income", "plus-circle", "#84CC16", "income"),
]


async def seed_default_categories() -> None:
    async with AsyncSessionLocal() as session:
        existing = await session.execute(select(Category.name).where(Category.user_id.is_(None)))
        existing_names = {row[0] for row in existing.all()}

        for name, icon, color, type_ in DEFAULT_CATEGORIES:
            if name in existing_names:
                continue
            session.add(Category(user_id=None, name=name, icon=icon, color=color, type=type_))

        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed_default_categories())
