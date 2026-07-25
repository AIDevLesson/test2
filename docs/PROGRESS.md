# PatentPilot Project Progress

- Orchestration phase: G9 — COMPLETE
- Current milestone: M7 Post-MVP Quality Hardening — Complete
- Active task: 없음
- Task status: Done
- Current branch: `main` (TASK-013 checkpoint의 local `--ff-only` 통합 대상)
- Last local implementation commit: 이 문서를 포함하는 `feat: pin generation version manifests` task commit
- Post-MVP baseline commit: `ceaa949 docs: record local MVP completion`
- Goal baseline commit: `046c94c28824e8c8bc15dbdf16378664261eb8bc`
- Last updated: 2026-07-14

## TASK-014 OpenAI content assistance — 완료

- 사용자 승인 범위에 따라 서버 측 OpenAI Responses API 어댑터를 추가했다.
- 기본 mock은 유지하며 `[공개]`·`[합성]` 명시 입력만 외부 전송 가능하다.
- `api.openai.com` 외 outbound는 계속 차단하고, 출력은 기존 근거·anti-fabrication 검증을 통과해야 한다.
- 청구항은 보수적 로컬 claim service가 생성·검증하며 모델이 임의로 청구범위를 확장하지 않는다.
- 실제 OpenAI 호출, 실제 API 비용 사용, 미공개 발명정보 전송은 수행하지 않았다.

## Current post-MVP change cycle

- 사용자 요청: 초안 품질을 red-team 관점에서 개선하고 단계별 입력란을 명료하게 구성
- P0 현상 확인: 조건부 SMILES 필수 안내 불일치, 발명 특징 입력 중 공백 손실, 미저장 사건 전환·저장 응답 경합 데이터 유실, 불완전한 최종 검토, raw enum·성능 표시, 접근성 공백 확인
- P1 blocker: 없음. 실제 비밀정보·외부 provider·새 production dependency 없이 합성 데이터로 개선 가능
- P2 실행 기준: 사용자 2026-07-14 명시 요청을 bounded post-MVP 개선 승인으로 기록한 `DEC-025`
- 실행 순서: TASK-011 입력 UX → TASK-012 근거 기반 draft/claim → TASK-013 generation version pinning → 전체 red-team 재감사
- remote operation: 이번 change cycle에서 push, PR, tag, release, deploy를 승인받지 않았으며 수행하지 않음

## Completed requirements

- P0 DISCOVER, P1 CLARIFY, P2 APPROVE 완료
- 사용자 승인 결정과 MVP 범위를 `docs/DECISIONS.md`에 기록
- PRD stable ID 167개 분류 완료
  - Included: 87
  - Partial: 45
  - Deferred: 35
  - Missing/duplicate classification: 0
- G0 필수 문서 순서 1~8 완료
  1. `docs/DECISIONS.md`
  2. `docs/SECURITY.md`
  3. `docs/ARCHITECTURE.md`
  4. `docs/TEST_PLAN.md`
  5. `docs/IMPLEMENTATION_PLAN.md`
  6. `docs/PROGRESS.md`
  7. `README.md`
  8. `.env.example`
- 비차단 질문이 있어 `docs/OPEN_QUESTIONS.md` 생성

## Completed tasks

- TASK-001 scaffold — 완료, `d1e542e`
- TASK-002 domain-contracts — 완료, `535b66c`
- TASK-003 local-persistence-api — 완료, `3df66d7`
- TASK-004 structure-validation — 완료, `2c5926f`
- TASK-005 invention-wizard — 완료, `10477e9`
- TASK-006 grounded-mock-draft — 완료, `efa480e`
- TASK-007 claim-support — 완료, `c055b90`
- TASK-008 docx-export — 완료, `d439e40`
- TASK-009 security-hardening — 완료, `c2f551d`
- TASK-010 mvp-e2e-audit — 완료, `e94445b`
- TASK-011 input-clarity-red-team — 완료, `7eaeb24 fix: clarify invention input workflow`
- TASK-012 grounded-draft-quality — 완료, `4434ac3 feat: harden grounded patent draft quality`
- TASK-013 generation-version-pinning — 완료, 이 문서를 포함하는 `feat: pin generation version manifests` task commit

