import pytest
from nexus_verify.engine import (
    VerificationJob, Status, InvalidTransition, transition,
    record_evidence, finalize, invalidate_if_revision_changed,
)


def make_job():
    return VerificationJob("demo-task", "abc123", ["all tests pass"])


def move_to_verifying(job):
    transition(job, Status.VALIDATING)
    transition(job, Status.EXECUTING_TESTS)
    transition(job, Status.VERIFYING)


def test_passing_evidence_for_exact_revision_accepts():
    job = make_job()
    transition(job, Status.VALIDATING)
    transition(job, Status.EXECUTING_TESTS)
    record_evidence(job, "pytest", True, "All tests passed", "abc123")
    transition(job, Status.VERIFYING)
    finalize(job)
    assert job.status is Status.ACCEPTED


def test_failed_evidence_rejects():
    job = make_job()
    transition(job, Status.VALIDATING)
    transition(job, Status.EXECUTING_TESTS)
    record_evidence(job, "pytest", False, "One test failed", "abc123")
    transition(job, Status.VERIFYING)
    finalize(job)
    assert job.status is Status.REJECTED


def test_evidence_for_another_revision_needs_review():
    job = make_job()
    transition(job, Status.VALIDATING)
    transition(job, Status.EXECUTING_TESTS)
    record_evidence(job, "pytest", True, "Passed", "old-revision")
    transition(job, Status.VERIFYING)
    finalize(job)
    assert job.status is Status.NEEDS_REVIEW


@pytest.mark.parametrize("target", [Status.ACCEPTED, Status.REJECTED])
def test_public_transition_cannot_set_final_result(target):
    job = make_job()
    move_to_verifying(job)
    with pytest.raises(InvalidTransition, match="only be set by finalize"):
        transition(job, target)


@pytest.mark.parametrize("terminal", [
    Status.ACCEPTED, Status.REJECTED, Status.BLOCKED,
    Status.TIMED_OUT, Status.NEEDS_REVIEW,
])
def test_evidence_cannot_be_added_after_terminal_state(terminal):
    job = make_job()
    if terminal in {Status.ACCEPTED, Status.REJECTED}:
        move_to_verifying(job)
        record_evidence(job, "pytest", terminal is Status.ACCEPTED, "result", "abc123")
        finalize(job)
    else:
        job.status = terminal
    evidence_before = list(job.evidence)
    with pytest.raises(InvalidTransition, match="terminal job"):
        record_evidence(job, "pytest", True, "late evidence", "abc123")
    assert job.evidence == evidence_before


def test_illegal_transition_is_rejected():
    with pytest.raises(InvalidTransition):
        transition(make_job(), Status.ACCEPTED)


def test_changed_source_revision_invalidates_verification():
    job = make_job()
    assert invalidate_if_revision_changed(job, "def456") is True
    assert job.status is Status.NEEDS_REVIEW


def test_unchanged_source_revision_does_not_invalidate():
    job = make_job()
    assert invalidate_if_revision_changed(job, "abc123") is False


def test_finalize_requires_verifying_state():
    with pytest.raises(InvalidTransition, match="VERIFYING"):
        finalize(make_job())


def test_evidence_chain_detects_modified_record():
    from nexus_verify.engine import verify_evidence_chain
    job = make_job()
    record_evidence(job, "pytest", True, "Passed", "abc123")
    record_evidence(job, "lint", True, "Clean", "abc123")
    assert verify_evidence_chain(job)["valid"] is True
    job.evidence[0]["summary"] = "edited after recording"
    result = verify_evidence_chain(job)
    assert result["valid"] is False
    assert result["invalid_index"] == 0


def test_evidence_chain_detects_reordering():
    from nexus_verify.engine import verify_evidence_chain
    job = make_job()
    record_evidence(job, "pytest", True, "Passed", "abc123")
    record_evidence(job, "lint", True, "Clean", "abc123")
    job.evidence.reverse()
    assert verify_evidence_chain(job)["valid"] is False
