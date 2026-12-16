from dataclasses import dataclass, field
import hashlib
import json
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Status(str, Enum):
    PROPOSED = "PROPOSED"
    VALIDATING = "VALIDATING"
    EXECUTING_TESTS = "EXECUTING_TESTS"
    VERIFYING = "VERIFYING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    BLOCKED = "BLOCKED"
    TIMED_OUT = "TIMED_OUT"
    NEEDS_REVIEW = "NEEDS_REVIEW"


TERMINAL_STATUSES = {
    Status.ACCEPTED,
    Status.REJECTED,
    Status.BLOCKED,
    Status.TIMED_OUT,
    Status.NEEDS_REVIEW,
}

ALLOWED_TRANSITIONS = {
    Status.PROPOSED: {Status.VALIDATING, Status.BLOCKED},
    Status.VALIDATING: {Status.EXECUTING_TESTS, Status.REJECTED, Status.BLOCKED, Status.TIMED_OUT, Status.NEEDS_REVIEW},
    Status.EXECUTING_TESTS: {Status.VERIFYING, Status.REJECTED, Status.BLOCKED, Status.TIMED_OUT, Status.NEEDS_REVIEW},
    Status.VERIFYING: {Status.NEEDS_REVIEW, Status.BLOCKED},
}


@dataclass
class VerificationJob:
    task_id: str
    revision: str
    acceptance_criteria: list[str]
    id: str = field(default_factory=lambda: str(uuid4()))
    status: Status = Status.PROPOSED
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    evidence: list[dict] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)

    def record_event(self, event: str, details: dict | None = None) -> None:
        self.updated_at = utc_now()
        self.history.append({
            "event": event,
            "at": self.updated_at,
            "status": self.status.value,
            "details": details or {},
        })


class InvalidTransition(ValueError):
    pass


def _apply_transition(job: VerificationJob, target: Status, reason: str = "") -> VerificationJob:
    if target not in ALLOWED_TRANSITIONS.get(job.status, set()) and not (
        job.status is Status.VERIFYING and target in {Status.ACCEPTED, Status.REJECTED}
    ):
        raise InvalidTransition(f"Cannot transition {job.status.value} -> {target.value}")
    previous = job.status
    job.status = target
    job.record_event("STATE_TRANSITION", {
        "from": previous.value, "to": target.value, "reason": reason
    })
    return job


def transition(job: VerificationJob, target: Status, reason: str = "") -> VerificationJob:
    """Apply a non-finalizing transition; final outcomes must go through finalize()."""
    if target in {Status.ACCEPTED, Status.REJECTED}:
        raise InvalidTransition("ACCEPTED and REJECTED can only be set by finalize()")
    if job.status in TERMINAL_STATUSES:
        raise InvalidTransition(f"Job is terminal ({job.status.value}); no further transitions are allowed")
    return _apply_transition(job, target, reason)


def _evidence_digest(item: dict, previous_hash: str) -> str:
    payload = {key: value for key, value in item.items() if key != "integrity_hash"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{previous_hash}:{canonical}".encode("utf-8")).hexdigest()


def verify_evidence_chain(job: VerificationJob) -> dict:
    previous_hash = "0" * 64
    for index, item in enumerate(job.evidence):
        expected = _evidence_digest(item, previous_hash)
        if item.get("integrity_hash") != expected:
            return {"valid": False, "checked": index, "invalid_index": index,
                    "reason": "Evidence content or chain link does not match its hash",
                    "head_hash": previous_hash}
        previous_hash = expected
    return {"valid": True, "checked": len(job.evidence), "invalid_index": None,
            "reason": None, "head_hash": previous_hash}


def record_evidence(job: VerificationJob, kind: str, passed: bool,
                    summary: str, revision: str) -> None:
    if job.status in TERMINAL_STATUSES:
        raise InvalidTransition(f"Cannot add evidence to a terminal job ({job.status.value})")
    item = {
        "kind": kind, "passed": passed, "summary": summary,
        "revision": revision, "recorded_at": utc_now(),
    }
    previous_hash = job.evidence[-1].get("integrity_hash", "0" * 64) if job.evidence else "0" * 64
    item["integrity_hash"] = _evidence_digest(item, previous_hash)
    job.evidence.append(item)
    job.record_event("EVIDENCE_RECORDED", item)


def finalize(job: VerificationJob) -> VerificationJob:
    if job.status is not Status.VERIFYING:
        raise InvalidTransition("A job must be in VERIFYING before it can be finalized")
    matching = [item for item in job.evidence if item["revision"] == job.revision]
    if not matching:
        target, reason = Status.NEEDS_REVIEW, "No evidence for this exact revision"
    elif any(not item["passed"] for item in matching):
        target, reason = Status.REJECTED, "At least one recorded check failed"
    else:
        target, reason = Status.ACCEPTED, "All recorded checks passed"
    return _apply_transition(job, target, reason)


def invalidate_if_revision_changed(job: VerificationJob, current_revision: str) -> bool:
    if current_revision == job.revision:
        return False
    if job.status is Status.NEEDS_REVIEW:
        return True
    job.record_event("VERIFICATION_INVALIDATED", {
        "verified_revision": job.revision, "current_revision": current_revision
    })
    job.status = Status.NEEDS_REVIEW
    job.record_event("STATE_CHANGED", {
        "to": Status.NEEDS_REVIEW.value, "reason": "Source revision changed"
    })
    return True
