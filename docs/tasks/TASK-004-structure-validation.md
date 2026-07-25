# TASK-004 — Structure Validation

- Status: Done
- Milestone: M1 Chemistry
- Created: 2026-07-12
- Updated: 2026-07-12
- Branch: `codex/task-004-structure-validation`
- Commit: Pending local checkpoint

## Related requirements and decisions

- Requirements: FR-402~FR-408 applicable user-provided-structure subset, EX-001~EX-003, SC-001, SC-002, AC-009, AC-010
- Decisions: DEC-003, DEC-015, DEC-017, DEC-020, DEC-024, PDEC-005
- Architecture: ARCH-004, ARCH-006~ARCH-010
- Security: SEC-008, SEC-013, SEC-019, SEC-021, SEC-022, SEC-027, SEC-032
- Tests: UT-STRUCT-001~005, ST-STRUCT-001; UT-STRUCT-006 claim/support completion remains TASK-007/TASK-008 ownership

## Goal

사용자가 직접 제공한 SMILES만 로컬 RDKit으로 파싱·sanitization·canonicalization·2D PNG rendering한다. 결과를 immutable input source와 hash로 연결하고 canonical duplicate를 결정론적으로 검출하되, 실패한 구조를 수정·추정하거나 합성 가능성·성능·특허 지원을 주장하지 않는다.

## In scope

- persistence-independent `ChemistryService` port and bounded result contracts
- local RDKit adapter for parsing, sanitization and canonical isomeric SMILES
- explicit invalid/ambiguous/unsupported/budget failure states with static safe codes
- deterministic canonical duplicate detection and structure identity consistency
- bounded 2D depiction to decodable in-memory PNG with source/hash metadata
- server-side assessment derived only from the current immutable snapshot field reference
- synthetic chemistry fixtures and local-only unit/security regressions

## Out of scope

- 신규 화합물 생성, 치환기 조합 열거, Markush 또는 청구항 포함 법률 판단
- 합성 가능성, 안정성, OLED 성능, 특허성 또는 등록 가능성 판단
- Ketcher UI, structure-validation HTTP endpoint or new database migration
- claim linkage completion, DOCX embedding or persistent image artifact
- real invention structures, external chemistry service, network call or telemetry

## Preconditions

- TASK-003 local commit `3df66d7` complete and fast-forwarded to local `main`
- DEC-013 and DEC-020 approve RDKit and Pillow for local parsing/rendering
- current stable compatible exact versions verified from official sources before locking
- clean worktree on `codex/task-004-structure-validation`

## Expected files

- `pyproject.toml`, `requirements.lock`
- `backend/patentpilot/ports/chemistry.py` and port exports
- `backend/patentpilot/adapters/chemistry/*`
- bounded domain structure-assessment additions only if required by the port contract
- `backend/tests/chemistry/*`
- `docs/PROGRESS.md`, this task file

## Detailed implementation steps

1. Record this single active task and lock only approved RDKit/Pillow versions.
2. Define immutable chemistry result, source binding, safe failure and duplicate contracts without RDKit types crossing the port.
3. Implement local parsing/sanitization with explicit atom/bond/component and input-size budgets.
4. Generate canonical isomeric SMILES and deterministic structure identifiers without changing user input.
5. Render a bounded 2D PNG in memory and verify PNG signature, dimensions, decodeability and digest.
6. Detect canonical duplicates and reject inconsistent structure ID/canonical pairs.
7. Add adversarial invalid, ambiguous, isotope/stereo, salt/component, oversize, pre-operation static-budget and no-generation tests; do not claim an in-process hard timeout.
8. Run full regression, independent review, fix Critical/High findings and create one local commit.

## Acceptance criteria

- [x] Valid bounded user SMILES yields a sanitized molecule and deterministic canonical isomeric SMILES.
- [x] Invalid, ambiguous, unsupported or over-budget input returns a safe non-valid result without guessed repairs.
- [x] The result is bound to the exact current snapshot/user field reference and stale/mismatched input is rejected.
- [x] Equivalent canonical structures are detected as duplicates and one canonical structure cannot acquire inconsistent IDs.
- [x] Valid structures render to a bounded, decodable, local in-memory PNG with a verified SHA-256 digest.
- [x] Output and public wording do not claim synthesis feasibility, stability, OLED performance, claim coverage or patentability.
- [x] No automatic structure generation/enumeration or external chemistry/network path exists.
- [x] Applicable component quality gates pass with Critical 0 and High 0; the local checkpoint is the next action and no push occurred.

## Stop conditions

- A production dependency outside DEC-013 or a major upgrade is required.
- Required behavior needs Markush interpretation, claim scope policy, synthesis prediction or structure generation.
- RDKit/Pillow cannot be installed reproducibly for the approved Windows Python 3.12 stack.
- A real structure, external service, secret, destructive action or architecture change is required.

