# NEXUS Verify

NEXUS Verify is an evidence-backed verification service for AI-generated code. Its central rule: an agent's claim that work is complete is not proof. Verification outcomes must be backed by inspectable evidence tied to an exact source revision.

## Current MVP

- Explicit verification state machine with guarded transitions.
- FastAPI endpoints for creating, inspecting, transitioning, and finalizing jobs.
- SQLite persistence for jobs, evidence, and event history.
- Evidence records bound to a revision identifier.
- SHA-256 hash chaining across evidence records, with an API endpoint to detect record edits or reordering.
- Revision-change invalidation.
- Read-only evidence and event-history endpoints.
- Paginated job listing with status filtering.
- Status summary endpoint for dashboards and monitoring.
- Unit and API tests for success, failure, illegal transitions, stale evidence, and read APIs.
- GitHub Actions workflow configured to run pytest on pushes and pull requests.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/jobs` | Create a verification job |
| GET | `/jobs?status=PROPOSED&limit=50&offset=0` | Filter and paginate jobs |
| GET | `/jobs/{id}` | Retrieve a job |
| GET | `/jobs/{id}/evidence` | Inspect recorded evidence |
| GET | `/jobs/{id}/evidence/verify` | Verify the evidence hash chain and report its integrity status |
| GET | `/jobs/{id}/history` | Inspect lifecycle event history |
| POST | `/jobs/{id}/transition` | Apply a permitted non-final transition |
| POST | `/jobs/{id}/evidence` | Record evidence |
| POST | `/jobs/{id}/finalize` | Finalize from evidence |
| POST | `/jobs/{id}/check-revision` | Invalidate stale verification |
| GET | `/summary` | Aggregate job counts by status |

Interactive API documentation is available at `/docs` when the server is running.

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

## Lifecycle

`PROPOSED -> VALIDATING -> EXECUTING_TESTS -> VERIFYING -> ACCEPTED | REJECTED`

Exceptional outcomes: `BLOCKED`, `TIMED_OUT`, and `NEEDS_REVIEW`.

Acceptance requires passing evidence for the exact revision recorded by the job. A changed revision invalidates the prior result. Evidence records include a SHA-256 hash linked to the previous record; the verification endpoint detects ordinary edits and reordering. This is tamper-evidence, not a digital signature or protection against an attacker who can rewrite the entire database and recompute every hash.
