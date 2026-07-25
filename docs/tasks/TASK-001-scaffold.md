# TASK-001 — Scaffold and Local Toolchain

- Status: Done
- Milestone: M0 Foundation
- Created: 2026-07-12
- Updated: 2026-07-12
- Branch: `codex/task-001-scaffold`
- Commit: `chore: scaffold PatentPilot local stack` (hash reported after commit)

## Related requirements and decisions

- Requirements: NFR-005, NFR-010, NFR-011, U-035, U-037, U-040, U-041
- Decisions: DEC-002, DEC-007~DEC-013, DEC-021~DEC-024
- Architecture: ARCH-001~ARCH-005, ARCH-010, ARCH-011
- Security: SEC-001~SEC-018
- Tests: IT-API-001, ST-CONFIG-001, ST-DEP-001, AUDIT-DOC-001, AUDIT-DEP-001

## Goal

승인된 Python·FastAPI와 React·TypeScript·Vite stack을 초기화하고, 실제 비밀이나 외부 AI 없이 한국어 app shell과 mock-only runtime 상태를 로컬에서 실행·검증할 수 있는 기반을 만든다.

## In scope

- Python 3.12 project metadata와 local `.venv`
- 승인된 backend production dependency와 필요한 development dependency lock
- React·TypeScript·Vite project와 npm lockfile
- 승인된 `ketcher-core`, `ketcher-react`, `ketcher-standalone` dependency 설치
- 최소 backend package와 `GET /api/v1/health`, `GET /api/v1/runtime`
- `PATENTPILOT_*` fail-closed settings
- 한국어 frontend app shell과 backend runtime 상태 표시
- PowerShell 호환 setup, format, lint, type, test, build command
- no-key backend·frontend smoke tests
- README의 검증된 PowerShell setup·run·check 명령 갱신

## Out of scope

- 사건 domain schema와 anti-fabrication rules
- SQLite model, Alembic migration와 case API
- RDKit parsing 또는 structure rendering
- Ketcher editor component integration
- draft, claim, DOCX와 artifact 생성
- 실제 외부 AI·검색·HTTP provider
- 로그인, 파일 업로드, 미국 문서, 배포와 remote operation

## Preconditions

- G0 documents and G1 plan complete
- APG-001 accepted as DEC-023
- APG-002 accepted as DEC-024
- Bundled Python 3.12.13 available
- Node.js 24.17.0 and `npm.cmd` available
- Working tree clean before task activation

## Expected files

