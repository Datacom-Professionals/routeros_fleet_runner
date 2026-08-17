"""Add user administrator role.

Revision ID: 0002
Revises: 0001
"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    # Bootstrap the oldest existing operator as the first administrator.
    op.execute(
        sa.text(
            "UPDATE users SET is_admin = :enabled "
            "WHERE id = (SELECT first_id FROM "
            "(SELECT MIN(id) AS first_id FROM users) AS existing_users)"
        ).bindparams(enabled=True)
    )


def downgrade() -> None:
    op.drop_column("users", "is_admin")