## Rollback

- Revert only this task's chemistry adapter/contract/test commit if explicitly requested.
- No persistent chemistry data or generated document is created or deleted.
- Temporary synthetic PNGs, if any, remain isolated in the test harness and outside Git.
- Never reset, force-push or overwrite user changes.

## Verification log

- Approved production locks: `rdkit==2026.3.3`, `Pillow==12.3.0`; transitive `numpy==2.5.1`.
- Official compatibility evidence: [RDKit PyPI](https://pypi.org/project/rdkit/), [Pillow PyPI](https://pypi.org/project/pillow/), [Pillow 12.3.0 release notes](https://pillow.readthedocs.io/en/stable/releasenotes/12.3.0.html).
- Chemistry and generation-readiness focused suite: 116 passed.
- Full backend with branch coverage: 435 passed, 1 Windows symlink-privilege skip; 88.27% total coverage, chemistry adapter 86%, structure domain 88%.
- Python format, Ruff and strict mypy: pass for 61 files.
- `pip check` and exact `requirements.lock`/freeze parity: pass.
- Frontend format, lint, typecheck, 20 tests at 97.05% branch coverage and production build: pass; no tracked frontend content diff.
- Localhost health/runtime HTTP smoke: pass with mock AI, outbound disabled, application outbound guard enabled and prior-art status `not_searched`.
- `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities.
- Secret, confidential-artifact extension, external/generation import, API/migration/persistence scope and `git diff --check` audits: pass.
- `scripts/check.ps1` wrapper attempt 1 passed backend and `pip check`, then stopped because Windows `autocrlf` had materialized frontend CRLF files; Prettier normalized only working-tree line endings and all frontend component gates passed.
- Wrapper attempt 2 stopped on the pre-existing TASK-002 performance assertion at 2.002268 seconds versus 2.0 seconds. The identical full backend coverage command passed separately with 435 passed/1 skipped. The threshold and validator were not changed; this load-dependent flake remains transparently recorded.

## Review findings

- Resolved Critical: 0.
- Resolved High: RDKit bracket-number overflow could silently change charge, isotope or explicit-H values. Added pre-parser numeric guards and the six reproduced overflow fixtures.
- Resolved High: invalid atom/bond stereo markers could disappear during cleanup. Raw markers are reconciled with supported specified tetrahedral/E/Z stereo; silent loss and unsupported stereo fail closed.
- Resolved High: current source hashes alone did not prove that canonical output came from that raw SMILES. Depiction re-assesses the snapshot raw value, readiness requires an equal trusted reassessment result, and duplicate detection requires a full-assessment resolver.
- Resolved High: malformed or constructed source/case/hash values could escape depiction/readiness or create inconsistent duplicate groups. Added full model revalidation, safe static failures, current-source checks and locator/source-to-identity one-to-one invariants.
- Resolved Medium: `RenderedPng` initially trusted only signature/header/hash. The domain contract now verifies chunk allowlist, CRC, no trailing bytes, bounded zlib decoding, exact scanline length and PNG filter bytes; the adapter also verifies Pillow decode, frame, mode and nonblank output.
- Resolved Medium: unexpected RDKit exceptions were classified as user parse errors. Only RDKit sanitization exceptions map to invalid input; unexpected failures map to `CHEMISTRY_INTERNAL_FAILURE` without exposing raw data.
- Independent final reviews: Critical 0, High 0, Medium 0, scope violation 0.

## Completion report

- Phase/task: G2 TASK, M1 Chemistry, TASK-004 structure-validation.
- Requirements: user-provided subset of FR-402~FR-408, EX-001~EX-003, SC-001/SC-002 and AC-009/AC-010. Claim support and DOCX completion remain TASK-007/TASK-008.
- Implementation: persistence-independent chemistry port/contracts, exact source/result integrity, RDKit strict parsing/canonicalization, exact-canonical duplicate detection, fixed in-memory PNG depiction and adversarial synthetic tests.
- Scope exclusions preserved: no generation/enumeration, Markush, synthesis/performance/patent conclusion, route, migration, file output or external call.
- Checks not completed as one wrapper exit: `scripts/check.ps1` for the documented pre-existing 2-second load-dependent performance flake; every component gate passed separately and the test was not weakened.
- Remaining risk: in-process RDKit has no hard preemptive timeout; static 2,048-character/256-atom/384-bond/8-component budgets and serialized calls are the MVP boundary. Future application wiring must use actual `RdkitChemistryService.assess` reassessment resolvers.
- Local checkpoint: pending `feat: add bounded structure validation` without remote push.
- Next automatic action: create the local checkpoint, fast-forward local `main`, then start TASK-005 invention-wizard if no gate is triggered.
