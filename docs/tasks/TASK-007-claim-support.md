# TASK-007 — Claim Support

- Status: Done
- Milestone: M3 Claims
- Created: 2026-07-13
- Updated: 2026-07-13
- Branch: `codex/task-007-claim-support`
- Commit: Pending

## Scope

- conservative Korean independent/dependent claim drafts from exact user solution and inventive-feature sources
- canonical claim numbering and earlier-parent dependency validation
- every substantive limitation linked to a current immutable input reference
- support-graph validation for dangling, stale, wrong-case, cycle and model-suggested-only leaves
- registration-first metadata and mandatory professional-review disposition
- claim block integration with the grounded mock bundle and anti-fabrication validation

## Out of scope

- patentability, infringement, FTO or registration conclusion
- Markush interpretation, automatic structure scope, new substituent or compound generation
- unsupported claim expansion, external search/AI, HTTP/persistence migration or DOCX

## Acceptance criteria

- [x] One conservative independent claim uses the exact user solution as its core limitation.
- [x] Each dependent claim has an earlier valid parent and one exact inventive-feature limitation.
- [x] Every limitation reaches a current same-case immutable input source; dangling/stale/cyclic support fails closed.
- [x] Claim count and aggregate budgets fail closed without truncating user features.
- [x] Claims remain `needs_review` and make no patentability or registration assertion.
- [x] Populated claims block and whole bundle pass schema and anti-fabrication validation.
- [x] Full quality gates and review complete with Critical 0 and High 0.

## Verification

- Claim service/support focused suite: 15 passed; focused coverage 94%.
- Generation, draft and anti-fabrication related suite: 228 passed.
- Full backend: 472 passed, 1 Windows symlink-privilege skip before the known host-load performance assertion exceeded 2 seconds once at 2.110 seconds; total coverage 89.03%.
- The identical assertion passed in the related-suite run; no test, threshold or validator was changed.
- Ruff format/check, strict mypy and `pip check`: pass for 69 files/environment.
- Dependency/API/persistence/migration/frontend/network/logging scope changes: 0.
- Parent cycle is rejected at DTO revalidation; missing parent and noncanonical sequence are blockers.
- Stale, wrong-scope, model-only and unresolved verified-source support are blockers.
- 30 total claims pass without truncation; inputs requiring 31 claims fail closed.
- User structure is linked only after equal trusted current RDKit reassessment.
- Semicolon source fragments remain fail-closed under the existing anti-mosaic rule; period/newline multi-clause sources remain exactly grounded.
- Final review: Critical 0, High 0.

## Completion report

- Implemented: standalone claim-support validator, conservative claim population, exact terminal input references, parent/review/count gates and structure-to-claim linkage.
- Claim numbers and parent dependency remain structured metadata; the text contains only exact user limitations. TASK-008 renders numbering/dependency without adding technical scope.
- Exclusions preserved: no patentability conclusion, Markush interpretation, automatic structure/scope generation, external service, API/migration or dependency change.
- Local checkpoint: pending `feat: add conservative claim support`; no remote operation.
- Next automatic action: local commit, local `main` fast-forward, then TASK-008 DOCX export.
