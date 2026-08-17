"""Consolidated job response view and presentation-cleaning tests."""

from app.extensions import db
from app.services.responses import cleaned_response
from models import Job, JobStatus, JobTarget, TargetAttempt, TargetStatus


def login(client, user_id: int) -> None:
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def create_response_job(app, user_id: int) -> int:
    with app.app_context():
        job = Job(
            name="Identity versions",
            script=":put [/system identity get name]\n:put [/system resource get version]",
            status=JobStatus.PARTIAL,
            created_by_id=user_id,
        )
        successful = JobTarget(
            inventory_id="1",
            owner_snapshot="BDA",
            hostname_snapshot="fw.bda.local",
            ip_snapshot="172.31.254.248",
            username_snapshot="scriptuser",
            status=TargetStatus.SUCCESSFUL,
            attempt_count=2,
        )
        successful.attempts.extend(
            [
                TargetAttempt(
                    attempt_number=1,
                    status=TargetStatus.FAILED,
                    output="[scriptuser@fw.bda.local] > :put [/system identity get name]\nold-name",
                    error="Earlier failure",
                ),
                TargetAttempt(
                    attempt_number=2,
                    status=TargetStatus.SUCCESSFUL,
                    output=(
                        "[scriptuser@fw.bda.local] > :put [/system identity get name]\r\n"
                        "fw.bda.local\r\n"
                        "[scriptuser@fw.bda.local] > :put [/system resource get version]\r\n"
                        "7.20.2 (stable)\r\n[scriptuser@fw.bda.local] > "
                    ),
                ),
            ]
        )
        failed = JobTarget(
            inventory_id="2",
            owner_snapshot="CRP",
            hostname_snapshot="tw1.crp.local",
            ip_snapshot="172.31.254.245",
            username_snapshot="scriptuser",
            status=TargetStatus.TIMED_OUT,
            attempt_count=1,
        )
        failed.attempts.append(
            TargetAttempt(
                attempt_number=1,
                status=TargetStatus.TIMED_OUT,
                output="partial\n  indented value\n\nlast value",
                error="SSH execution timed out",
            )
        )
        empty = JobTarget(
            inventory_id="3",
            owner_snapshot="Empty",
            hostname_snapshot="<script>alert(1)</script>",
            ip_snapshot="192.0.2.3",
            username_snapshot="u",
            status=TargetStatus.FAILED,
            attempt_count=1,
        )
        empty.attempts.append(
            TargetAttempt(
                attempt_number=1,
                status=TargetStatus.FAILED,
                output="",
                error="<img src=x onerror=alert(1)>",
            )
        )
        job.targets.extend([successful, failed, empty])
        db.session.add(job)
        db.session.commit()
        return job.id


def test_response_routes_require_authentication(app, client, user_id):
    job_id = create_response_job(app, user_id)
    assert client.get(f"/jobs/{job_id}/responses").status_code == 302
    assert client.get(f"/jobs/{job_id}/responses?download=1").status_code == 302


def test_response_routes_do_not_access_inventory(app, client, user_id):
    job_id = create_response_job(app, user_id)

    class InventoryMustNotBeUsed:
        def __getattr__(self, _name):
            raise AssertionError("consolidated responses must use stored job data only")

    app.extensions["inventory_repository"] = InventoryMustNotBeUsed()
    login(client, user_id)
    assert client.get(f"/jobs/{job_id}/responses").status_code == 200
    assert client.get(f"/jobs/{job_id}/responses?download=1").status_code == 200


def test_response_job_not_found(client, user_id):
    login(client, user_id)
    assert client.get("/jobs/999/responses").status_code == 404
    assert client.get("/jobs/999/responses?download=1").status_code == 404


def test_response_page_is_one_continuous_latest_attempt_report(app, client, user_id):
    job_id = create_response_job(app, user_id)
    login(client, user_id)
    response = client.get(f"/jobs/{job_id}/responses")

    assert response.status_code == 200
    document = response.get_data(as_text=True)
    assert b"Identity versions" in response.data
    assert b"Job #" in response.data
    assert b"BDA | fw.bda.local | 172.31.254.248 |" in response.data
    assert b"fw.bda.local" in response.data
    assert b"7.20.2 (stable)" in response.data
    assert b":put [/system identity get name]" not in response.data
    assert b"SSH execution timed out" in response.data
    assert b"Timed Out" in response.data
    assert b"No response output." in response.data
    assert "old-name" not in document  # Earlier attempts are not part of this report.
    assert "attempt-select" not in document
    assert "response-card" not in document
    assert "Collapse all" not in document
    assert "Expand all" not in document
    assert "collapse" not in document.lower()
    assert "d-none" not in document
    assert document.count('class="response-result"') == 3


def test_response_page_escapes_untrusted_terminal_fields(app, client, user_id):
    job_id = create_response_job(app, user_id)
    login(client, user_id)
    response = client.get(f"/jobs/{job_id}/responses")

    assert b"<script>alert(1)</script>" not in response.data
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in response.data
    assert b"<img src=x onerror=alert(1)>" not in response.data
    assert b"&lt;img src=x onerror=alert(1)&gt;" in response.data


def test_job_detail_links_to_consolidated_responses(app, client, user_id):
    job_id = create_response_job(app, user_id)
    login(client, user_id)
    response = client.get(f"/jobs/{job_id}")
    assert f'href="/jobs/{job_id}/responses"'.encode() in response.data
    assert b"View all responses" in response.data


def test_download_uses_clean_latest_output_and_utf8_filename(app, client, user_id):
    job_id = create_response_job(app, user_id)
    login(client, user_id)
    response = client.get(f"/jobs/{job_id}/responses?download=1")

    assert response.status_code == 200
    assert response.content_type == "text/plain; charset=utf-8"
    assert (
        response.headers["Content-Disposition"]
        == f'attachment; filename="routeros-fleet-runner-job-{job_id}-responses.txt"'
    )
    text = response.get_data(as_text=True)
    assert "BDA | fw.bda.local | 172.31.254.248 | Successful" in text
    assert "fw.bda.local\n7.20.2 (stable)" in text
    assert ":put [/system identity get name]" not in text
    assert "ERROR: SSH execution timed out" in text
    assert "No response output." in text


def test_cleaner_removes_only_prompts_and_exact_command_echoes():
    raw = (
        "[scriptuser@fw.bda.local] > :put [/system identity get name]\r\n"
        "fw.bda.local\r\n[scriptuser@fw.bda.local] > "
    )
    assert cleaned_response(raw, ":put [/system identity get name]") == "fw.bda.local"


def test_cleaner_falls_back_when_prompted_text_is_not_an_exact_command():
    raw = "[scriptuser@fw.bda.local] > similar but not submitted\nimportant output"
    assert cleaned_response(raw, ":put something else") == raw


def test_cleaner_preserves_multiline_whitespace_and_special_characters():
    raw = "heading\n\n  indented\nkey=<value>&\"quoted\"\n/ip address\n  add address=192.0.2.1"
    assert cleaned_response(raw, ":put unrelated") == raw
