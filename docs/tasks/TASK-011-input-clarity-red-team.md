# TASK-011 — 입력 명료성 및 Red-team UX 강화

- Status: Done
- Milestone: M7 Post-MVP Quality Hardening
- Created: 2026-07-14
- Updated: 2026-07-14
- Branch: `codex/task-011-input-clarity-red-team`
- Commit: 이 문서를 포함하는 `fix: clarify invention input workflow` local task commit

## 관련 요구사항과 결정

- `FR-001`~`FR-008`, `FR-101`, `FR-102`, `FR-105`, `FR-504`, `FR-505`, `FR-507`
- `NFR-005`~`NFR-007`, `EX-001`, `EX-006`, `EX-008`, `EX-017`
- `AC-001`~`AC-003`, `AC-012`, `AC-013`
- `DEC-002`, `DEC-005`, `DEC-014`~`DEC-016`, `DEC-019`, `DEC-024`, `DEC-025`

## 목표

OLED 소재 연구원이 각 입력란에서 무엇을, 왜, 어느 수준으로 작성해야 하는지 즉시 이해하도록 한다. 임시 저장과 초안 생성 필수 조건을 구분하고, 생성 전에 누락·모호성·근거 부족을 red-team 관점에서 보여준다. 입력 중 공백 손실, 미저장 사건 전환, 저장 응답 경합으로 인한 데이터 유실을 방지한다.

## 범위

### 포함

- 모든 입력란의 영구 표시 label, `초안 생성 필수`·`유형별 필수`·`선택 입력` 구분
- 목적, 작성 방법, 안전한 합성 예시와 금지 입력을 연결한 `aria-describedby`
- 발명 유형에 따른 대표 SMILES 필수성 안내를 `DEC-024`와 정확히 동기화
- 발명 특징의 입력 중 공백과 줄바꿈 보존, 저장 경계 정규화
- 미저장 변경이 있는 사건 전환의 명시적 확인과 저장 중 편집 유실 방지
- 기대 효과와 실제 확인 성능, 계획 경로와 실제 수행 사실의 명확한 분리
- 숫자 성능값 inline 검증, 한국어 지표명, 시료·조건이 포함된 목록
- 전체 입력 검토, 필수 완성도, field별 blocker 이동과 red-team 품질 경고
- 현재 단계 표시, focus, keyboard, screen-reader, mobile 레이아웃 개선

### 제외

- 입력 schema, API 또는 DB migration
- 생성 template·claim 문언 변경(TASK-012)
- generation run template version 고정(TASK-013)
- 외부 AI·검색·업로드·인증·미국 관할·배포
- 실제 미공개 발명정보 또는 실제 특허·성능 fixture

## 사전조건

- G9 local MVP 완료 및 `ceaa949` clean baseline
- 승인된 React/TypeScript stack과 기존 API contract 유지
- 새 production dependency 없음

## 예상 변경 파일

- `frontend/src/InventionWizard.tsx`
- `frontend/src/InventionWizard.test.tsx`
- `frontend/src/styles.css`
- 필요 시 frontend 내부의 작은 metadata 또는 순수 validation module와 해당 tests
- `docs/DECISIONS.md`, `docs/TEST_PLAN.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, `README.md`

## 구현 단계

1. 입력 metadata를 한 곳에 정의해 label, 단계, 필수성, 설명, 예시와 finding 경로를 공유한다.
2. Field/Area/select를 접근 가능한 field group으로 구성하고 placeholder를 저장값과 분리한다.
3. raw 발명 특징 문자열을 입력 중 보존하고 저장 시에만 line normalize한다.
4. 사건 재개를 선택과 불러오기 동작으로 분리하고 dirty 확인 및 busy 잠금을 추가한다.
5. 성능값 숫자·단위 검증과 사용자 친화적 목록을 추가한다.
6. 전 입력 요약과 field별 수정 동작, 생성 blocker와 비차단 품질 위험을 분리한 red-team panel을 추가한다.
7. 현재 단계 focus/ARIA, focus-visible, compact mobile stepper와 긴 값 wrapping을 적용한다.
8. component·accessibility·responsive 회귀 테스트와 전체 quality gate를 수행한다.

## 테스트와 명령

- `npm.cmd test -- InventionWizard.test.tsx`
- `npm.cmd run format:check`
- `npm.cmd run lint`
- `npm.cmd run typecheck`
- `npm.cmd run test:coverage`
- `npm.cmd run build`
- 필요 시 `pytest` API/E2E 회귀
- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1`
- 합성 데이터로 desktop/mobile browser visual·keyboard smoke

