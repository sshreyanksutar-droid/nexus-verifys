# NEXUS Verify — Progress

## Milestone 1: Repository foundation

**Status:** Published to GitHub. Runtime tests have not yet been executed in this environment.

- [x] Document product purpose and current security boundary.
- [x] Add Python package metadata and dependencies.
- [x] Add explicit verification state machine.
- [x] Add SQLite persistence layer.
- [x] Add FastAPI job/evidence endpoints.
- [x] Add initial unit tests.

## Milestone 2: Verification integrity hardening

**Status:** Code committed; CI execution pending.

- [x] Prevent API callers from setting ACCEPTED or REJECTED through the generic transition function; final outcomes are produced only by finalize().
- [x] Require VERIFYING before finalization.
- [x] Reject evidence submissions after terminal states.
- [x] Add regression tests for direct final-state transitions and late evidence.
- [ ] Confirm GitHub Actions test run passes.

## Known limitations

- Evidence is submitted to the API; the service does not independently execute tests.
- No GitHub webhook/checkout integration yet.
- No isolated code runner yet.
- Authentication and authorization are not implemented; do not expose this API publicly as-is.

## Next milestone

Add API integration tests and CI, then design a separately isolated runner. Automatic execution must remain disabled until its isolation boundary is implemented and tested.
