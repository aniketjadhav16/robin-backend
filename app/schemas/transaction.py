import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.date_utils import to_naive_utc

TransactionType = Literal["income", "expense"]
TransactionSource = Literal["manual", "screenshot", "bank_sync"]
TransactionStatus = Literal["confirmed", "pending_review"]


class TransactionCreate(BaseModel):
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    amount: float = Field(gt=0)
    currency: str = "INR"
    type: TransactionType
    merchant_name: str | None = None
    description: str | None = None
    date: datetime
    payment_method: str | None = None
    upi_reference_number: str | None = None

    _normalize_date = field_validator("date")(to_naive_utc)


class TransactionUpdate(BaseModel):
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    amount: float | None = Field(default=None, gt=0)
    currency: str | None = None
    type: TransactionType | None = None
    merchant_name: str | None = None
    description: str | None = None
    date: datetime | None = None
    payment_method: str | None = None

    _normalize_date = field_validator("date")(to_naive_utc)


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID | None
    category_id: uuid.UUID | None
    category_name: str | None = None
    amount: float
    currency: str
    type: str
    merchant_name: str | None
    description: str | None
    date: datetime
    payment_method: str | None
    source: str
    upi_reference_number: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class TransactionFilters(BaseModel):
    date_from: datetime | None = None
    date_to: datetime | None = None
    category_id: uuid.UUID | None = None
    type: TransactionType | None = None
    search: str | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)

    _normalize_date_from = field_validator("date_from")(to_naive_utc)
    _normalize_date_to = field_validator("date_to")(to_naive_utc)