## Pending tasks

### G0 DOCUMENT

- [x] `README.md` MVP skeleton 갱신
- [x] `.env.example` skeleton 생성
- [x] 비차단 질문이 존재하므로 `docs/OPEN_QUESTIONS.md` 생성
- [x] G0 문서 내부 일관성·링크·secret·diff review
- [x] G0 local checkpoint commit — 이 파일을 포함하는 commit

### Planned implementation

- [x] TASK-001 scaffold — Done
- [x] TASK-002 domain-contracts — Done
- [x] TASK-003 local-persistence-api — Done
- [x] TASK-004 structure-validation — Done, `2c5926f`
- [x] TASK-005 invention-wizard — Done, `10477e9`
- [x] TASK-006 grounded-mock-draft — Done, `efa480e`
- [x] TASK-007 claim-support — Done, `c055b90`
- [x] TASK-008 docx-export — Done, `d439e40`
- [x] TASK-009 security-hardening — Done, `c2f551d`
- [x] TASK-010 mvp-e2e-audit — Done, `e94445b`
- [x] TASK-011 input-clarity-red-team — Done, `7eaeb24`
- [x] TASK-012 grounded-draft-quality — Done, `4434ac3`
- [x] TASK-013 generation-version-pinning — Done

## Approval gates

- Resolved 2026-07-12:
  - APG-001 → DEC-023: `ketcher-standalone` production dependency 승인
  - APG-002 → DEC-024: 최소 입력과 generation/claim/structure/export 차단 matrix 승인
- Resolved 2026-07-14:
  - APG-003 → DEC-027: 신규 화합물·치환기 범위만 독립항 구조 한정, 조성물·성능 개선의 선택 구조는 명세서·DOCX 전용
- 계속 적용:
  - 승인되지 않은 production dependency 또는 major upgrade
  - 핵심 아키텍처 변경과 대규모 refactor
  - destructive migration, DB reset 또는 data deletion
  - 실제 발명정보 외부 전송
  - 실제 secret 또는 paid API
  - 인증·권한, 파일 업로드 또는 LAN/cloud 배포
  - remote push, PR, tag, release 또는 deploy

## Blockers

- 없음. TASK-012와 TASK-013의 전체 gate·독립 재감사가 모두 통과했다.

## Last verification

- 2026-07-14 — TASK-013 final gate and independent re-audit
  - exact manifest: 기존 row v1 backfill, 신규 DB·repository v2-only, provider와 네 version field 불변, unknown·mixed·component cross-wire 차단
  - safety: v1 historical format을 소급 변경하지 않고 current specification support·anti-fabrication·DEC-027을 적용. unsafe v1과 unknown manifest의 GET·export·download를 artifact·상태 변경 없이 409 차단
  - migration: case·snapshot·run·finding·artifact의 모든 기존 열·PK/FK·timestamp·payload/hash 보존, raw v1·mixed·version 생략 insert 거부, 실제 Alembic 0001→0002→SQLAlchemy→FastAPI v1 경로 검증
  - final `scripts/check.ps1`: backend 832 passed, 1 directory-symlink 권한 skip, 2 timing deselected; branch-aware coverage 88.88%; 별도 timing 2 passed
  - frontend 50 passed; statements 86.11%, branches 88.25%, functions 86.54%, lines 87.25%; format·lint·typecheck·production build·production audit 통과
  - 문서 변경 후 repository contract 6 passed와 `git diff --check` 통과
  - 독립 persistence·pipeline·문서/scope 최종 재감사: Critical 0, High 0, Medium 0
  - production dependency·공개 API schema·외부 전송·실제 secret/기밀 fixture·remote operation 변경: 0

