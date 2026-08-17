"""Initial Fleet Runner schema.

Revision ID: 0001
Revises:
"""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

job_status = sa.Enum(
    "PENDING", "RUNNING", "SUCCESSFUL", "PARTIAL", "FAILED", "CANCELLED",
    name="jobstatus", native_enum=False,
)
target_status = sa.Enum(
    "PENDING", "CONNECTING", "RUNNING", "SUCCESSFUL", "FAILED", "TIMED_OUT", "SKIPPED",
    name="targetstatus", native_enum=False,
)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(128), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active_account", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_username", "users", ["username"])
    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("script", sa.Text(), nullable=False),
        sa.Column("status", job_status, nullable=False),
        sa.Column("max_concurrency", sa.Integer(), nullable=False),
        sa.Column("ssh_timeout", sa.Integer(), nullable=False),
        sa.Column("continue_on_errors", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime()),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("worker_id", sa.String(255)),
        sa.Column("heartbeat_at", sa.DateTime()),
    )
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_created_at", "jobs", ["created_at"])
    op.create_table(
        "job_targets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("inventory_id", sa.String(255), nullable=False),
        sa.Column("owner_snapshot", sa.String(255)),
        sa.Column("hostname_snapshot", sa.String(255), nullable=False),
        sa.Column("ip_snapshot", sa.String(255), nullable=False),
        sa.Column("username_snapshot", sa.String(255), nullable=False),
        sa.Column("status", target_status, nullable=False),
        sa.Column("output", sa.Text()),
        sa.Column("error", sa.Text()),
        sa.Column("started_at", sa.DateTime()),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
    )
    op.create_index("ix_job_targets_job_id", "job_targets", ["job_id"])
    op.create_index("ix_job_targets_inventory_id", "job_targets", ["inventory_id"])
    op.create_index("ix_job_targets_status", "job_targets", ["status"])
    op.create_index("ix_job_targets_claim", "job_targets", ["job_id", "status"])
    op.create_table(
        "target_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("target_id", sa.Integer(), sa.ForeignKey("job_targets.id"), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", target_status, nullable=False),
        sa.Column("output", sa.Text()),
        sa.Column("error", sa.Text()),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
    )
    op.create_index("ix_target_attempts_target_id", "target_attempts", ["target_id"])


def downgrade() -> None:
    op.drop_table("target_attempts")
    op.drop_table("job_targets")
    op.drop_table("jobs")
    op.drop_table("users")
