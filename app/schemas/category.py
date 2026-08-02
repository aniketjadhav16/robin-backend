import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

CategoryType = Literal["income", "expense"]


class CategoryCreate(BaseModel):
    name: str
    icon: str | None = None
    color: str | None = None
    type: CategoryType


class CategoryUpdate(BaseModel):
    name: str | None = None
    icon: str | None = None
    color: str | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None
    name: str
    icon: str | None
    color: str | None
    type: str
    created_at: datetime
    is_system: bool = False
