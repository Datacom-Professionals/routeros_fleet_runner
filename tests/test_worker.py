"""Worker execution and status transition tests."""

from app.extensions import db
from models import Job, JobStatus, JobTarget, TargetStatus
from transports import ExecutionResult
from worker.runner import Worker


class SuccessfulTransport:
    def __init__(self, *_args): pass
    def connect(self): pass
    def execute(self, script):
        return ExecutionResult(output=f"ran:{script}", stderr="", success=True)
    def disconnect(self): pass


def test_worker_claims_executes_and_finalizes(app, user_id, monkeypatch):
    monkeypatch.setattr("worker.runner.SSHTransport", SuccessfulTransport)
    with app.app_context():
        job = Job(name="worker", script=":put ok", created_by_id=user_id)
        job.targets.append(
            JobTarget(
                inventory_id="1", hostname_snapshot="r1", ip_snapshot="192.0.2.1",
                username_snapshot="admin",
            )
        )
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    worker = Worker(app, "test-worker")
    assert worker.claim_job() == job_id
    worker.run_job(job_id)

    with app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == JobStatus.SUCCESSFUL
        assert job.targets[0].status == TargetStatus.SUCCESSFUL
        assert job.targets[0].output == "ran::put ok"
        assert job.targets[0].attempt_count == 1
        assert job.targets[0].attempts[0].status == TargetStatus.SUCCESSFUL
