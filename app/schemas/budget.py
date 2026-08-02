import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BudgetPeriod = Literal["weekly", "monthly"]


class BudgetCreate(BaseModel):
    category_id: uuid.UUID
    amount_limit: float = Field(gt=0)
    period: BudgetPeriod
    start_date: date
    alert_threshold_pct: float = Field(default=80, ge=1, le=100)


class BudgetUpdate(BaseModel):
    amount_limit: float | None = Field(default=None, gt=0)
    alert_threshold_pct: float | None = Field(default=None, ge=1, le=100)


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category_id: uuid.UUID
    amount_limit: float
    period: str
    start_date: date
    alert_threshold_pct: float
    created_at: datetime


class BudgetProgress(BaseModel):
    budget: BudgetOut
    category_name: str
    spent: float
    remaining: float
    used_pct: float
    period_start: date
    period_end: date
    is_over_threshold: bool


class BudgetSuggestion(BaseModel):
    category_id: uuid.UUID
    category_name: str
    suggested_amount: float
    period: BudgetPeriod = "monthly"
