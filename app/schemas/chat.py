import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

ChatRole = Literal["user", "assistant"]


class ChatMessageCreate(BaseModel):
    message: str


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    referenced_transaction_ids: list[uuid.UUID]
    created_at: datetime


class ChatConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str | None
    created_at: datetime
