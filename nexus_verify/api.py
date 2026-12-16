from collections import Counter

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from .engine import (
    VerificationJob, Status, InvalidTransition, transition,
    record_evidence, finalize, invalidate_if_revision_changed,
    verify_evidence_chain,
)
from .store import JobStore

app = FastAPI(title="NEXUS Verify", version="0.2.0")
store = JobStore()


class CreateJob(BaseModel):
    task_id: str = Field(min_length=1, max_length=200)
    revision: str = Field(min_length=1, max_length=200)
    acceptance_criteria: list[str] = Field(min_length=1)


class EvidenceInput(BaseModel):
    kind: str = Field(min_length=1, max_length=100)
    passed: bool
    summary: str = Field(min_length=1, max_length=2000)
    revision: str = Field(min_length=1, max_length=200)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/jobs")
def create_job(data: CreateJob):
    job = VerificationJob(data.task_id, data.revision, data.acceptance_criteria)
    job.record_event("JOB_CREATED", {"task_id": data.task_id, "revision": data.revision})
    store.save(job)
    return job


@app.get("/jobs")
def list_jobs(
    status: Status | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    jobs = store.list()
    if status is not None:
        jobs = [job for job in jobs if job.status is status]
    total = len(jobs)
    return {
        "items": jobs[offset:offset + limit],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job


@app.get("/jobs/{job_id}/evidence")
def get_job_evidence(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return {"job_id": job.id, "revision": job.revision, "evidence": job.evidence}


@app.get("/jobs/{job_id}/evidence/verify")
def verify_job_evidence(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return {"job_id": job.id, **verify_evidence_chain(job)}


@app.get("/jobs/{job_id}/history")
def get_job_history(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return {"job_id": job.id, "history": job.history}


@app.get("/summary")
def get_summary():
    jobs = store.list()
    counts = Counter(job.status.value for job in jobs)
    return {
        "total": len(jobs),
        "by_status": {status.value: counts.get(status.value, 0) for status in Status},
    }


@app.post("/jobs/{job_id}/transition")
def move_job(job_id: str, target: Status, reason: str = ""):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    try:
        transition(job, target, reason)
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from exc
    store.save(job)
    return job


@app.post("/jobs/{job_id}/evidence")
def add_evidence(job_id: str, data: EvidenceInput):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    try:
        record_evidence(job, data.kind, data.passed, data.summary, data.revision)
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from exc
    store.save(job)
    return job


@app.post("/jobs/{job_id}/finalize")
def finish(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    try:
        finalize(job)
    except InvalidTransition as exc:
        raise HTTPException(409, str(exc)) from exc
    store.save(job)
    return job


@app.post("/jobs/{job_id}/check-revision")
def check_revision(job_id: str, current_revision: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    changed = invalidate_if_revision_changed(job, current_revision)
    store.save(job)
    return {"invalidated": changed, "job": job}