- 2026-07-14 — TASK-012 final gate and independent re-audit
  - final `scripts/check.ps1`: backend 810 passed, 1 directory-symlink 권한 skip, 2 timing deselected; branch-aware coverage 88.78%
  - 별도 timing tests: 2 passed; frontend 50 passed, statements 86.11%, branches 88.25%, functions 86.54%, lines 87.25%
  - Python format·Ruff·strict mypy·`pip check`, frontend Prettier·ESLint·typecheck·production build, production dependency audit, HTTP smoke: pass
  - 선택 구조 명세서 누락 위조를 terminal validator에서 차단하고, 필수 구조 2유형 × 제거·이동·중복 3조작, API·SQLite E2E source-path와 동일 문자열 `/solution` 예외 회귀 통과
  - 최신 문서 수정 후 `git diff --check`와 repository contract 6 tests: pass
  - 독립 코드·문서·scope/security 최종 재감사: Critical 0, High 0, Medium 0
  - 신규 production dependency·API schema·DB/migration·외부 egress·비밀/기밀 fixture·remote operation: 0

- 2026-07-14 — APG-003 option 1 focused verification
  - `new_compound`·`substituent_scope`: 검증된 대표 SMILES가 독립항에 정확히 1회 포함
  - `composition`·`performance_improvement`: 선택 SMILES가 명세서·embedded DOCX media에 포함되고 claim limitation·provenance·assertion에서는 제외
  - generator 우회 조작 bundle의 독립항 삽입·종속항 이동·누락·중복을 terminal claim validator가 `CLAIM_STRUCTURE_PLACEMENT_INVALID`로 차단
  - 선택 구조의 trusted validation 전·invalid·ambiguous 차단과 source-path 동일 문자열 구분 회귀 추가
  - backend focused API·domain·claim·DOCX·SQLite E2E: 101 passed; claim 재실행: 36 passed
  - changed backend strict mypy·Ruff: pass; frontend targeted: 20 passed
- APG-003 반영 후 첫 전체 `scripts/check.ps1` 통과 뒤 terminal invariant와 문서 계약을 보완했고, 위 final gate·독립 재감사로 TASK-012를 완료했다.

- 2026-07-14 — TASK-012 non-policy implementation verification and approval-gate audit
  - versioned neutral section/claim label과 exact Unicode user clause, 해결수단·특징·대표 구조 source 분리, 예상 효과·실측값·실제 수행 절차 분리
  - 명시적 수행·관찰 표지가 없는 합성 경로와 계획·보류·미완료 혼합문, 확정적 법률 결론, 예상 효과 필드의 완료·비교 결과, 입력 밖 수치·특허·실험사실과 unsupported claim scope 차단
  - assertion 예산 사전 차단, 49개 scalar·49쌍 CIE 허용과 50번째 논리 assertion field-level 차단, 예상 밖 provider 예외의 `VALIDATION_FAILED` 종결, performance 행별 exact provenance와 claim/block/specification support 일치
  - APG-003 승인 전 `composition`·`performance_improvement`의 유효 선택 SMILES는 visible High finding, HTTP 409, run 0건으로 통합 generation·DOCX export 차단
  - full `scripts/check.ps1`: backend 789 passed/1 Windows 권한 skip/2 timing deselected at 88.80%; timing 2 passed separately
  - frontend 50 passed; statements 86.11%, branches 88.25%, functions 86.54%, lines 87.25%; format·lint·typecheck·production build·production audit·production smoke 통과
  - production dependency 변경, 실제 비밀·사건 fixture·외부 전송·remote operation: 0
  - 독립 고정 corpus 재감사: 미래·계획 합성 43/43, 완료 결과 32/32, 법률 결론 32/32 차단; 정상 완료 합성 8/8, 안전 합성 11/11, 안전 기대·검토 10/10 허용; Critical 0, High 0, Medium 0
  - 문서 계약 재감사: 즉시 사용자 결정은 APG-003 하나. TASK-013은 추가 결정이 아니라 local main 통합 전 필수 기술 게이트

