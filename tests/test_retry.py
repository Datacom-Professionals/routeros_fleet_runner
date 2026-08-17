"""Retry safety and audit-history tests."""

from app.extensions import db
from app.services.jobs import retry_targets
from models import Job, JobStatus, JobTarget, TargetAttempt, TargetStatus


def test_retry_does_not_rerun_success_without_explicit_permission(app, user_id):
    with app.app_context():
        job = Job(name="job", script=":put 1", created_by_id=user_id, status=JobStatus.FAILED)
        successful = JobTarget(
            inventory_id="1", hostname_snapshot="r1", ip_snapshot="1", username_snapshot="u",
            status=TargetStatus.SUCCESSFUL, attempt_count=1,
        )
        failed = JobTarget(
            inventory_id="2", hostname_snapshot="r2", ip_snapshot="2", username_snapshot="u",
            status=TargetStatus.FAILED, attempt_count=1,
        )
        failed.attempts.append(TargetAttempt(attempt_number=1, status=TargetStatus.FAILED))
        job.targets.extend([successful, failed])
        db.session.add(job)
        db.session.commit()
        changed = retry_targets(job, [successful.id, failed.id])
        assert changed == 1
        assert successful.status == TargetStatus.SUCCESSFUL
        assert failed.status == TargetStatus.PENDING
        assert len(failed.attempts) == 1
