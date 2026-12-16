# NEXUS Verify — Progress

## Milestone 1: Repository foundation

**Status:** Files published; runtime tests not yet executed in this environment.

- [x] Document product purpose and current security boundary.
- [x] Add Python package metadata and dependencies.
- [x] Add explicit verification state machine.
- [x] Add SQLite persistence layer.
- [x] Add FastAPI job/evidence endpoints.
- [x] Add unit tests for success, failure, illegal transitions, and revision invalidation.
- [ ] Run test suite in a configured Python environment.
- [ ] Add CI workflow and verify its result.

## Known limitations

- Evidence is currently submitted to the API; the service does not independently execute tests.
- No GitHub webhook/checkout integration yet.
- No isolated code runner yet.
- Authentication and authorization are not implemented; do not expose this API publicly as-is.

## Next milestone

Add CI, API integration tests, authentication, and a separately isolated runner design. Automatic execution must remain disabled until the isolation boundary is implemented and tested.
