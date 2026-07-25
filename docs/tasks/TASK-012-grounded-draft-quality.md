# TASK-012 — 근거 기반 명세서·청구항 품질

- Status: Done — APG-003 Option 1 Applied
- Milestone: M7 Post-MVP Quality Hardening
- Created: 2026-07-14
- Updated: 2026-07-14
- Branch: `codex/task-012-grounded-draft-quality`
- Commit: 이 문서를 포함하는 `feat: harden grounded patent draft quality` local task commit

## 관련 요구사항과 결정

- `FR-101`~`FR-105`, `FR-301`~`FR-306`, `FR-402`, `FR-408`, `FR-501`~`FR-505`, `FR-601`~`FR-604`, `FR-701`~`FR-703`
- `NFR-001`~`NFR-003`, `NFR-007`, `NFR-012`, `EX-005`, `EX-006`, `EX-008`, `EX-013`, `EX-017`
- `AC-004`, `AC-007`, `AC-011`~`AC-013`, `AC-016`
- `DEC-003`, `DEC-004`, `DEC-007`, `DEC-014`~`DEC-016`, `DEC-019`, `DEC-024`~`DEC-027`
- `APG-003` 선택지 1

## 목표

결정론적 mock 출력이 사용자 입력을 무맥락으로 복사하지 않고, 중립적인 명세서 구조 안에서 발명 아이디어·해결수단·핵심 특징·대표 구조와 실제 근거를 구분해 보여주도록 한다. 청구항은 발명 유형별로 분기하되 모든 실질 한정이 동일 snapshot의 정확한 사용자 입력에 종결되게 한다.

## 범위

### 포함

- versioned formatting fragment와 exact user clause를 조합한 7개 명세서 절
- 해결수단 절에 발명 아이디어, 해결수단, 핵심 특징과 제공된 대표 SMILES 반영
- 기대 효과와 실제 측정값의 명시적 분리
- 실제 수행·확인 절차만 실시예 근거로 사용하고 계획·추정 절차는 fail-closed
- multi-clause 사용자 입력에 clause별 assertion kind·provenance 연결
- 4개 발명 유형별 `법률 문장화 전 claim 근거 골격` label과 exact current-input limitation/support 검증
- 저장 가능한 입력량과 실제 generation·claim assertion 한도를 분리한 field-level readiness blocker
- 모든 claim limitation의 exact immutable input support와 종속관계 유지
- provider, claim, anti-fabrication, API, E2E와 DOCX 회귀

### 제외

- 신규 endpoint·request/response schema, DB migration 또는 generation metadata 변경(TASK-013). 기존 readiness finding 동작 보강은 포함한다.
- 외부 AI·선행기술 검색·새 특허/논문 사실
- 신규 구조·Markush·실험·비교예·수치 생성
- 법률 판단, 특허성·등록 가능성·침해·FTO 결론
- production dependency, 업로드, 인증, 배포와 remote operation

## 사전조건

- TASK-011 완료 commit `7eaeb24`와 승인된 M7 품질 범위
- APG-003 선택지 1 및 DEC-027
- 기존 API·DB schema와 production dependency 유지
- 실제 비밀·미공개 사건·외부 provider 없이 합성 fixture만 사용

## 예상 변경 파일

- `backend/patentpilot/adapters/generation/`, `backend/patentpilot/domain/claim_support.py`, `anti_fabrication.py`, `drafts.py`, `rules.py`
- `backend/patentpilot/adapters/documents/docx_exporter.py`, `backend/patentpilot/application/services.py`
- 관련 `backend/tests/` API·domain·generation·DOCX·E2E 회귀
- `frontend/src/InventionWizard.tsx`, `inventionForm.ts` 및 해당 tests
- `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/TEST_PLAN.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, `README.md`

## 구현 단계

1. 중립적 section formatting과 `법률 문장화 전 claim 근거 골격` fragment를 versioned enum과 exact allowlist로 정의한다.
2. 사용자 입력을 validator와 동일한 clause 경계로 분리하고, 수행·메커니즘·인과·정성효과 kind를 source text에 맞춰 연결한다.
3. 해결수단·효과·실시예를 여러 입력 source로 구조화하되 각 clause의 exact source reference를 유지한다.
4. claim prefix를 발명 유형별로 분기하고 solution·feature의 exact limitation 정책을 유지한다. DEC-027에 따라 신규 화합물·치환기 범위의 `/representative_smiles` source만 독립항에 포함한다. 조성물·성능 개선은 exact 선택 구조와 current source를 비청구항 명세서에, 구조 이미지를 DOCX에 유지하되 같은 source path는 claim graph에서 제외한다.
5. 입력 밖 문구·수치·식별자, 계획 합성, unsupported claim이 계속 차단되는 adversarial test를 추가한다.
6. API·DOCX를 포함한 전체 gate와 독립 red-team review를 수행한다.

## 테스트와 명령

- `.\.venv\Scripts\python.exe -m pytest backend\tests\generation\test_claim_service.py backend\tests\domain\test_rules.py backend\tests\api\test_cases.py backend\tests\documents\test_docx_exporter.py backend\tests\e2e\test_mvp_flow.py -q`
- `.\.venv\Scripts\python.exe -m ruff check backend`
- `.\.venv\Scripts\python.exe -m mypy backend\patentpilot backend\tests`
- `npm.cmd test -- --run src/InventionWizard.test.tsx src/inventionForm.test.ts`
- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1`
- secret·dependency·scope·Markdown link·Git diff audit와 독립 red-team review