- 2026-07-14 — TASK-011 final verification and independent re-review
  - 모든 입력란의 영구 label, 생성 필수성, 목적·작성법·예시·주의와 screen-reader 연결을 중앙 metadata로 일치시킴
  - 조건부 SMILES, frontend/backend 입력 한도, 숫자 정밀도, 전체 입력 검토와 field별 blocker/품질 위험을 명료화
  - Ketcher dirty/pending/inert·revision, stale·동기 예외 해제, 미추가 성능값, dirty 사건 전환, 저장 잠금과 API case/version/snapshot/run 상관관계로 조용한 데이터 유실 차단
  - 실제 브라우저 desktop 1280×720과 mobile 320×568에서 긴 SMILES·성능·한국어 조건의 문서 수평 overflow 0, focus-visible·대비·전환 확인 focus 검증
  - full `scripts/check.ps1`: backend 499 passed/1 Windows 권한 skip/2 timing deselected at 88.07%; timing 2 passed separately
  - frontend 50 passed; statements 86.11%, branches 87.90%, functions 86.54%, lines 87.25%; production build pass
  - Ruff, strict mypy, pip check, Prettier, ESLint, TypeScript, npm production audit와 actual HTTP smoke: pass
  - production dependency 변경, 실제 비밀·사건 fixture·generated artifact, remote operation: 0
  - latest full gate 이후 두 독립 감사자의 final review: Critical 0, High 0

- 2026-07-13 — TASK-010 and G8 final audit
  - saved immutable snapshot now drives local RDKit readiness, grounded mock draft, conservative claims, validated DOCX metadata and UUID-only download
  - synthetic SQLite E2E covers valid CCO structure embedding, no-number first draft, exact 12.3 % user update, resume and invalid-structure/no-artifact blocker
  - unsaved UI changes invalidate prior generation/download until the current form is saved
  - production FastAPI serves the built SPA and API from one loopback origin with traversal rejection and security headers
  - final `scripts/check.ps1`: backend 499 passed/1 Windows privilege skip/2 timing deselected at 88.07%; timing tests 2 passed separately
  - frontend 31 passed; statements 85.28%, branches 83.27%, functions 88.88%, lines 87.60%; production build pass
  - Ruff, strict mypy, pip check, Prettier, ESLint, TypeScript, npm production audit and actual HTTP smoke: pass
  - PRD classification 167/167 and active requirement matrix 132/132; missing/extra 0
  - required docs, Markdown links, forbidden docs, tracked sensitive artifacts, credential patterns and remote baseline audits: pass
  - in-app browser visual automation not executed because the local URL was blocked by browser policy; DOM/unit, CSS responsive and production HTTP evidence passed
  - Python vulnerability scanner unavailable; no package was added solely for this audit
  - final review: Critical 0, High 0

- 2026-07-13 — TASK-009 final verification and review
  - loopback-only guard now covers getaddrinfo, forward/reverse DNS, getnameinfo, TCP connect/connect_ex and UDP sendto
  - production dependency allowlists, external runtime imports, frontend storage/console/external destinations, environment and Git ignore rules have durable repository tests
  - security/config/runtime/API suite: 53 passed at 85.45% focused coverage
  - full backend: 498 passed/1 Windows privilege skip; coverage run 496 passed/1 skip/2 deselected at 88.53%, with both timing assertions passing separately
  - frontend lint/typecheck/29 tests/production build and npm production vulnerability audit pass; High/Critical 0
  - actual loopback health/runtime smoke, `pip check`, freeze/lock parity, tracked artifact and credential scans: pass
  - Python vulnerability scanner unavailable and not installed solely for this audit
  - resolved High: UDP egress, alternate DNS lookups and missing durable repository security contracts
  - final review: Critical 0, High 0

- 2026-07-13 — TASK-008 final verification and review
  - validated Korean DOCX with legal warning, immediate prior-art-not-searched notice, seven sections, formal claims and same-snapshot structure embedding
  - bounded ZIP/XML/image verification rejects macros, embedded/external relationships, DTD/entities and plain or encoded package traversal
  - UUID-only local artifact uses root/reparse guards and atomic no-overwrite hard-link publication; raced foreign target remains intact
  - injection-safe UUID download headers fixed for later API wiring
  - focused document suite: 16 passed at 85.91% coverage; full backend 489 passed/1 Windows privilege skip without instrumentation
  - full backend coverage excluding two separately-run 2-second timing assertions: 487 passed/1 skip/2 deselected at 88.60%; both timing assertions passed separately
  - frontend unchanged: lint/typecheck/29 tests/production build pass; Prettier reports pre-existing CRLF materialization only
  - Microsoft Word open/repaginate and two-page print-layout render pass; Korean, warnings, structure, claims and footer visually verified
  - dependency lock parity, `pip check`, loopback mock/no-egress HTTP smoke: pass
  - resolved High: raced overwrite, misplaced prior-art notice, OPC traversal and missing safe download-header contract
  - final review: Critical 0, High 0

