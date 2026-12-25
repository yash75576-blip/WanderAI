"""google sign-in

Revision ID: 20261226_0002
Revises: 20260827_0001
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20261226_0002"
down_revision: str | None = "20260827_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as table:
        table.add_column(sa.Column("google_id", sa.String(length=255), nullable=True))
        table.alter_column("hashed_password", existing_type=sa.String(length=255), nullable=True)
        table.create_index("ix_users_google_id", ["google_id"], unique=True)


def downgrade() -> None:
    # Accounts without a password get a value that no password can match.
    op.execute("UPDATE users SET hashed_password = '!' WHERE hashed_password IS NULL")
    with op.batch_alter_table("users") as table:
        table.drop_index("ix_users_google_id")
        table.alter_column("hashed_password", existing_type=sa.String(length=255), nullable=False)
        table.drop_column("google_id")
