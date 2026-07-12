# TASK-003 — Local Persistence and API

- Status: Done
- Milestone: M1 Persistence
- Created: 2026-07-12
- Updated: 2026-07-12
- Branch: `codex/task-003-local-persistence-api`
- Commit: `feat: add local case persistence API` (hash reported after commit)

## Related requirements and decisions

- Requirements: FR-007·FR-507 persistence/version subset, FR-701~FR-704 API-state subset, NFR-002, NFR-006, NFR-008~NFR-012 relevant subset, U-026, U-027
- Decisions: DEC-001, DEC-002, DEC-007~DEC-016, DEC-024
- Architecture: ARCH-001~ARCH-005, ARCH-009, ARCH-010
- Security: SEC-001~SEC-004, SEC-011~SEC-019
- Tests: IT-DB-001~003, IT-API-001~003; IT-API-004 remains TASK-009 hardening ownership except existing header regression

## Goal

승인된 SQLite·SQLAlchemy·Alembic을 사용해 사건과 immutable input snapshot, pending generation run, safe finding·artifact metadata를 로컬에 저장한다. FastAPI에는 부분 저장·목록·조회·optimistic version update·generation readiness/pending-run 조회 계약을 추가하되 실제 mock draft 생성은 TASK-006으로 남긴다.

## In scope

- SQLAlchemy 2.0 declarative models and SQLite engine/session factory
- create-only Alembic initial migration and programmatic upgrade helper
- `CaseRepository` port and SQLAlchemy adapter
- case → immutable snapshot → generation run → finding/artifact relationships
- transaction rollback, foreign keys, unique/version/check constraints
- POST/GET/PATCH case API, POST pending generation request and GET run status
- 404, 409, sanitized 422 and generic safe error envelopes
- app factory repository injection and local default migration startup
- synthetic SQLite/API integration tests

## Out of scope

- case, snapshot, run or artifact deletion/reset endpoints
- destructive migration, downgrade automation or existing-data rewrite
- draft block, claim, structure, DOCX binary or real generation persistence
- actual mock provider execution and run transition beyond `pending`
- file upload, authentication, external AI/search, remote DB or deployment
- real invention data, secrets or non-local storage

## Preconditions

- TASK-002 local commit `535b66c` complete
- DEC-013 approves `sqlalchemy` and `alembic`
- current stable compatible versions verified from official package sources before locking
- clean worktree on `codex/task-003-local-persistence-api`

## Expected files

- `pyproject.toml`, `requirements.lock`
- `alembic.ini`, `alembic/env.py`, `alembic/versions/*`
- `backend/patentpilot/ports/*`
- `backend/patentpilot/adapters/persistence/*`
- `backend/patentpilot/application/*`
- `backend/patentpilot/api/v1/cases.py`, API schemas/error handlers
- `backend/tests/persistence/*`, `backend/tests/api/*`
- `backend/patentpilot/main.py`, `scripts/setup.ps1` if migration startup/setup needs wiring
- `docs/PROGRESS.md`, this task file

## Detailed implementation steps

1. Record this active task and install only approved exact SQLAlchemy/Alembic versions.
2. Define bounded ORM metadata with SQLite FK enforcement and immutable snapshot rows.
3. Create a create-only initial Alembic migration and verify it on an empty temporary database.
4. Implement repository transactions, case creation/list/detail, expected-version update, snapshot history and pending run persistence.
5. Add application services that derive case readiness from the stored latest snapshot without inventing missing data.
6. Add bounded API schemas, dependency injection and safe 404/409/422/500 mappings.
7. Verify rollback, FK relationships, immutable snapshots, monotonic version and endpoint contracts with synthetic data.
8. Run full regression, independent review, fix Critical/High findings and create one local commit.

## Acceptance criteria

- [x] Initial Alembic upgrade creates only the approved local tables, constraints and indexes on empty SQLite.
- [x] SQLite foreign-key enforcement is enabled for every connection.
- [x] Partial case create persists version 1 and one immutable canonical `InputSnapshot`.
- [x] PATCH requires the current expected version, creates a new snapshot and never mutates the prior JSON.
- [x] Concurrent/stale version updates return 409 without partial writes.
- [x] Case list/detail and pending run retrieval are deterministic and return only bounded public schemas.
- [x] Generation request returns 409 when DEC-024 readiness blocks; a ready supported case creates one `pending` mock run without drafting text.
- [x] Repository exceptions roll back the whole transaction and preserve prior rows.
- [x] 404, 409, 422 and unexpected errors expose no input body, local path, SQL, stack trace or secret.
- [x] No delete/reset/upload/auth/external provider endpoint exists.
- [x] Full quality gates pass with Critical 0 and High 0; one local commit is created without push.

## Stop conditions