- 2026-07-13 — TASK-007 final verification and review
  - conservative exact-input independent/dependent claims, canonical parent metadata and mandatory needs-review confirmation
  - terminal same-snapshot support validator blocks stale, dangling, wrong-scope, model-only and unresolved verified-source leaves
  - trusted current RDKit reassessment required before representative SMILES becomes an independent-claim limitation
  - 30 claims retained exactly; 31-claim input rejected without truncation; semicolon mosaic fragments remain fail-closed
  - focused claim suite: 15 passed at 94% coverage; related generation/draft/anti-fabrication suite: 228 passed
  - full backend: 472 passed/1 Windows symlink-privilege skip before the pre-existing 2-second assertion reached 2.110 seconds; 89.03% coverage
  - identical performance assertion passed in the related suite; threshold and validator unchanged
  - Ruff, strict mypy and `pip check`: pass; dependency/API/persistence/migration/frontend/network changes: 0
  - final review: Critical 0, High 0

- 2026-07-13 — TASK-006 final verification and review
  - deterministic UUIDv5 local mock provider, exact seven specification sections and one missing claims block
  - optional missing markers, required-input rejection, exact synthesis/performance provenance and anti-fabrication fail-closed
  - supported performance metrics and paired CIE coordinates pass; standalone coordinate and unclassified numeric values remain blocked
  - user-provided KR/WO/Korean-labeled identifiers remain `user_confirmed`; no external search or source-grounded promotion
  - provider suite: 23 passed at 98% focused coverage; Ruff and strict mypy pass for 66 files
  - full backend: 457 passed/1 Windows symlink-privilege skip before one pre-existing 2-second performance assertion reached 2.168 seconds; 88.73% coverage
  - identical performance test passed immediately alone; validator and threshold unchanged; `pip check` pass
  - dependency/API/persistence/migration/frontend/network/random/clock/logging scope changes: 0
  - final review: Critical 0, High 0

- 2026-07-13 — TASK-005 final verification and review
  - Korean five-step partial-save/resume form, optional user-entered performance rows and exact same-schema Ketcher/SMILES path
  - strict nested case-response validation, static conflict/failure messages and no browser persistence/URL body/console path
  - frontend: 29 passed; statements 85.44%, branches 80.42%, functions 86.31%, lines 87.95%; lint/typecheck/build pass
  - full backend regression: 435 passed/1 Windows symlink-privilege skip at 88.27% coverage
  - local desktop/mobile browser smoke: save success, URL unchanged, no horizontal overflow; runtime mock-only/no-egress state visible
  - `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities
  - resolved High: typing-time trim removed Korean spaces; normalization now occurs only at save boundary
  - resolved High: Ketcher declaration/default export differed from actual named ESM export; adapter uses actual named export with regression
  - resolved High: nested API inputs/findings accepted unknown response fields; exact boundary validation added
  - final review: Critical 0, High 0

- 2026-07-12 — TASK-004 final verification and independent re-review
  - exact approved locks: RDKit 2026.3.3, Pillow 12.3.0, transitive numpy 2.5.1; `pip check` and freeze parity pass
  - strict local chemistry: bounded parser, numeric overflow and stereo-loss guards, canonical roundtrip, exact source reassessment and no raw diagnostic leakage
  - fixed 600×400 RGB depiction: canonical-only coordinates, metadata disabled, PNG CRC/chunk/zlib/Pillow decode/no-trailing/nonblank checks and deterministic alias rendering
  - readiness and duplicate gates require a trusted full reassessment resolver; forged canonical, stale source, locator/hash and source-to-identity conflicts fail closed
  - focused chemistry/readiness: 116 passed
  - full backend branch coverage: 435 passed/1 Windows symlink-privilege skip at 88.27%; adapter 86%, structure domain 88%
  - frontend: format/lint/typecheck pass, 20 passed at 97.05% branch coverage, production build pass
  - localhost health/runtime smoke, `npm audit --omit=dev`, secret/artifact/import/scope/diff audits: pass
  - independent final reviews: Critical 0, High 0, Medium 0, task-scope violation 0
  - full wrapper note: one run reached frontend after backend passed but stopped on CRLF materialization; after line-ending normalization another run hit the pre-existing 2-second performance assertion at 2.002268 seconds. The identical backend coverage gate and every remaining component passed separately; no threshold or existing validator was weakened.

- 2026-07-12 — TASK-003 final verification and review
  - SQLAlchemy 2.0.51 and Alembic 1.18.5 exact locks; `pip freeze` parity and `pip check`: pass
  - create-only/repeat migration, disabled destructive downgrade and ORM metadata drift: pass
  - real SQLite CAS/API: one concurrent winner, stale 409, immutable snapshots, pending run 202/retrieval 200
  - related API/persistence/runtime/config: 78 passed, 1 OS-privilege skip with junction/dangling simulations passing
  - full `scripts/check.ps1`: backend 337 passed/1 skipped at 88.49% branch-aware coverage; frontend 20 passed at 97.05% branch coverage; production build and HTTP smoke pass
  - origin/Host, JSON/body/query boundary, sanitized errors, disabled access/error leakage and exact route allowlist: pass
  - `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities
  - secret, tracked artifact, SQLite auxiliary ignore, external-client absence and `git diff --check` audits: pass
  - independent final reviews: Critical 0, High 0, task-scope violation 0

