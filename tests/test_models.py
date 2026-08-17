"""Persistence model tests."""

from app.extensions import db
from models import Job, JobTarget, User


def test_user_password_is_hashed(app):
    with app.app_context():
        user = User.query.filter_by(username="operator").one()
        assert user.password_hash != "long-test-password"
        assert user.check_password("long-test-password")


def test_job_duration_and_relationships(app, user_id):
    with app.app_context():
        job = Job(name="Audit", script=":put ok", created_by_id=user_id)
        job.targets.append(
            JobTarget(
                inventory_id="1", hostname_snapshot="r1", ip_snapshot="192.0.2.1",
                username_snapshot="admin",
            )
        )
        db.session.add(job)
        db.session.commit()
        assert job.targets[0].job_id == job.id
        assert not hasattr(job.targets[0], "password")
