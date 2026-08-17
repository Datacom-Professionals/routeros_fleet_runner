"""Job lifecycle operations shared by web and worker."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from database.inventory import InventoryRepository
from models import Job, JobStatus, JobTarget, TargetStatus
from app.extensions import db


class JobValidationError(ValueError):
    """A safe validation message suitable for an operator."""


def create_job(
    *,
    name: str,
    description: str,
    script: str,
    router_ids: Iterable[str],
    max_concurrency: int,
    ssh_timeout: int,
    continue_on_errors: bool,
    user_id: int,
    inventory: InventoryRepository,
) -> Job:
    """Validate a submission and atomically persist a queued job."""
    ids = list(dict.fromkeys(str(value) for value in router_ids if value))
    if not name.strip():
        raise JobValidationError("Job name is required.")
    if not script:
        raise JobValidationError("Script text is required.")
    if not ids:
        raise JobValidationError("Select at least one router.")
    if not 1 <= max_concurrency <= 100:
        raise JobValidationError("Maximum simultaneous connections must be between 1 and 100.")
    if not 5 <= ssh_timeout <= 3600:
        raise JobValidationError("SSH timeout must be between 5 and 3600 seconds.")

    routers = inventory.get_routers(ids)
    found = {router.id for router in routers}
    if found != set(ids):
        raise JobValidationError("One or more selected routers no longer exist.")

    job = Job(
        name=name.strip(),
        description=description.strip() or None,
        script=script,
        max_concurrency=max_concurrency,
        ssh_timeout=ssh_timeout,
        continue_on_errors=continue_on_errors,
        created_by_id=user_id,
    )
    for router in routers:
        job.targets.append(
            JobTarget(
                inventory_id=router.id,
                owner_snapshot=router.owner,
                hostname_snapshot=router.hostname,
                ip_snapshot=router.ip,
                username_snapshot=router.username,
            )
        )
    db.session.add(job)
    db.session.commit()
    return job


def retry_targets(job: Job, target_ids: Iterable[int], *, include_successful: bool = False) -> int:
    """Return explicitly selected targets to pending while retaining attempts."""
    selected = set(target_ids)
    changed = 0
    for target in job.targets:
        if target.id not in selected:
            continue
        if target.status == TargetStatus.SUCCESSFUL and not include_successful:
            continue
        if target.status in {TargetStatus.CONNECTING, TargetStatus.RUNNING, TargetStatus.PENDING}:
            continue
        target.status = TargetStatus.PENDING
        target.error = None
        target.started_at = None
        target.completed_at = None
        changed += 1
    if changed:
        job.status = JobStatus.PENDING
        job.started_at = None
        job.completed_at = None
        job.worker_id = None
        job.heartbeat_at = None
        db.session.commit()
    return changed


def finalize_job(job: Job) -> None:
    """Derive the aggregate job status from terminal target states."""
    statuses = {target.status for target in job.targets}
    if statuses == {TargetStatus.SUCCESSFUL}:
        job.status = JobStatus.SUCCESSFUL
    elif TargetStatus.SUCCESSFUL in statuses:
        job.status = JobStatus.PARTIAL
    else:
        job.status = JobStatus.FAILED
    job.completed_at = datetime.utcnow()
    job.heartbeat_at = datetime.utcnow()