- 2026-07-12 — TASK-002 final verification and review
  - persistence-independent domain models: immutable, strict, extra-forbid, bounded
  - domain tests: 259 passed
  - full `scripts/check.ps1`: backend 282 passed; frontend 20 passed; production build and HTTP safety smoke pass
  - backend branch-aware coverage: 90.97%; frontend branches 97.05%
  - `pip check`: pass; `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities
  - production dependency manifests changed: 0
  - credential-shaped secret, confidential-artifact and `git diff --check` audits: pass
  - 8-block quantitative DoS reproduction: 23.638 seconds to fail-closed `VAL-AF-001` in 0.1496 seconds
  - repeated 4,980-clause / 50-assertion reproduction: 0.782 seconds, valid result preserved
  - independent final reviews: Critical 0, High 0, task-scope violation 0

- 2026-07-12 — TASK-001 final verification and review
  - lock-based `scripts/setup.ps1`: pass
  - full `scripts/check.ps1` including actual HTTP smoke: pass
  - backend: 23 passed, branch-aware coverage 89.86%
  - frontend: 20 passed, branch coverage 97.05%, production build pass
  - dependency tree and direct production allowlists: pass
  - `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities
  - PowerShell AST, Markdown links, secret and confidential-artifact audits: pass
  - residual spawned Python/Node process: 0
  - independent re-review: Critical 0, High 0

- 2026-07-12 — G1 PLAN exit
  - PRD classification: 167 / missing 0
  - active requirement-to-test matrix: 132 / missing 0 / extra 0
  - APG-001, APG-002 accepted as DEC-023, DEC-024
  - pending approval gate: 0
  - blocker: 0
- 2026-07-12 — G1 environment preflight
  - bundled Python: 3.12.13, 64-bit
  - system Node.js: 24.17.0
  - `npm.cmd`: 11.13.0 (`npm.ps1`은 local execution policy로 사용 불가)
  - bundled pnpm: 11.7.0
  - Microsoft Word: 16.0.20131.20112 executable 확인
  - worktree before approval update: clean
- 2026-07-12 — G0 final audit
  - required files: all present
  - forbidden docs: absent
  - local Markdown links: all exist
  - decision references: 22 defined / 22 referenced / missing 0
  - PRD classification: 167 union / missing 0 / overlap 0
  - active test matrix: 132 union / missing 0 / extra 0
  - credential-shaped secret: 0
  - `git diff --check`: pass
  - independent re-review: new Critical 0, new High 0
- 2026-07-12 — SQLite artifact ignore hardening
  - `.db`, `.sqlite`, `.sqlite3`의 `-wal`, `-shm` 보조 파일 제외 확인
- 2026-07-12 — active requirement-to-test traceability
  - Included: 87
  - Partial: 45
  - active union: 132
  - test matrix: 132
  - missing: 0
  - extra: 0
