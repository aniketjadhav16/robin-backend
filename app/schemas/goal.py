import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

GoalStatus = Literal["active", "completed", "paused"]
ContributionSource = Literal["manual", "auto_round_up"]


class GoalCreate(BaseModel):
    name: str
    target_amount: float = Field(gt=0)
    target_date: date | None = None
    icon: str | None = None


class GoalUpdate(BaseModel):
    name: str | None = None
    target_amount: float | None = Field(default=None, gt=0)
    target_date: date | None = None
    icon: str | None = None
    status: GoalStatus | None = None


class GoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    target_amount: float
    current_amount: float
    target_date: date | None
    icon: str | None
    status: str
    created_at: datetime
    progress_pct: float = 0


class ContributionCreate(BaseModel):
    amount: float = Field(gt=0)
    date: date
    source: ContributionSource = "manual"


class ContributionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    goal_id: uuid.UUID
    amount: float
    date: date
    source: str
    created_at: datetime
