# TASK-002 — Domain Contracts and Safety Rules

- Status: Done
- Milestone: M1 Domain
- Created: 2026-07-12
- Updated: 2026-07-12
- Branch: `codex/task-002-domain-contracts`
- Commit: `feat: define PatentPilot domain contracts` (hash reported after commit)

## Related requirements and decisions

- Primary contract requirements: U-002, U-003, FR-001~FR-007 applicable MVP input subset, FR-204~FR-206, FR-301~FR-305 schema subset, FR-504, FR-505 input-contract subset, FR-703 state subset, EX-001, EX-006, EX-009, SC-004, SC-005, AC-012, NFR-001, NFR-003, NFR-012
- Enabling contract contribution only: FR-101~FR-105, NFR-002, NFR-007. Provider generation, persistence, complete claim support and end-to-end completion remain TASK-003, TASK-006, TASK-007 and TASK-010 scope.
- Decisions: DEC-001~DEC-004, DEC-007, DEC-014~DEC-016, DEC-019, DEC-020, DEC-024, PDEC-003
- Architecture: ARCH-004, ARCH-005, ARCH-009, ARCH-010
- Security: SEC-009, SEC-019, SEC-023, SEC-031, SEC-024·SEC-033 schema/domain subset, AF-001~AF-004, AF-008~AF-009
- Tests: UT-INPUT-001~002, UT-PROV-001~002, UT-PERF-001 validator subset, UT-AF-001~004, UT-AF-006, CT-MOCK-002~003 schema-only subset, CT-PRIOR-001 domain-model subset

## Goal

저장소, UI, chemistry engine 또는 model provider에 의존하지 않는 단일 Python domain contract를 정의한다. 부분 저장 가능한 발명 입력, immutable snapshot, provenance와 source reference, 7개 명세서 절·청구항 schema, validation finding, DEC-024 generation readiness 및 보수적 anti-fabrication 규칙을 결정론적으로 검증한다.

## In scope

- KR·ko·registrability-first·mock 전용 enum과 case/run 상태 enum
- 발명 유형, 부분 입력, 사용자 성능값과 immutable `InputSnapshot`
- provenance와 disposition을 분리한 source-reference contract
- 정확히 7개 명세서 절과 claims block을 갖는 draft contract
- claim·limitation의 persistence-independent schema와 기본 번호·parent 불변식
- prior-art `not_searched`와 사용자 입력 기반 고지 contract
- `ValidationFinding`, safe code/message와 blocking severity
- DEC-024 필수 입력·구조 상태 기반 generation readiness
- 사용자 입력 밖 특허번호·수치·실시 단정·검색 완료 표현·전략 불일치·source 없는 실질 주장에 대한 anti-fabrication finding
- synthetic fixture만 사용하는 domain unit/contract tests

## Out of scope

- SQLAlchemy, Alembic, SQLite와 API endpoint
- RDKit parsing, canonical SMILES, image와 structure-to-claim 검증
- model provider, prompt, 실제 draft text 생성과 retry
- claim support graph reachability·cycle 검증과 claim text 생성
- 성능값 추가 후 절 재생성과 충돌 정책(UT-PERF-002~003)
- schema-invalid provider output 처리(UT-AF-005)와 실제 mock provider behavior
- DOCX, artifact path/hash/package 검증
- `draft_warning`은 canonical short label contract만 제공한다. SECURITY §7의 전체 UI·DOCX 면책문구 표시는 TASK-005와 TASK-008에서 완성한다.
- 외부 AI·검색·실제 특허 또는 발명 데이터

## Preconditions

- TASK-001 local commit `d1e542e` 완료
- DEC-024 최소 입력·구조·claim·export blocker matrix 승인
- Pydantic가 승인된 production dependency로 설치됨
- working tree clean and branch `codex/task-002-domain-contracts`

## Expected files

- `backend/patentpilot/domain/__init__.py`
- domain enum, model, readiness and anti-fabrication modules
- `backend/tests/domain/*`
- `docs/PROGRESS.md`
- `docs/TEST_PLAN.md`
- `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/IMPLEMENTATION_PLAN.md` traceability header and task-ownership corrections
- this task file

## Detailed implementation steps

1. 이 task와 `docs/PROGRESS.md`를 `In Progress`로 기록한다.
2. 문서의 enum·entity·DEC-024·AF 규칙을 persistence-independent contract로 축소한다.
3. 모든 Pydantic model을 extra-forbid, frozen, 길이·식별자 제한으로 정의한다.
4. 부분 입력은 허용하되 immutable snapshot과 사용자 source reference를 일관되게 생성·검증한다.
5. draft 절 순서·유일성, claim 기본 parent, prior-art 고지와 provenance 불변식을 구현한다.
6. generation readiness가 누락 필드와 적용되는 structure 상태를 stable finding으로 반환하게 한다.
7. anti-fabrication validator가 지원되지 않은 위험 사실을 자동 보정하지 않고 blocker로 반환하게 한다.
8. synthetic-only unit/contract tests와 coverage를 추가한다.
9. 전체 backend/frontend regression, review, Critical/High 수정과 local commit을 수행한다.

## Tests and commands

- Narrow domain pytest and branch coverage
- Python format, lint and strict mypy
- Full backend regression and coverage ≥80%
- Existing frontend format, lint, type, tests and production build
- dependency allowlist, secret and diff audit

## Acceptance criteria