- 2026-07-12 — G0 open questions checkpoint
  - unresolved 항목 9개를 모두 non-blocking으로 확인
  - Blocker 승격 조건과 후속 재검토 시점 기록
- 2026-07-12 — G0 environment checkpoint
  - `.env.example`에 mock provider, loopback, local SQLite·artifact 경로만 기록
  - secret placeholder, 외부 provider URL과 실제 key 없음
- 2026-07-12 — G0 README checkpoint
  - 제품 목적, MVP 포함·제외, 법률 경고, 보안 한계와 문서 링크 기록
  - 검증되지 않은 설치·실행 명령은 아직 기록하지 않음
- 2026-07-12 — repository startup audit
  - branch: `main`
  - worktree at goal start: clean
  - baseline HEAD: `046c94c28824e8c8bc15dbdf16378664261eb8bc`
  - mandatory G0 docs before work: absent except `docs/ORCHESTRATOR.md`
- 2026-07-12 — requirement classification audit
  - PRD unique IDs: 167
  - classified union: 167
  - missing: 0
  - extra: 0
  - overlap: 0

## Review findings

- Resolved: `FR-702`가 Included와 Partial에 중복된 초기 분류를 발견했다.
  - Resolution: 비교예·자동 구조 범위가 연기되므로 Partial로 분류했다.
  - Resolution was later refined with FR-507/AC-013 partial scope.
- Resolved: `FR-507`, `AC-013`이 비교예 전체 반영까지 포함하는 것으로 과대 분류됐다.
  - Resolution: 효과·실시예 초안 반영만 Partial로 분류했다.
  - Final counts: Included 87, Partial 45, Deferred 35.
- Resolved: active 132개 중 58개 요구사항의 직접 test mapping 누락.
  - Resolution: `docs/TEST_PLAN.md` §7.1 matrix와 자동 set audit 추가.
- Resolved: claim support가 model-suggested block에서 끝날 수 있는 공백.
  - Resolution: immutable input/source까지 도달하는 support graph와 cycle·dangling·wrong-case 차단 계약 추가.
- Resolved: 비수치 기술 주장, 선행기술 미실행 고지, 구조-to-claim link, no-egress, DOCX path 계약 공백.
  - Resolution: SECURITY, ARCHITECTURE, TEST_PLAN에 assertion provenance, positive notice, network guard와 artifact path tests 추가.
- Resolved: APG-001과 APG-002 사용자 승인.
  - Resolution: DEC-023, DEC-024로 Accepted history 추가.
- Resolved: TASK-001 React 19와 Ketcher transitive peer 불일치.
  - Resolution: 공통 지원 범위인 React/DOM 18.3.1과 일치하는 type package로 고정했다.
- Resolved: TASK-001 재현성·smoke false-positive·guard state drift 위험.
  - Resolution: exact locks, ephemeral port와 spawned PID 확인, 실제 monkeypatch identity 및 IPv4/IPv6 tests를 적용했다.
- Resolved High: provenance kind mixing, required-field padding, stale/canonical reference and aggregate-budget gaps in the domain contract.
- Resolved High: anti-fabrication bypasses involving patent/legal/prior-art text, metric/value/unit relationships, CIE and NMR/MS grouping, chemical case, token mosaics and role context.
- Resolved High: Korean OLED normal phrases were overblocked; bounded standard metric labels, particles, copulas, connectors and CIE notation now pass without opening the tested contamination paths.
- Resolved High: candidate/reference and clause/assertion validation complexity remained exploitable within schema caps; semantic indexes, explicit budgets and block-local caches bound the work.
- Resolved High: TASK-003 production same-origin, unbounded body, query/access/error logging and dangling reparse gaps were reproduced and closed with regression tests.
- Resolved High: TASK-003 concurrent CAS and real SQLite PATCH/stale behavior now have permanent thread and API integration evidence.
- Resolved High: TASK-004 RDKit numeric overflow and stereo cleanup could silently change a user structure.
  - Resolution: pre-parser isotope/H/charge/map guards plus raw-to-specified stereo reconciliation and exact adversarial regressions.
