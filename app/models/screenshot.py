import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class PaymentScreenshot(Base):
    __tablename__ = "payment_screenshots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True
    )
    image_path: Mapped[str] = mapped_column(String, nullable=False)
    raw_extracted_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    confidence_level: Mapped[str | None] = mapped_column(String(10), nullable=True)  # high/medium/low
    # processing -> pending_review -> confirmed/rejected (or failed on extraction error)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="processing")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
