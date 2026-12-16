# NEXUS Verify

NEXUS Verify is an evidence-backed verification service for AI-generated code. Its central rule: an agent's claim that work is complete is not proof. Verification outcomes must be backed by inspectable evidence tied to an exact source revision.

## Current MVP

- Explicit verification state machine with guarded transitions.
- FastAPI endpoints for creating, inspecting, transitioning, and finalizing jobs.
- SQLite persistence for jobs, evidence, and event history.
- Evidence records bound to a revision identifier.
- Revision-change invalidation.
- Unit tests for success, failure, illegal transitions, and stale evidence.

## Security boundary

**This version does not execute submitted code.** It records evidence supplied to the API. Do not run untrusted code inside the API process. A future runner must use a hardened isolation boundary with strict CPU, memory, time, filesystem, and network limits before automatic execution is enabled.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn nexus_verify.api:app --reload
```

Open http://127.0.0.1:8000/docs for the API.

## Lifecycle

`PROPOSED -> VALIDATING -> EXECUTING_TESTS -> VERIFYING -> ACCEPTED | REJECTED`

Exceptional outcomes: `BLOCKED`, `TIMED_OUT`, and `NEEDS_REVIEW`.

Acceptance requires passing evidence for the exact revision recorded by the job. A changed revision invalidates the prior result.
