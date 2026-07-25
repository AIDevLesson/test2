# TASK-006 — Grounded Mock Draft

- Status: Done
- Milestone: M3 Draft
- Created: 2026-07-13
- Updated: 2026-07-13
- Branch: `codex/task-006-grounded-mock-draft`
- Commit: Pending

## Scope

- provider-neutral generation port and deterministic local mock adapter
- seven approved specification sections plus a missing claims block
- explicit missing markers for absent optional input
- exact immutable input provenance for synthesis and user performance values
- mandatory anti-fabrication validation before returning a draft bundle

## Out of scope

- external AI, prior-art search, claims, DOCX, persistence migration or HTTP expansion
- invented background, experiment/comparison results, performance or patent conclusions

## Acceptance criteria

- [x] Same snapshot, run and template version produce byte-equivalent schema output.
- [x] Exactly seven approved specification sections and one claims placeholder are returned in canonical order.
- [x] Optional absence remains `[입력 필요]` with `missing_input`; required absence is rejected.
- [x] Synthesis and performance facts appear only with exact immutable input references.
- [x] Anti-fabrication findings fail closed and no external/network path exists.
- [x] Full quality gates and review complete with Critical 0 and High 0.

## Verification

- Ruff format/check and strict mypy: pass for 66 backend source/test files.
- Provider contract suite: 23 passed; adapter/port focused coverage 98%.
- Full backend: 457 passed, 1 Windows symlink-privilege skip before the documented host-load performance assertion exceeded 2 seconds once; total coverage 88.73%.
- The identical performance test passed immediately in isolation without changing code, validation or threshold.
- `pip check`: pass.
- Scope audit: no API, persistence, migration, dependency, frontend, external client, network, clock, random or logging path added.
- Determinism: UUIDv5 identifiers depend only on template version, immutable scope, run and semantic role.
- Grounding: required sections use exact user sources; performance assertions retain immutable performance references; standalone color coordinates and unclassified `other` numeric values fail closed.
- Patent identifiers: supported user-provided identifiers remain `user_confirmed`; no identifier is introduced or upgraded to `source_grounded`.
- Final review: Critical 0, High 0.

## Completion report

- Files: provider port, deterministic local mock adapter, generation contract tests and orchestration records.
- Exclusions preserved: no external AI/search, invented fact, claims, DOCX, HTTP expansion, migration or dependency change.
- Local checkpoint: pending `feat: add grounded mock draft provider`; no remote operation.
- Next automatic action: local commit, local `main` fast-forward, then TASK-007 claim-support.