- [x] Partial input is valid, but DEC-024 missing required fields return stable blocking findings.
- [x] KR, ko, registrability-first and mock-only values cannot drift.
- [x] Input snapshots and nested domain values are immutable and reject unknown fields.
- [x] Provenance cannot claim `source_grounded` without a verified source or auto-promote a user-entered patent number.
- [x] Draft schema has exactly the approved 7 sections plus claims block in canonical order.
- [x] Missing optional content remains `[입력 필요]` with `missing_input`.
- [x] A completely empty case can be saved but cannot start generation; the CT-MOCK-003 subset means missing optional fields on an otherwise ready snapshot.
- [x] New-compound/substituent generation requires valid structure state; invalid provided structure always blocks.
- [x] Unsupported patent identifiers, performance facts, performed-work assertions and searched-prior-art assertions block with safe findings.
- [x] No actual invention data appears in fixtures; patent identifiers, performance values and experiment phrases are explicit synthetic sentinels only.
- [x] Core domain line and branch coverage are at least 80%; all applicable regression checks pass.
- [x] Final review has no unresolved Critical or High finding and one local commit is created without push.

## Stop conditions

- A policy beyond DEC-024 is required to determine claim scope, chemistry validity or export eligibility.
- A new production dependency or core architecture change is needed.
- A validator would need to assert patent validity, scientific truth or legal conclusions.
- Tests require an external service, real secret or non-synthetic invention information.

## Rollback

- Domain package, tests and orchestration updates are isolated in one task commit.
- No persistent database or generated document is created or deleted.
- Never reset, force-push or overwrite user changes.

## Verification log

- `python -m ruff format --check backend\patentpilot\domain backend\tests\domain` — pass.
- `python -m ruff check backend\patentpilot\domain backend\tests\domain` — pass.
- `python -m mypy backend\patentpilot\domain backend\tests\domain` — pass, strict mode.
- `python -m pytest backend\tests\domain -q` — 259 passed.
- `scripts/check.ps1` — pass; backend 282 tests, frontend 20 tests, production build and HTTP safety smoke.
- Backend branch-aware coverage 90.97%, exceeding the 80% gate; frontend statements/lines/functions 100%, branches 97.05%.
- `pip check` and `npm.cmd audit --omit=dev --audit-level=high` — pass; npm vulnerabilities 0.
- Production dependency manifests are unchanged; direct production dependency tree remains the approved set.
- Credential-shaped secret scan, tracked confidential-artifact scan and `git diff --check` — pass.
- No external AI, real secret, real invention data, remote push, PR, release or deployment was used.

## Review findings

- Resolved High: snapshot identity, canonical reference, digest, strict integer, duplicate-ID and aggregate text/node/reference limits could be bypassed or insufficiently exercised; validators and independent root-cause regressions now fail closed.
- Resolved High: provenance could mix input and purported verified references or pad a required section with the expected field while using another field's content; status-specific reference kinds are exclusive and required-section support is checked against an expected-key-only index.
- Resolved High: patent identifiers, legal conclusions, prior-art search claims, performed-work statements, ranges, CIE pairs, NMR/MS groups, unit case and chemistry case had lexical or relationship bypasses; conservative exact-source, occurrence, context and relationship checks plus adversarial regressions were added.
- Resolved High: global string-fragment coverage could mosaic supported tokens into new numbers or facts; coverage now uses normalized absolute parser spans and bounded Korean grammar allowlists.
- Resolved High: quantitative parsing crossed metrics, samples or conditions and rejected standard OLED Korean expressions; nearest-metric ownership, explicit role syntax, role-safe separators and bounded standard metric labels preserve both grounding and normal Korean drafting paths.
- Resolved High: bounded-schema inputs could still cause multi-second or timeout validation; semantic dedup, per-block and bundle budgets, clause/assertion indexing and repeated-clause caching make abusive cases fail closed or complete within the regression bounds.
- Independent final contract, security, logic, normal-path and regression reviews: Critical 0, High 0, task-scope violation 0.

## Completion report

- Phase and task: G6 COMMIT, TASK-002 domain-contracts.
- Requirements implemented: task-listed input, provenance, draft, finding, readiness and anti-fabrication contract subsets for DEC-024 and the KR/ko/mock MVP.
- Files changed: new `backend/patentpilot/domain/*` contracts, synthetic `backend/tests/domain/*` regressions, this task record and traceability/header corrections in ARCHITECTURE, SECURITY, TEST_PLAN, IMPLEMENTATION_PLAN and PROGRESS.
- Commands and outcomes: format, Ruff, strict mypy, domain/full pytest with branch coverage, frontend format/lint/type/test/build, pip/npm integrity, HTTP safety smoke, secret/diff/dependency audits all passed.
- Checks not run: browser visual, responsive and accessibility checks are not applicable to this persistence-independent non-UI task; external AI, RDKit, DB migration, claim graph and DOCX checks belong to later tasks.
- Review findings fixed: all reproducible Critical/High contract, grounding, anti-fabrication, Korean normal-path and validation-complexity findings listed above.
- Documentation updated: task ownership and DEC/ARCH/SEC ranges were corrected without creating a second PRD source of truth.
- Remaining risks/backlog: lexical safeguards are conservative and professional patent review remains mandatory; persistence, chemistry, provider, claim-support and export completeness remain TASK-003~TASK-010.
- Local commit: `feat: define PatentPilot domain contracts`; hash is reported after Git creates it.
- Next automatic action: create TASK-003 from this local checkpoint, with no remote operation.
