# TASK-008 — DOCX Export

- Status: Done
- Milestone: M4 Document
- Created: 2026-07-13
- Updated: 2026-07-13
- Branch: `codex/task-008-docx-export`
- Commit: Pending (this checkpoint)

## Scope

- approved `python-docx` and `defusedxml` exact locks
- validated Korean DOCX with warning, prior-art notice, seven sections and claims
- verified user structure PNG embedded only for the same current snapshot source
- bounded ZIP/XML/image relationship and reopen verification
- UUID-only, root-contained, non-reparse, atomic no-overwrite local artifact finalization
- UUID-only injection-safe download response headers
- rendered Korean/layout QA and installed Microsoft Word open/repaginate/close smoke

## Design preset

- `compact_reference_guide`
- Letter portrait, one-inch margins, 11 pt Malgun Gothic/Arial body, 1.25 line spacing
- restrained technical-document header/footer and warning callout; no tables

## Out of scope

- ChemDraw round-trip, editable chemistry objects, external links, US document
- remote download, cloud storage, deployment or external document processing

## Acceptance criteria

- [x] DOCX reopens and includes the required warning, notices, sections and claim numbering.
- [x] A current validated user structure is embedded; missing/stale structure image blocks export.
- [x] ZIP/XML/image checks pass and external relationships/macros/embedded objects are absent.
- [x] Local filename is UUID-only, root-contained and atomically finalized without reparse traversal.
- [x] Failure leaves no completed or partial artifact.
- [x] Rendered pages and Microsoft Word smoke pass with Korean text and structure visible.
- [x] Full quality gates and review complete with Critical 0 and High 0.

## Verification

- document suite: 16 passed, 85.91% branch-aware focused coverage
- full backend without coverage instrumentation: 489 passed, 1 Windows privilege skip
- full backend coverage excluding two separately-run timing assertions: 487 passed, 1 skip, 2 deselected, 88.60%; timing assertions 2 passed separately
- frontend regression: lint, typecheck, 29 tests at 80.42% branch coverage, production build pass
- dependency integrity: `pip check` and normalized freeze/lock parity pass
- actual loopback health/runtime smoke: pass with mock-only and outbound disabled
- Word COM open, repaginate and two-page print-layout render: pass; no residual Word process
- final synthetic QA artifact SHA-256: `f2d217609c7007881f3030eda72c29433b034ed6ea78b42cbd0a2442cd08d6cc`
- Prettier check: pre-existing CRLF materialization warnings in unchanged frontend files; no frontend file changed

## Review findings

- Resolved High: `os.replace` could overwrite a raced UUID target; atomic hard-link publish now fails closed without overwriting or deleting a foreign target.
- Resolved High: prior-art-not-searched notice was at the document end instead of immediately after the legal warning; placement and regression are corrected.
- Resolved High: internal OPC relationship traversal and encoded traversal were not rejected; both now fail closed.
- Resolved High: download response header contract was missing; exact UUID filename, MIME, length and `nosniff` headers reject filename injection.
- Open Critical: 0
- Open High: 0
