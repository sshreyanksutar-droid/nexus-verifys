from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .engine import (
    VerificationJob, Status, InvalidTransition, transition,
    record_evidence, finalize, invalidate_if_revision_changed,
)
from .store import JobStore

app = FastAPI(title="NEXUS Verify", version="0.1.0")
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
def list_jobs():
    return store.list()


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job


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
