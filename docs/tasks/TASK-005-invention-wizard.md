# TASK-005 — Invention Wizard

- Status: Done
- Milestone: M2 Input
- Created: 2026-07-13
- Updated: 2026-07-13
- Branch: `codex/task-005-invention-wizard`
- Commit: Pending

## Scope

- 대한민국·한국어·등록 가능성 우선 고정 정책을 표시하는 단계별 입력 폼
- 명세서와 청구항 초안에 필요한 사용자 발명정보의 부분 저장
- 로컬 사건 목록을 통한 저장·재개와 낙관적 버전 충돌 안내
- 승인된 Ketcher standalone 구조 편집기와 SMILES 직접 입력 fallback
- 법률 검토 전 초안, 선행기술 조사 미수행, 수치·실험결과 비생성 고지

## Requirements

- FR-001~FR-008 applicable subset, FR-104, FR-505, FR-507
- AC-001, AC-003, AC-013
- DEC-023, DEC-024

## Out of scope

- 파일 업로드, 로그인·권한, 미국 관할, 외부 AI·검색, 자동 제출
- 브라우저 영구 저장, 구조 자동 생성, 정량 성능값 추정

## Acceptance criteria

- [x] 한국어 5단계 폼이 키보드로 진행되고 부분 입력을 로컬 API에 저장한다.
- [x] 저장된 사건을 목록에서 선택하여 최신 immutable snapshot으로 재개한다.
- [x] Ketcher와 직접 입력 SMILES가 동일한 `structure.smiles` 스키마를 사용한다.
- [x] blocker·needs-review 결과와 필수 경고를 사용자에게 표시한다.
- [x] 입력 본문을 URL, localStorage, sessionStorage 또는 console에 기록하지 않는다.
- [x] 파일 업로드, 로그인, 미국 관할 또는 자동 제출 UI가 없다.
- [x] 관련 품질 게이트와 독립 리뷰가 Critical 0, High 0으로 완료된다.

## Verification

- Frontend format, lint, strict typecheck: pass
- Frontend tests: 29 passed
- Frontend coverage: statements 85.44%, branches 80.42%, functions 86.31%, lines 87.95%
- Production build: pass; Ketcher is lazy-loaded and the large approved standalone chunks remain outside the initial app chunk
- Full backend regression: 435 passed, 1 Windows symlink privilege skip, total coverage 88.27%
- `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities
- Local HTTP runtime: mock provider, external AI/network disabled, prior-art not searched
- Browser smoke: Korean shell, save path, URL unchanged, desktop/mobile layout with no horizontal overflow
- Browser-found High: Ketcher 3.15.0 declaration/default-export mismatch; fixed to the actual named ESM export and covered by adapter regression
- Browser-found UI defect: mobile review marker stretching; fixed with an explicit bounded width
- Review-found High: typing-time trimming removed Korean spaces; normalization moved to the save boundary with regression coverage
- Review-found High: case detail response nested fields were not exact-key validated; recursive input/finding boundary validation added
- Final review: Critical 0, High 0

## Completion report

- Implemented: Korean five-step invention form, optional confirmed performance rows, same-schema Ketcher/SMILES input, local partial save, optimistic update, recent-case resume and readiness findings.
- Preserved exclusions: no upload, auth, US jurisdiction, browser persistence, external provider, auto-submit or invented value.
- Local checkpoint: pending `feat: add invention input wizard`; no remote operation.
- Next automatic action: local commit, local `main` fast-forward, then TASK-006 grounded mock draft.
