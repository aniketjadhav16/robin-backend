import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

AccountType = Literal["cash", "bank", "credit_card"]


class AccountCreate(BaseModel):
    name: str
    type: AccountType
    balance: float = 0
    is_primary: bool = False


class AccountUpdate(BaseModel):
    name: str | None = None
    type: AccountType | None = None
    balance: float | None = None
    is_primary: bool | None = None


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: str
    balance: float
    is_primary: bool
    created_at: datetime