- `pyproject.toml`
- Python lock or frozen requirement evidence
- `backend/patentpilot/__init__.py`
- `backend/patentpilot/main.py`
- `backend/patentpilot/core/config.py`
- `backend/tests/test_runtime.py`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/index.html`
- `frontend/src/*`
- frontend TypeScript, Vite, lint and test config
- `scripts/setup.ps1`
- `scripts/check.ps1`
- `scripts/dev.ps1`
- `README.md`
- `.gitignore`
- `docs/PROGRESS.md`
- this task file

## Detailed implementation steps

1. Record `In Progress` in this file and `docs/PROGRESS.md`.
2. Create `codex/task-001-scaffold` from local `main`.
3. Create Python project metadata with only approved production dependencies.
4. Create `.venv` using the verified Python 3.12 runtime and install backend dependencies.
5. Create React·TypeScript·Vite metadata with approved Ketcher packages and minimal dev tooling.
6. Install frontend dependencies with `npm.cmd` and capture exact lockfile.
7. Implement fail-closed settings and health/runtime endpoints.
8. Implement a Korean app shell that displays mock-only and no-egress status.
9. Add backend and frontend smoke tests.
10. Add PowerShell scripts and verify their commands in this workspace.
11. Update README with commands that actually passed.
12. Run verification, review the diff, fix Critical/High findings, update progress and commit locally.

## Tests and commands

Planned; replace with exact executed commands and outcomes during G4.

- Python format and lint
- Python type check
- Python unit tests
- frontend format and lint
- frontend type check
- frontend unit tests
- frontend production build
- no-key backend health/runtime HTTP smoke
- production dependency allowlist audit

## Acceptance criteria

- [x] Python 3.12 environment installs without unapproved production dependencies.
- [x] Frontend lock contains the approved React·Ketcher runtime packages including `ketcher-standalone`.
- [x] `PATENTPILOT_AI_PROVIDER!=mock` or either external/outbound flag `true` causes startup failure.
- [x] health/runtime endpoints expose no secret and report KR·ko·mock·external-disabled state.
- [x] Korean app shell builds and renders runtime safety state.
- [x] No API key or actual invention data is needed for tests.
- [x] Format, lint, type, unit and production build checks pass.
- [x] README commands are verified in PowerShell.
- [x] No Critical or High review finding remains.
- [x] Only task-related files are committed locally; no push occurs.

## Stop conditions

- Any required production dependency is outside DEC-013 or DEC-023.
- Approved package versions cannot coexist without major architecture or scope change.
- Python 3.12 or Node toolchain cannot build the approved stack after three evidence-based attempts.
- Setup needs an actual secret, paid service or external invention-data transmission.
- A destructive filesystem, database or Git operation becomes necessary.

## Rollback

- Do not delete user data; this task creates no production data.
- Revert only files introduced by this task through its local commit if explicitly requested.
- `.venv`, `node_modules` and build outputs remain Git-ignored local artifacts and may be recreated.
- Never reset, force-push or overwrite user changes.

## Verification log

- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1` — pass; exact Python and npm locks installed without a key or `.env` creation.
- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1` — pass; full quality suite, production build and spawned-process HTTP health/runtime smoke completed, with no residual process.
- `python -m ruff format --check backend` and `python -m ruff check backend` — pass.
- `python -m mypy backend\patentpilot backend\tests` — pass, 11 source files.
- `python -m pytest ... --cov-fail-under=80` — 23 passed; backend branch-aware total 89.86%.
- `npm.cmd run format:check`, `lint`, `typecheck` — pass.
- `npm.cmd run test:coverage` — 20 passed; statements/lines/functions 100%, branches 97.05%.
- `npm.cmd run build` — pass; Vite production bundle generated under ignored `frontend/dist`.
- `npm.cmd ls --all` — pass; React 18.3.1 satisfies Ketcher and `miew-react` peers.
- `npm.cmd audit --omit=dev --audit-level=high` — 0 vulnerabilities.
- Python production allowlist, `pip check`, PowerShell AST, local Markdown link, credential-shaped secret and tracked confidential-artifact audits — pass.

## Review findings

- Resolved High: React 19 conflicted with Ketcher's transitive `miew-react`; aligned React/DOM and types to the compatible 18.3 line and verified the full tree.
- Resolved High: stale optional `yaml` package was extraneous; pruned and verified only the legitimate transitive YAML remains.
- Resolved High: Starlette 1.3 TestClient requires `httpx2`; replaced the deprecated dev client and refreshed the exact Python lock.
- Resolved High: setup previously re-resolved transitive Python packages; it now installs `requirements.lock` and then the editable package with `--no-deps`.
- Resolved High: runtime guard status previously trusted a boolean; it now verifies the actual DNS, `connect` and `connect_ex` monkeypatch identities and tests IPv4/IPv6 denial.
- Resolved High: fixed-port smoke could accept another process; it now uses an ephemeral loopback port, checks its spawned PID and cleans only that PID.
- Resolved High: development reload could leave a child worker; reload was removed and only the spawned backend PID is cleaned.
- Resolved High: TypeScript emitted config/build-info artifacts and frontend branches were under-tested; outputs now stay ignored and contract tests reach 97.05% branch coverage.
- Independent final re-review: Critical 0, High 0.

## Completion report

- Phase and task: G6 COMMIT, TASK-001 scaffold.
- Requirements implemented: NFR-005, NFR-010, NFR-011, U-035, U-037, U-040, U-041 foundation scope.
- Files changed: backend/runtime shell, frontend Korean shell, exact locks, PowerShell scripts, README and orchestration records.
- Checks not executed: browser visual/responsive and accessibility automation are deferred to UI and final E2E tasks; no Ketcher editor exists in this task.
- Remaining risks: application guard is not an OS sandbox; Ketcher editor, persistence, chemistry, drafting, claims and DOCX remain later tasks.
- Local commit: `chore: scaffold PatentPilot local stack`; hash is reported after Git creates it.
- Next action: TASK-002 domain contracts after the local commit; no remote push.
