import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProfileUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    currency: str | None = None
    monthly_income: float | None = None
    onboarding_completed: bool | None = None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str | None
    phone: str | None
    currency: str
    monthly_income: float | None
    onboarding_completed: bool
    created_at: datetime
    email: str | None = None
