"""partial unique index on upi_reference_number (exclude soft-deleted rows)

Revision ID: 9f3a1b2c4d5e
Revises: 2c58ed6c9e0a
Create Date: 2026-07-30 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9f3a1b2c4d5e"
down_revision: Union[str, Sequence[str], None] = "2c58ed6c9e0a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("uq_transactions_user_upi_ref", "transactions", type_="unique")
    op.create_index(
        "uq_transactions_user_upi_ref",
        "transactions",
        ["user_id", "upi_reference_number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_transactions_user_upi_ref", table_name="transactions")
    op.create_unique_constraint(
        "uq_transactions_user_upi_ref", "transactions", ["user_id", "upi_reference_number"]
    )
