import uuid
from datetime import date

from pydantic import BaseModel


class CategoryBreakdownItem(BaseModel):
    category_id: uuid.UUID | None
    category_name: str
    total: float
    pct_of_total: float
    transaction_count: int


class MonthlySummary(BaseModel):
    period_start: date
    period_end: date
    total_income: float
    total_expense: float
    net_savings: float
    category_breakdown: list[CategoryBreakdownItem]


class SpendingTrendPoint(BaseModel):
    date: date
    total_expense: float


class BudgetVsActualItem(BaseModel):
    category_id: uuid.UUID
    category_name: str
    budgeted: float
    actual: float
    remaining: float
    used_pct: float


class TopMerchantItem(BaseModel):
    merchant_name: str
    total: float
    transaction_count: int