- A destructive migration, data deletion/reset or non-SQLite database is required.
- A production dependency outside DEC-013 is required.
- Completing the endpoint requires actual provider generation, chemistry or claim policy outside this task.
- A real secret, external connection or real invention fixture is required.

## Rollback

- Revert only this task's migration/code commit if explicitly requested.
- Do not downgrade, delete or reset any existing database.
- Temporary synthetic test databases are isolated and may be disposed by the test harness only.
- Never force-push, reset or overwrite user changes.

## Verification log

- Approved production dependencies locked: `SQLAlchemy==2.0.51`, `alembic==1.18.5`; `requirements.lock` exactly matches `pip freeze` and `pip check` passes.
- Empty-DB Alembic upgrade, repeat upgrade, disabled destructive downgrade, ORM metadata drift check and five-table/trigger inspection — pass.
- TASK-related API, persistence, runtime and config regression — 78 passed, 1 skipped. The skip is an OS-privilege-dependent directory symlink creation; simulated Windows junction and dangling-reparse regressions pass.
- Real SQLite two-thread CAS regression — exactly one update and one conflict, final version 2, two immutable snapshots.
- Real Alembic/SQLite API regression — create 201, PATCH 200, stale PATCH 409, pending generation 202 and retrieval 200.
- `scripts/check.ps1` — pass: backend 337 passed/1 skipped, branch-aware coverage 88.49%; frontend 20 passed, branch coverage 97.05%; production build and HTTP health/runtime smoke pass.
- Request boundary regression covers canonical production same-origin, hostile/missing Origin, exact JSON, 16 MiB body cap, unknown/duplicate query, safe 422/500, security headers and disabled Uvicorn access/error leakage.
- `npm audit --omit=dev --audit-level=high` — 0 vulnerabilities; approved direct-dependency boundary unchanged except SQLAlchemy/Alembic.
- Credential-shaped secret, tracked confidential/generated artifact, SQLite DB/WAL/SHM/journal ignore, no-external-client and `git diff --check` audits — pass.
- No external AI, real secret, real invention data, destructive data action, remote push, PR, release or deployment was used.

## Review findings

- Resolved High: production FastAPI same-origin POST/PATCH was rejected because only Vite origins were accepted; an exact canonical loopback Host-derived origin is now allowed without widening CORS.
- Resolved High: state-changing request bodies were unbounded; declared and streamed bodies are capped before JSON parsing, chunked/ambiguous lengths fail closed, and error bodies remain static.
- Resolved High: unknown query data and unexpected exceptions could reach Uvicorn access/error logs; query keys are allowlisted, access logging is disabled for both launch paths, and the outer boundary consumes unexpected errors safely.
- Resolved High: dangling junctions could bypass an `exists()` gate; every path component is now checked for symlink/junction/reparse state even when its target is absent.
- Resolved High QA gap: concurrent CAS and real-persistence PATCH/stale behavior lacked permanent evidence; thread-barrier and actual SQLite API regressions now cover both.
- Resolved hardening findings: canonical JSON reserialization, timestamp order, Windows ADS artifact paths, bounded SQL pagination, DB lock translation and ORM/migration constraint parity now fail closed.
- Independent final persistence, API and security re-reviews: Critical 0, High 0, scope violation 0.

## Completion report

- Phase and task: G6 COMMIT, TASK-003 local-persistence-api.
- Requirements implemented: approved local SQLite storage, immutable versioned input snapshots, transaction/CAS contracts, bounded case APIs and readiness-gated pending mock runs.
- Files changed: exact dependency manifests; Alembic config/revision; persistence ports/adapters; application services; API schemas/routes/error/request boundaries; synthetic persistence/API tests; Git ignore and orchestration records.
- Commands and outcomes: format, Ruff, strict mypy, migration/drift, narrow/full pytest, coverage, frontend checks/build, pip/npm integrity, HTTP smoke and security/artifact audits all passed with the results above.
- Checks not run: browser visual, responsive and accessibility checks are not applicable to this backend/persistence task; actual draft, chemistry, claim and DOCX flows remain their assigned later tasks. No destructive downgrade was executed beyond verifying that it fails before schema loss.
- Review findings fixed: all reproducible Critical/High path, concurrency, same-origin, body-boundary and logging findings listed above.
- Documentation updated: this task record and `docs/PROGRESS.md`; PRD and accepted decisions were not rewritten.
- Remaining risks/backlog: SQLite data is plaintext and relies on the local OS account boundary; retention, deletion and backup policy remains unresolved before real-case use; pending runs contain no generated draft until TASK-006.
- Local commit: `feat: add local case persistence API`; hash is reported after Git creates it.
- Next automatic action: create TASK-004 structure-validation from this local checkpoint without any remote operation.
