import uuid
from datetime import datetime

from sqlalchemy import Boolean, Numeric, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class Profile(Base):
    """Extends Supabase's auth.users — do not duplicate auth fields here.

    id has an actual FOREIGN KEY to auth.users(id) at the database level (added
    via raw SQL in the initial migration), but it's deliberately NOT declared
    as a SQLAlchemy ForeignKey here: auth.users lives in Supabase's own schema
    and is never registered in our metadata, so the ORM's flush-order
    dependency resolution (which walks every mapped table's FKs) can't resolve
    it and raises NoReferencedTableError on insert.
    """

    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="INR")
    monthly_income: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
