import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InsightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    content: str
    related_category_id: uuid.UUID | None
    severity: str | None
    is_read: bool
    created_at: datetime
