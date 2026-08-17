"""Persistent Fleet Runner entities. Inventory credentials are intentionally absent."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Optional

from flask_login import UserMixin
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utcnow() -> datetime:
    """Return a naive UTC timestamp for database portability."""
    return datetime.utcnow()


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESSFUL = "successful"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TargetStatus(str, enum.Enum):
    PENDING = "pending"
    CONNECTING = "connecting"
    RUNNING = "running"
    SUCCESSFUL = "successful"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    SKIPPED = "skipped"


class User(UserMixin, db.Model):
    """Authenticated application operator."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active_account: Mapped[bool] = mapped_column(Boolean, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def is_active(self) -> bool:
        return self.is_active_account

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Job(db.Model):
    """One immutable script submission and its execution settings."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[Optional[str]] = mapped_column(Text)
    script: Mapped[str] = mapped_column(Text)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False), default=JobStatus.PENDING, index=True
    )
    max_concurrency: Mapped[int] = mapped_column(Integer, default=5)
    ssh_timeout: Mapped[int] = mapped_column(Integer, default=30)
    continue_on_errors: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    worker_id: Mapped[Optional[str]] = mapped_column(String(255))
    heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    created_by: Mapped[User] = relationship()
    targets: Mapped[list["JobTarget"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="JobTarget.id"
    )

    @property
    def duration_seconds(self) -> float | None:
        if not self.started_at:
            return None
        return ((self.completed_at or utcnow()) - self.started_at).total_seconds()


class JobTarget(db.Model):
    """Execution state for one inventory row, without credentials."""

    __tablename__ = "job_targets"
    __table_args__ = (
        Index("ix_job_targets_claim", "job_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    inventory_id: Mapped[str] = mapped_column(String(255), index=True)
    owner_snapshot: Mapped[Optional[str]] = mapped_column(String(255))
    hostname_snapshot: Mapped[str] = mapped_column(String(255))
    ip_snapshot: Mapped[str] = mapped_column(String(255))
    username_snapshot: Mapped[str] = mapped_column(String(255))
    status: Mapped[TargetStatus] = mapped_column(
        Enum(TargetStatus, native_enum=False), default=TargetStatus.PENDING, index=True
    )
    output: Mapped[Optional[str]] = mapped_column(Text)
    error: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)

    job: Mapped[Job] = relationship(back_populates="targets")
    attempts: Mapped[list["TargetAttempt"]] = relationship(
        back_populates="target", cascade="all, delete-orphan", order_by="TargetAttempt.id"
    )

    @property
    def duration_seconds(self) -> float | None:
        if not self.started_at:
            return None
        return ((self.completed_at or utcnow()) - self.started_at).total_seconds()


class TargetAttempt(db.Model):
    """Permanent retry history for a job target."""

    __tablename__ = "target_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int] = mapped_column(ForeignKey("job_targets.id"), index=True)
    attempt_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[TargetStatus] = mapped_column(Enum(TargetStatus, native_enum=False))
    output: Mapped[Optional[str]] = mapped_column(Text)
    error: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    target: Mapped[JobTarget] = relationship(back_populates="attempts")
