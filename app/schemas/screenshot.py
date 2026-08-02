import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from app.utils.date_utils import to_naive_utc

ScreenshotStatus = Literal["processing", "pending_review", "confirmed", "rejected", "failed"]


class ExtractedTransactionData(BaseModel):
    """What the vision LLM extracts from a payment screenshot, pre-confirmation."""

    merchant_name: str | None = None
    amount: float | None = None
    date: datetime | None = None
    payment_method: str | None = None
    upi_reference_number: str | None = None
    suggested_category_id: uuid.UUID | None = None
    suggested_category_name: str | None = None


class ScreenshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    transaction_id: uuid.UUID | None
    image_path: str
    raw_extracted_json: dict | None
    confidence_level: str | None
    status: str
    created_at: datetime


class ScreenshotConfirm(BaseModel):
    """Fields the user may correct before the extraction becomes a real transaction."""

    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    amount: float
    currency: str = "INR"
    type: Literal["income", "expense"] = "expense"
    merchant_name: str | None = None
    description: str | None = None
    date: datetime
    payment_method: str | None = None
    upi_reference_number: str | None = None

    _normalize_date = field_validator("date")(to_naive_utc)
