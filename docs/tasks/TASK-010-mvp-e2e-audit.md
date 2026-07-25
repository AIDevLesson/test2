# TASK-010 — MVP E2E and Final Audit

- Status: Done
- Milestone: M6 MVP Audit
- Created: 2026-07-13
- Updated: 2026-07-13
- Branch: `codex/task-010-mvp-e2e-audit`
- Commit: `e94445b feat: complete local patent drafting flow`

## Scope

- connect the approved saved-case flow to local mock generation, validation, claims and DOCX download
- preserve same-snapshot chemistry, provenance, no-egress and artifact safety contracts
- verify core, blocker, performance-update, resume and warning E2E flows with synthetic data
- verify accessibility, responsive behavior, production serve and requirement traceability
- run all quality gates and repository final audit through ORCHESTRATOR G9

## Out of scope

- external AI/search, real invention data, upload, authentication, US documents or deployment
- remote push, PR, release or tag

## Acceptance criteria

- [x] Synthetic saved input completes mock draft, supported claims and safe DOCX download locally.
- [x] Invalid structure or unsupported output fails closed without a completed artifact.
- [x] Optional performance values appear only after exact user input and regeneration.
- [x] Page reload resumes persisted case without browser storage.
- [x] UI and DOCX retain professional-review and prior-art-not-searched warnings.
- [x] Production local serve, semantic DOM tests and responsive CSS contracts pass.
- [x] PRD/test/decision/task/commit traceability and full quality gates pass.
- [x] Final review has Critical 0 and High 0, and G9 report records no remote operation.

## Verification

- `scripts/check.ps1`: pass on the final code state
- backend coverage run: 499 passed, 1 Windows junction-privilege skip, 2 timing tests deselected, 88.07% branch-aware coverage
- uninstrumented timing tests: 2 passed without changing their 2-second thresholds
- frontend: 31 passed; statements 85.28%, branches 83.27%, functions 88.88%, lines 87.60%
- Ruff format/lint, strict mypy, `pip check`, Prettier, ESLint, TypeScript and production build: pass
- production same-origin SPA/API HTTP smoke and security headers: pass
- npm production dependency audit: vulnerabilities 0
- synthetic SQLite E2E: valid `CCO`, exact claims, embedded structure DOCX, safe UUID download, no-number first draft, exact `12.3 %` regeneration, resume and invalid-structure blocker pass
- requirement audit: PRD 167 = Included 87 + Partial 45 + Deferred 35; active 132 = test matrix 132; missing/extra 0
- required docs, local links, forbidden docs, tracked sensitive artifacts and credential patterns: all clean
- Word page render evidence from TASK-008 remains valid for the same exporter/package contract

## Checks not executed

- in-app live browser visual automation: the local URL was blocked by the browser control policy after connection setup; no workaround was attempted
- Python vulnerability scanner: not installed; exact lock parity, `pip check`, approved dependency allowlist and npm audit were executed instead

## Review findings

- Resolved High: application flow stopped at a pending run and did not connect mock generation, claims, DOCX persistence or download.
- Resolved High: cases containing a valid user SMILES were reported not ready because trusted local RDKit reassessment was not wired into application readiness.
- Resolved High: unsaved UI changes could be displayed while generation used the previous saved snapshot; generation and prior downloads now invalidate until resave.
- Resolved High: DOCX readback lacked a second post-read reparse/containment check.
- Resolved High: production did not serve the built SPA and API from one origin.
- Open Critical: 0
- Open High: 0

## Deferred Medium/Low

- Add stale-pending recovery metadata for a process crash between pending creation and synchronous completion.
- Persist generation template/schema version on run records so historical regeneration remains explicit across future upgrades.
- Reduce the Ketcher production bundle through approved code-splitting work.
- Re-run live desktop/mobile browser visual checks when the local browser policy permits the URL.