## 승인 기준

- [x] 7개 본문 절과 청구항 절이 canonical order를 유지한다.
- [x] 기술분야·배경·과제는 중립 label과 정확한 사용자 clause만 포함한다.
- [x] 해결수단 절에 아이디어·해결수단·모든 핵심 특징과 제공된 대표 구조가 source별로 구분된다.
- [x] 기대 효과는 측정 결과가 아님을 표시하고 실제 performance data와 분리한다.
- [x] 실시예는 실제 수행·확인 절차와 실제 측정값만 사용하며 계획·추정 경로는 차단한다.
- [x] multi-clause 사용자 입력의 수행·메커니즘·인과·정성효과가 false positive 없이 exact source로 검증된다.
- [x] 4개 발명 유형이 서로 다른 claim 근거 골격 label을 사용하고 UI·DOCX가 출원용 청구항 문장이 아님을 표시하며 새 Markush·구성·수치 한정을 만들지 않는다.
- [x] claim 29개 특징 한도와 block assertion 한도를 readiness에서 field-level blocker로 표시하고 pending run 전에 차단한다.
- [x] APG-003 선택지 1에 따라 `new_compound`·`substituent_scope`의 `/representative_smiles` source는 독립항에 정확히 1회 포함한다. `composition`·`performance_improvement`의 exact 선택 구조와 current source는 비청구항 명세서에, 구조 이미지는 DOCX에 존재하며 같은 source role/reference는 claim limitation support/provenance, claim·claim-block provenance와 claim assertion에서 0건이다. 동일 문자열의 별도 `solution` support는 허용한다.
- [x] 모든 claim limitation과 종속관계가 exact current input support를 유지한다.
- [x] 입력되지 않은 특허번호·수치·실험사실·법률결론과 unsupported scope를 계속 차단한다.
- [x] API·DOCX·E2E와 전체 quality gate가 통과하고 최신 독립 재감사에서 Critical/High finding이 0이다.

## 검증 증거

- APG-003 반영 후 첫 전체 gate: backend 804 passed, 1 Windows 권한 skip, 2 timing deselected, coverage 88.79%; timing 2 passed; frontend 50 passed와 전체 format·lint·typecheck·build·audit·smoke 통과
- 첫 전체 gate 이후 문서 감사에서 ARCHITECTURE의 기존 all-structure-to-claim 전제와 미실행 최종 검증 체크 표시를 High로 발견해 DEC-027 구조 역할 계약과 상태를 수정했다.
- 최종 전체 gate: backend 810 passed, 1 directory-symlink 권한 skip, 2 timing deselected, coverage 88.78%; timing 2 passed; frontend 50 passed와 format·lint·strict mypy·typecheck·build·production audit·HTTP smoke 통과
- 최신 문서 수정 후 `git diff --check`와 repository contract 6 tests 통과
- 최신 독립 코드·문서·scope/security 재감사: Critical 0, High 0, Medium 0
- 승인 전 baseline 전체 gate: backend 789 passed, 1 Windows 권한 skip, timing 2건 분리 실행 2 passed, coverage 88.80%

- frontend 최신 전체 gate: 50 passed, statements 86.11%, branches 88.25%, functions 86.54%, lines 87.25%
- 독립 고정 corpus 재감사: 미래·계획 합성 43/43, 완료 결과 32/32, 법률 결론 32/32 차단; 정상 완료 합성 8/8, 안전 합성 11/11, 안전 기대·검토 10/10 허용; Critical 0, High 0, Medium 0
- APG-003 회귀: 두 선택 구조 유형이 validated generation·DOCX export를 완료한다. Exact current source는 비청구항 명세서에, 구조 이미지는 embedded media에 존재하고 `/representative_smiles` role/reference는 모든 claim graph surface에서 0건이며 조작된 배치·명세서 누락 bundle은 차단한다. 같은 문자열의 `/solution` claim support는 허용한다.
- 외부 AI·검색·실제 발명정보·새 production dependency·remote operation: 사용 또는 변경 없음
- 현재 청구항 출력은 exact 입력 한정과 발명 유형 label을 조합한 보수적 근거 골격이다. 법률 문장과 권리범위는 변리사 등 전문가 검토가 필요하며 mock이 이를 임의 보완하지 않는다.
- APG-003 선택지 1은 DEC-027로 승인·반영됐다. 최종 전체 회귀 후 TASK-012 checkpoint commit은 가능하지만, TASK-013 version pinning까지 완료·검증하기 전에는 local `main`에 통합하지 않는다.

## 중단 조건

- 실질 claim 범위 또는 합성 계획 허용 정책을 새로 결정해야 함
- schema/API/DB 또는 core architecture 변경 필요
- 새 production dependency, 실제 외부 전송·비밀·유료 API 필요
- 기존 anti-fabrication 또는 claim support test를 약화해야만 통과 가능

## 롤백

TASK-012는 TASK-013의 version manifest·과거 run backfill과 함께만 local `main`에 통합한다. 롤백 시 두 task의 호환 계약을 함께 보존하고 사용자 DB·사건·artifact는 삭제하거나 reset하지 않는다.

## 완료 보고 형식

- Phase와 task
- 구현 요구사항
- 변경 파일과 이유
- 실행 명령 및 결과
- 미실행 검증과 이유
- 수정한 red-team finding
- 문서 변경
- 잔여 위험 및 backlog
- local commit hash/message
- 다음 action
