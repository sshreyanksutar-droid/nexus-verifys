import pytest
from nexus_verify.engine import (
    VerificationJob, Status, InvalidTransition, transition,
    record_evidence, finalize, invalidate_if_revision_changed,
)


def make_job():
    return VerificationJob("demo-task", "abc123", ["all tests pass"])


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
