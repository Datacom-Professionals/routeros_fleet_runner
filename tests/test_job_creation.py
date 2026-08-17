"""Job submission service tests."""

import pytest

from app.services.jobs import JobValidationError, create_job
from database.inventory import Router
from models import Job


class Inventory:
    def get_routers(self, ids):
        return [Router("1", "Owner", "r1", "192.0.2.1", "admin")] if "1" in ids else []


def test_create_job_snapshots_non_secret_inventory(app, user_id):
    with app.app_context():
        job = create_job(
            name="Upgrade", description="", script="/system resource print",
            router_ids=["1"], max_concurrency=5, ssh_timeout=30,
            continue_on_errors=True, user_id=user_id, inventory=Inventory(),
        )
        assert Job.query.count() == 1
        assert job.targets[0].hostname_snapshot == "r1"
        assert job.script == "/system resource print"


def test_create_job_rejects_missing_router(app, user_id):
    with app.app_context(), pytest.raises(JobValidationError):
        create_job(
            name="Upgrade", description="", script=":put 1", router_ids=["99"],
            max_concurrency=5, ssh_timeout=30, continue_on_errors=True,
            user_id=user_id, inventory=Inventory(),
        )
