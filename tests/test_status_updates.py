"""Live status endpoint tests."""

from app.extensions import db
from models import Job, JobTarget, TargetStatus


def test_status_endpoint_reports_target_states(app, client, user_id):
    with app.app_context():
        job = Job(name="status", script=":put 1", created_by_id=user_id)
        job.targets.append(
            JobTarget(
                inventory_id="1", hostname_snapshot="r1", ip_snapshot="1",
                username_snapshot="u", status=TargetStatus.RUNNING,
            )
        )
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True
    response = client.get(f"/jobs/{job_id}/status")
    assert response.status_code == 200
    assert response.json["counts"]["running"] == 1
