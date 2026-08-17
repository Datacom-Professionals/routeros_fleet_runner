"""Durable database-backed job worker."""

from __future__ import annotations

import logging
import os
import signal
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

from sqlalchemy import select

from app import create_app
from app.extensions import db
from app.logging import configure_logging
from app.services.jobs import finalize_job
from models import Job, JobStatus, JobTarget, TargetAttempt, TargetStatus
from transports import SSHTransport, TransportError

LOG = logging.getLogger("fleet.worker")
TERMINAL_STATUSES = {
    TargetStatus.SUCCESSFUL,
    TargetStatus.FAILED,
    TargetStatus.TIMED_OUT,
    TargetStatus.SKIPPED,
}


class Worker:
    """Claim jobs and execute their targets with bounded concurrency."""

    def __init__(self, app, worker_id: str | None = None) -> None:
        self.app = app
        self.worker_id = worker_id or f"{socket.gethostname()}:{os.getpid()}"
        self.stop_event = threading.Event()

    def run_forever(self) -> None:
        LOG.info("Worker started", extra={"event": "worker_started"})
        self.recover_stale_jobs()
        while not self.stop_event.is_set():
            job_id = self.claim_job()
            if job_id is None:
                self.stop_event.wait(self.app.config["WORKER_POLL_SECONDS"])
                continue
            self.run_job(job_id)
        LOG.info("Worker stopped", extra={"event": "worker_stopped"})

    def stop(self, *_args: object) -> None:
        self.stop_event.set()

    def recover_stale_jobs(self) -> None:
        cutoff = datetime.utcnow() - timedelta(seconds=self.app.config["WORKER_STALE_SECONDS"])
        with self.app.app_context():
            stale = Job.query.filter(
                Job.status == JobStatus.RUNNING,
                (Job.heartbeat_at < cutoff) | (Job.heartbeat_at.is_(None)),
            ).all()
            for job in stale:
                for target in job.targets:
                    if target.status in {TargetStatus.CONNECTING, TargetStatus.RUNNING}:
                        if target.attempts and target.attempts[-1].completed_at is None:
                            target.attempts[-1].status = TargetStatus.FAILED
                            target.attempts[-1].error = "Worker interrupted during execution"
                            target.attempts[-1].completed_at = datetime.utcnow()
                        target.status = TargetStatus.PENDING
                        target.error = "Recovered after worker interruption"
                job.status = JobStatus.PENDING
                job.worker_id = None
            db.session.commit()
            if stale:
                LOG.warning("Recovered stale jobs", extra={"event": "jobs_recovered"})

    def claim_job(self) -> int | None:
        with self.app.app_context():
            with db.session.begin():
                job = db.session.execute(
                    select(Job)
                    .where(Job.status == JobStatus.PENDING)
                    .order_by(Job.created_at)
                    .with_for_update()
                    .limit(1)
                ).scalar_one_or_none()
                if job is None:
                    return None
                job.status = JobStatus.RUNNING
                job.worker_id = self.worker_id
                job.started_at = datetime.utcnow()
                job.heartbeat_at = datetime.utcnow()
                return job.id

    def run_job(self, job_id: int) -> None:
        with self.app.app_context():
            job = db.session.get(Job, job_id)
            if job is None:
                return
            pending_ids = [target.id for target in job.targets if target.status == TargetStatus.PENDING]
            max_workers = job.max_concurrency
            continue_on_errors = job.continue_on_errors

        heartbeat_stop = threading.Event()
        heartbeat = threading.Thread(
            target=self._heartbeat_loop, args=(job_id, heartbeat_stop), daemon=True
        )
        heartbeat.start()
        try:
            failed = False
            for offset in range(0, len(pending_ids), max_workers):
                batch = pending_ids[offset : offset + max_workers]
                if failed and not continue_on_errors:
                    self._skip_targets(batch + pending_ids[offset + max_workers :])
                    break
                with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="router") as pool:
                    futures = [pool.submit(self.run_target, job_id, target_id) for target_id in batch]
                    for future in as_completed(futures):
                        try:
                            successful = future.result()
                        except Exception:
                            LOG.exception(
                                "Target task escaped its error boundary",
                                extra={"event": "target_task_exception", "job_id": job_id},
                            )
                            successful = False
                        if not successful:
                            failed = True
                self._heartbeat(job_id)

            with self.app.app_context():
                job = db.session.get(Job, job_id)
                if job is not None:
                    finalize_job(job)
                    db.session.commit()
                    LOG.info(
                        "Job completed",
                        extra={"event": "job_completed", "job_id": job_id},
                    )
        finally:
            heartbeat_stop.set()
            heartbeat.join(timeout=2)

    def run_target(self, job_id: int, target_id: int) -> bool:
        with self.app.app_context():
            target = db.session.get(JobTarget, target_id)
            job = db.session.get(Job, job_id)
            if target is None or job is None or target.status != TargetStatus.PENDING:
                return False
            target.status = TargetStatus.CONNECTING
            target.started_at = datetime.utcnow()
            target.completed_at = None
            target.attempt_count += 1
            attempt = TargetAttempt(
                target=target,
                attempt_number=target.attempt_count,
                status=TargetStatus.CONNECTING,
                started_at=target.started_at,
            )
            db.session.add(attempt)
            db.session.commit()
            attempt_id = attempt.id
            inventory_id = target.inventory_id
            script = job.script
            timeout = job.ssh_timeout

            try:
                credentials = self.app.extensions["inventory_repository"].get_credentials(
                    inventory_id
                )
            except Exception as exc:
                LOG.exception(
                    "Inventory credential lookup failed",
                    extra={"event": "inventory_lookup_failed", "target_id": target_id},
                )
                self._finish_target(
                    target_id,
                    attempt_id,
                    TargetStatus.FAILED,
                    "",
                    f"Inventory lookup failed ({type(exc).__name__})",
                )
                return False
            if credentials is None:
                self._finish_target(
                    target_id, attempt_id, TargetStatus.FAILED, "", "Router no longer exists"
                )
                return False

            transport = SSHTransport(
                credentials.ip,
                credentials.username,
                credentials.password,
                timeout,
                self.app.config["SSH_HOST_KEY_POLICY"],
            )
            try:
                transport.connect()
                self._set_running(target_id, attempt_id)
                result = transport.execute(script)
                status = TargetStatus.SUCCESSFUL if result.success else TargetStatus.FAILED
                error = result.error
                output = result.output + (
                    f"\n[stderr]\n{result.stderr}" if result.stderr else ""
                )
            except TransportError as exc:
                status = TargetStatus.TIMED_OUT if exc.timed_out else TargetStatus.FAILED
                output = ""
                error = str(exc)
            except Exception as exc:  # defensive worker boundary; never persist raw exception text
                LOG.exception(
                    "Unexpected target failure",
                    extra={"event": "target_exception", "job_id": job_id, "target_id": target_id},
                )
                status = TargetStatus.FAILED
                output = ""
                error = f"Unexpected transport error ({type(exc).__name__})"
            finally:
                transport.disconnect()
                del credentials

            self._finish_target(target_id, attempt_id, status, output, error)
            return status == TargetStatus.SUCCESSFUL

    def _set_running(self, target_id: int, attempt_id: int) -> None:
        target = db.session.get(JobTarget, target_id)
        attempt = db.session.get(TargetAttempt, attempt_id)
        if target and attempt:
            target.status = attempt.status = TargetStatus.RUNNING
            db.session.commit()

    def _finish_target(
        self,
        target_id: int,
        attempt_id: int,
        status: TargetStatus,
        output: str,
        error: str | None,
    ) -> None:
        target = db.session.get(JobTarget, target_id)
        attempt = db.session.get(TargetAttempt, attempt_id)
        if target is None or attempt is None:
            return
        now = datetime.utcnow()
        target.status = attempt.status = status
        target.output = attempt.output = output
        target.error = attempt.error = error
        target.completed_at = attempt.completed_at = now
        db.session.commit()
        LOG.info(
            "Target completed",
            extra={"event": "target_completed", "target_id": target_id, "job_id": target.job_id},
        )

    def _skip_targets(self, target_ids: list[int]) -> None:
        with self.app.app_context():
            now = datetime.utcnow()
            targets = JobTarget.query.filter(JobTarget.id.in_(target_ids)).all()
            for target in targets:
                target.status = TargetStatus.SKIPPED
                target.error = "Skipped because continue on errors was disabled"
                target.completed_at = now
            db.session.commit()

    def _heartbeat(self, job_id: int) -> None:
        with self.app.app_context():
            job = db.session.get(Job, job_id)
            if job:
                job.heartbeat_at = datetime.utcnow()
                db.session.commit()

    def _heartbeat_loop(self, job_id: int, stop_event: threading.Event) -> None:
        interval = max(1.0, min(30.0, self.app.config["WORKER_STALE_SECONDS"] / 3))
        while not stop_event.wait(interval):
            try:
                self._heartbeat(job_id)
            except Exception:
                LOG.exception(
                    "Job heartbeat failed",
                    extra={"event": "heartbeat_failed", "job_id": job_id},
                )


def main() -> None:
    app = create_app()
    configure_logging(app.config["LOG_DIR"], app.config["LOG_LEVEL"], "worker")
    worker = Worker(app)
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run_forever()


if __name__ == "__main__":
    main()