## 승인 기준

- [x] 각 입력란이 목적·필수성·작성 방법을 placeholder에만 의존하지 않고 표시한다.
- [x] 신규 화합물·치환기 범위는 유효 SMILES가 초안 생성 필수임을 동적으로 표시한다.
- [x] 입력 예시가 자동으로 값이나 생성 근거가 되지 않는다.
- [x] `특징 A`처럼 입력한 공백과 줄바꿈이 화면 및 저장 payload에서 보존된다.
- [x] 미저장 사건 전환 또는 저장 중 응답으로 사용자 입력이 조용히 유실되지 않는다.
- [x] 합성 계획이 수행 사실로 오인되지 않고, 예상 효과와 측정값이 분리된다.
- [x] 성능값은 숫자 여부를 field 가까이에서 검증하고 목록은 한국어 지표·시료·조건을 표시한다.
- [x] 최종 검토에서 모든 입력, 필수 완성도, blocker, 비차단 red-team 위험과 수정 위치를 확인할 수 있다.
- [x] active step, first blocker focus, `aria-current`, `aria-describedby`, `focus-visible`이 검증된다.
- [x] 320px 이상 viewport에서 긴 SMILES·성능값 때문에 수평 overflow가 발생하지 않는다.
- [x] 기존 partial save/resume, no-browser-storage, unsaved-generation invalidation, no-upload/auth/US 동작이 회귀하지 않는다.
- [x] 적용 가능한 전체 quality gate가 통과하고 Critical/High UX finding이 0이다.

## 완료 검증

- 전체 gate: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1` 성공
  - backend: 499 passed, 1 Windows 권한 skip, 2 timing deselected, coverage 88.07%
  - 별도 timing 회귀: 2 passed
  - frontend: 50 passed, statements 86.11%, branches 87.90%, functions 86.54%, lines 87.25%
  - Ruff, strict mypy, `pip check`, Prettier, ESLint, TypeScript, production build, npm production audit와 HTTP smoke 통과
- 실제 브라우저 QA:
  - desktop 1280×720과 mobile 320×568에서 문서 수평 overflow 0
  - 10,000자 SMILES, 40자리 수치, 500자 시료명, 20,000자 조건과 긴 검토 목록에서도 문서 폭 유지
  - 단계 텍스트 대비 6.47:1 이상, active 단계 8.54:1, focus-visible 2.4px 확인
  - dirty 사건 전환 시 안전 동작으로 focus 이동, 대상 사건 반복 표시와 console warn/error 0 확인
  - 브라우저 제어기의 Enter 전달 한계는 native button Enter/Space component test로 보완
- 수정한 High 위험:
  - Ketcher 미전송 편집, stale SMILES, 동기 예외, 비동기 읽기 중 직접 입력·단계 이동·저장·사건 전환 유실
  - 미추가 성능값의 조용한 저장 누락과 사건 간 잔존
  - API 응답의 case/version/snapshot/run 상관관계 미검증
  - 조건부 필수성의 screen-reader 연결 누락과 사건 전환 확인 focus 계약
  - 제목 없는 사건 식별 불가, frontend/backend 입력 한도 불일치, 단계 설명 대비 미달
- 잔여 비차단 위험: Ketcher production chunk 크기 경고는 기존 backlog에 유지한다.
- 최종 독립 재검토: 최신 전체 gate 이후 두 감사자 모두 Critical 0, High 0.

## 중단 조건

- 입력 schema/API/DB 변경 없이는 핵심 승인 기준을 충족할 수 없음
- 새 production dependency 또는 core architecture 변경 필요
- 실제 비밀정보, 외부 전송 또는 파괴적 작업 필요
- 기존 보안·anti-fabrication test를 약화해야만 통과 가능

## 롤백

TASK-011 단일 local commit을 되돌리면 기존 wizard와 문서 상태로 복구된다. 사건 DB 삭제·reset 또는 migration rollback은 수행하지 않는다.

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