- Resolved High: a current source reference did not prove that a supplied canonical structure came from that raw SMILES.
  - Resolution: depiction re-assesses raw input; readiness and duplicate detection require equal trusted reassessment results.
- Resolved High: constructed source/case/hash values and conflicting duplicate locators could bypass domain intent.
  - Resolution: full revalidation, safe failure construction, current-source checks and locator/source identity invariants.
- Resolved Medium: domain PNG and unexpected RDKit exception contracts were incomplete.
  - Resolution: CRC/chunk/zlib/scanline validation and internal-failure classification without raw exception leakage.
- Resolved High: legacy defaults와 v1 허용 INSERT trigger 조합이 신규 raw row를 v1으로 오분류할 수 있었다.
  - Resolution: 기존 row backfill 뒤 모든 신규 INSERT를 canonical v2로만 허용하고 explicit v1·mixed·version 생략 회귀를 추가했다.
- Resolved High: persisted manifest와 실제 provider·claim·exporter implementation profile이 cross-wire될 수 있었다.
  - Resolution: 각 component의 exact manifest 결속과 v1/v2 cross-wire 거부를 registry 경계에서 강제했다.
- Resolved High: v1 validator가 명세서 support 누락을 면제하고 기존 artifact가 profile·safety 확인 전에 반환될 수 있었다.
  - Resolution: current specification support를 v1에도 적용하고 GET·export·download가 기존 artifact 반환 전에 pinned profile과 safety를 재검증한다.
- Resolved Medium: `Next automatic action`과 backlog가 완료된 TASK-012·TASK-013 이전 상태를 가리켰다.
  - Resolution: 최종 checkpoint·local main 통합·audit 순서로 갱신하고 완료 항목을 backlog에서 제거했다.
- Open implementation findings: Critical 0, High 0
- Open contract gates: 0

## Backlog

- 정식 제품명 승인
- 로컬 사건 보존기간·삭제·백업 정책
- 지원 Microsoft Word·브라우저 matrix
- 미국 관할·영문 명세서
- 승인된 외부 AI·선행기술 provider와 전송 정책
- 파일 업로드와 사내자료 색인
- 신규 구조 자동 생성·Markush 검증
- ChemDraw round-trip
- 로그인, 권한, 다중 사용자, LAN/cloud 배포
- Optional subprocess isolation if a future policy requires a hard-preemptive RDKit timeout
- TASK-005/TASK-006 application wiring must use `RdkitChemistryService.assess` for readiness and duplicate reassessment resolvers
- Stabilize the pre-existing TASK-002 2-second performance assertion against host load without weakening its complexity guarantee
- Recover or expire a stale pending run after a process crash without deleting user data
- Reduce the Ketcher production bundle through approved code splitting

## Remote operation baseline

- M7 시작 시 local `main`과 `origin/main`은 모두 `ceaa949`였다.
- TASK-011~TASK-013 결과는 local commit과 local `main` fast-forward까지만 수행하며 `origin/main`은 `ceaa949`에 유지한다.
- 이 M7 cycle에서 remote push, PR, tag, release 또는 deploy를 수행하지 않았다.
- 이후에도 별도 승인 없이 remote operation을 수행하지 않는다.

## Next automatic action

자동 진행할 다음 task는 없다. 원격 push, PR, release, deployment 또는 새 제품 범위는 사용자 별도 승인 후 시작한다.

## Historical G9 MVP completion — 2026-07-13

- MVP requirements: Included 87개와 Partial 45개의 승인된 적용 범위 구현·검증 완료
- Final quality command: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1`
- Local development: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1`
- Local production: README의 `PATENTPILOT_ENV=production` PowerShell 절차 사용
- 당시 checks not executed: browser control policy가 localhost URL을 차단하여 live in-app desktop/mobile visual automation 미실행; Python vulnerability scanner 미설치. Live browser QA는 이후 TASK-011에서 수행했다.
- Remaining risks: 로컬 평문 SQLite/DOCX, 동일 Windows 계정·동기화 도구, crash 후 stale pending, future template-version history, Ketcher bundle size
- Remote state note: 이 과거 완료 기록 이후 M7 시작 시 live 확인한 `origin/main`은 `ceaa949`였으며, 현재 기준은 위 `Remote operation baseline` 절을 따른다.
