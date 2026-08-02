import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError
from app.core.permissions import ensure_found
from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryUpdate


async def list_categories(db: AsyncSession, user_id: uuid.UUID) -> list[Category]:
    result = await db.execute(
        select(Category).where((Category.user_id == user_id) | (Category.user_id.is_(None)))
    )
    return list(result.scalars().all())


async def create_category(db: AsyncSession, user_id: uuid.UUID, data: CategoryCreate) -> Category:
    category = Category(user_id=user_id, **data.model_dump())
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


async def get_category(db: AsyncSession, user_id: uuid.UUID, category_id: uuid.UUID) -> Category:
    result = await db.execute(
        select(Category).where(
            Category.id == category_id, (Category.user_id == user_id) | (Category.user_id.is_(None))
        )
    )
    return ensure_found(result.scalar_one_or_none())


async def update_category(
    db: AsyncSession, user_id: uuid.UUID, category_id: uuid.UUID, data: CategoryUpdate
) -> Category:
    category = await get_category(db, user_id, category_id)
    if category.user_id is None:
        raise ForbiddenError("System categories cannot be modified")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(category, key, value)
    await db.commit()
    await db.refresh(category)
    return category


async def delete_category(db: AsyncSession, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
    category = await get_category(db, user_id, category_id)
    if category.user_id is None:
        raise ForbiddenError("System categories cannot be deleted")
    await db.delete(category)
    await db.commit()
