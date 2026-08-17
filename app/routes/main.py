"""Authenticated dashboard, router, job, result, and retry routes."""

from __future__ import annotations

from flask import Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.extensions import db
from app.services.jobs import JobValidationError, create_job, retry_targets
from app.services.responses import consolidated_text, response_targets
from database.inventory import InventoryRepository
from models import Job, JobStatus, JobTarget, TargetStatus

main_bp = Blueprint("main", __name__)


def inventory() -> InventoryRepository:
    return current_app.extensions["inventory_repository"]


@main_bp.get("/")
@login_required
def dashboard():
    counts = {
        "routers": len(inventory().list_routers()),
        "running": Job.query.filter(Job.status.in_([JobStatus.PENDING, JobStatus.RUNNING])).count(),
        "failed": Job.query.filter(Job.status.in_([JobStatus.FAILED, JobStatus.PARTIAL])).count(),
    }
    recent = Job.query.order_by(Job.created_at.desc()).limit(10).all()
    return render_template("dashboard.html", counts=counts, recent=recent)


@main_bp.route("/jobs/new", methods=["GET", "POST"])
@login_required
def new_job():
    routers = inventory().list_routers()
    if request.method == "POST":
        try:
            job = create_job(
                name=request.form.get("name", ""),
                description=request.form.get("description", ""),
                script=request.form.get("script", ""),
                router_ids=request.form.getlist("router_ids"),
                max_concurrency=int(request.form.get("max_concurrency", "5")),
                ssh_timeout=int(request.form.get("ssh_timeout", "30")),
                continue_on_errors=request.form.get("continue_on_errors") == "on",
                user_id=current_user.id,
                inventory=inventory(),
            )
        except (JobValidationError, ValueError) as exc:
            flash(str(exc), "danger")
        else:
            flash("Job queued for background execution.", "success")
            return redirect(url_for("main.job_detail", job_id=job.id))
    return render_template("jobs/new.html", routers=routers)


@main_bp.get("/jobs")
@login_required
def job_history():
    page = request.args.get("page", 1, type=int)
    jobs = Job.query.order_by(Job.created_at.desc()).paginate(page=page, per_page=25)
    return render_template("jobs/history.html", jobs=jobs)


@main_bp.get("/jobs/<int:job_id>")
@login_required
def job_detail(job_id: int):
    return render_template("jobs/detail.html", job=db.get_or_404(Job, job_id))


@main_bp.get("/jobs/<int:job_id>/responses")
@login_required
def job_responses(job_id: int):
    job = db.get_or_404(Job, job_id)
    targets = response_targets(job)
    if request.args.get("download") == "1":
        filename = f"routeros-fleet-runner-job-{job.id}-responses.txt"
        return Response(
            consolidated_text(job, targets),
            content_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    return render_template(
        "jobs/responses.html",
        job=job,
        response_targets=targets,
        consolidated=consolidated_text(job, targets),
    )


@main_bp.get("/jobs/<int:job_id>/status")
@login_required
def job_status(job_id: int):
    job = db.get_or_404(Job, job_id)
    counts = dict(
        db.session.query(JobTarget.status, func.count(JobTarget.id))
        .filter(JobTarget.job_id == job.id)
        .group_by(JobTarget.status)
        .all()
    )
    return jsonify(
        status=job.status.value,
        terminal=job.status not in {JobStatus.PENDING, JobStatus.RUNNING},
        counts={status.value: count for status, count in counts.items()},
        targets=[
            {"id": target.id, "status": target.status.value, "duration": target.duration_seconds}
            for target in job.targets
        ],
    )


@main_bp.get("/targets/<int:target_id>")
@login_required
def target_detail(target_id: int):
    return render_template("jobs/target.html", target=db.get_or_404(JobTarget, target_id))


@main_bp.post("/jobs/<int:job_id>/retry-failed")
@login_required
def retry_failed(job_id: int):
    job = db.get_or_404(Job, job_id)
    ids = [
        target.id
        for target in job.targets
        if target.status in {TargetStatus.FAILED, TargetStatus.TIMED_OUT}
    ]
    count = retry_targets(job, ids)
    flash(f"Queued {count} failed router(s) for retry.", "success")
    return redirect(url_for("main.job_detail", job_id=job.id))


@main_bp.post("/jobs/<int:job_id>/retry-selected")
@login_required
def retry_selected(job_id: int):
    job = db.get_or_404(Job, job_id)
    try:
        ids = [int(value) for value in request.form.getlist("target_ids")]
    except ValueError:
        abort(400)
    explicit = request.form.get("include_successful") == "on"
    count = retry_targets(job, ids, include_successful=explicit)
    flash(f"Queued {count} selected router(s) for retry.", "success")
    return redirect(url_for("main.job_detail", job_id=job.id))
