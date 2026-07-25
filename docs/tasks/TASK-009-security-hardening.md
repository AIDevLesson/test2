# TASK-009 — Security Hardening

- Status: Done
- Milestone: M5 Security
- Created: 2026-07-13
- Updated: 2026-07-13
- Branch: `codex/task-009-security-hardening`
- Commit: Pending (this checkpoint)

## Scope

- audit and enforce SEC-001 through SEC-033 for the local mock-only MVP
- close outbound socket and DNS bypasses while preserving loopback operation
- verify safe Host, Origin, CORS, headers, errors and minimal logging
- verify no browser storage, external frontend destination, forbidden endpoint or unapproved runtime adapter
- verify Git, artifact, environment and approved dependency boundaries

## Out of scope

- authentication, authorization, encryption, LAN/cloud deployment or OS sandboxing
- external AI, prior-art search, file upload, paid API or real secrets
- remote push, deployment or release

## Acceptance criteria

- [x] Non-loopback DNS and TCP/UDP connection paths fail closed; loopback remains usable.
- [x] Host, Origin, content type, request size and security headers pass integration tests.
- [x] Error and log paths do not expose invention input, local paths or secrets.
- [x] Production backend/frontend contain no external provider, search, upload or browser-storage path.
- [x] Tracked files and dependencies remain within approved local-only scope.
- [x] Full quality gates and review complete with Critical 0 and High 0.

## Verification

- security/config/runtime/API suite: 53 passed, 85.45% focused coverage
- full backend without instrumentation: 498 passed, 1 Windows privilege skip
- full backend coverage excluding two separately-run timing assertions: 496 passed, 1 skip, 2 deselected, 88.53%; timing assertions 2 passed separately
- frontend: lint, typecheck, 29 tests at 80.42% branch coverage and production build pass
- live loopback HTTP health/runtime smoke: pass with mock-only, outbound disabled and guard installed
- `pip check` and normalized Python freeze/lock parity: pass
- `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities
- tracked sensitive artifact, credential pattern, external production URL/import and scope audits: pass
- Python vulnerability scanner: not installed; no package was installed solely for this check

## Review findings

- Resolved High: direct UDP `sendto` could bypass the TCP-only outbound guard.
- Resolved High: `gethostbyname`, `gethostbyname_ex`, `gethostbyaddr` and `getnameinfo` could bypass the guarded `getaddrinfo` path.
- Resolved High: dependency, external runtime import, browser storage/console/external destination and environment/Git contracts lacked durable repository tests.
- Open Critical: 0
- Open High: 0
