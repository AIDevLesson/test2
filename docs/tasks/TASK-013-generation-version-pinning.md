# TASK-013 — 생성 버전 고정

- Status: Done
- Milestone: M7 Post-MVP Quality Hardening
- Created: 2026-07-14
- Updated: 2026-07-14
- Branch: `codex/task-013-generation-version-pinning`
- Commit: 이 문서를 포함하는 `feat: pin generation version manifests` local task commit

## 관련 요구사항과 결정

- `NFR-002`, `NFR-007`, `NFR-012`
- `DEC-007`, `DEC-016`, `DEC-027`, `DEC-028`
- `ARCH-005`, `ARCH-013`
- `IT-DB-004`, `IT-GEN-001`, `IT-DOCX-009`

## 목표

각 generation run에 provider kind/version, draft template version, claim template version과 output schema version을 불변 저장한다. GET과 DOCX export는 현재 코드의 기본값이 아니라 run에 고정된 exact manifest를 사용해 재구성하며, 미지원·혼합 버전은 자동 승격이나 fallback 없이 차단한다.

## 버전 계약

| Profile | Provider | Provider version | Draft template | Claim template | Output schema | 용도 |
|---|---|---|---|---|---|---|
| v1 legacy | `mock` | `mock-provider-v1` | `grounded-mock-v1` | `conservative-claim-v1` | `draft-v1` | 기존 row의 historical reconstruction 전용. 현재 safety 불일치 시 차단 |
| v2 current | `mock` | `mock-provider-v2` | `grounded-mock-v2` | `conservative-claim-v2` | `draft-v1` | 신규 generation 전용 |

`draft-v1`은 현재 `DraftBundle` wire schema가 유지되므로 두 profile에 공통이다. Profile version과 output schema version을 혼동해 존재하지 않는 `draft-v2`를 기록하지 않는다.

## 범위

### 포함

- immutable `GenerationVersionManifest`와 exact tuple registry
- 기존 `generation_runs` row를 v1으로 비파괴 backfill하는 forward-only migration
- 신규 run에 canonical v2 manifest 명시 저장
- provider/version field의 DB·repository 불변성
- v1 provider·claim transform의 replay-only compatibility capsule
- validated/exported v1·v2 run의 pinned reconstruction
- 미지원·혼합 manifest의 GET·export fail-closed
- 현재 safety를 통과한 기존 completed artifact bytes·hash·metadata 재사용 및 unsafe/unknown artifact 접근 차단
- migration·persistence·generation·DOCX·API 회귀

### 제외

- 외부 AI provider, 모델 선택 UI 또는 API version 선택 입력
- 신규 production dependency, API request/response schema 변경
- destructive migration, DB reset, 기존 artifact 재작성·삭제
- 과거의 현재 안전정책 위반 결과를 그대로 다시 export하는 동작
- 원격 push, PR, release와 배포

## 사전조건

- TASK-012 local checkpoint `4434ac3`
- APG-003 선택지 1과 DEC-027을 포함한 최신 terminal safety invariant
- 기존 SQLite 데이터와 artifact를 삭제하거나 reset하지 않음
- 실제 발명정보를 열람 fixture로 사용하지 않고 synthetic 데이터만 사용

## 예상 변경 파일

- `backend/patentpilot/domain/generation_versions.py`, domain exports
- `backend/patentpilot/ports/persistence.py`
- `backend/patentpilot/adapters/persistence/models.py`, `repository.py`
- `alembic/versions/0002_*.py`
- generation v1 compatibility adapters와 exact profile registry
- `backend/patentpilot/application/services.py`, `errors.py`, `main.py`
- persistence·generation·documents·API tests
- `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/TEST_PLAN.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, `README.md`

## 구현 단계

1. exact v1/v2 manifest와 current profile을 중앙 도메인 계약으로 정의한다.
2. 비파괴 `0002` migration으로 네 version column을 추가하고 모든 기존 row를 v1으로 backfill한다.
3. repository는 신규 v2 manifest를 명시 저장하고 provider/version update와 mixed tuple을 거부한다.
4. v1 provider·claim transform을 replay-only capsule로 보존하고 v2 current pipeline과 exact registry로 분리한다.
5. 신규 generation은 v2만 생성하고 GET·export는 저장 manifest로 pipeline을 resolve한다.
6. v1 historical 형식을 소급 변경하지 않되 명세서 support, anti-fabrication과 DEC-027을 포함한 현재 terminal safety를 적용한다. 호환되지 않는 legacy run과 기존 artifact는 정적 오류로 차단하며 파일·metadata를 수정하지 않는다.
7. case·snapshot·finding·artifact migration 보존성, 실제 migrated SQLAlchemy v1 경로, v1/v2 deterministic transform, component binding, DOCX·download와 unsupported fail-closed를 검증한다.
8. 전체 gate와 독립 red-team review 후 local checkpoint commit을 만든다.

## 승인 기준

- [x] 기존 row 수·ID·상태·timestamp·snapshot/finding/artifact 관계와 payload/hash가 보존되고 v1 manifest로 backfill된다.
- [x] 신규 row는 canonical v2 manifest 전체를 명시적으로 저장한다.
- [x] provider와 네 version field는 run 생성 후 DB·repository에서 변경할 수 없다.
- [x] exact v1/v2 tuple만 resolve하며 unknown·mixed tuple은 fallback 없이 차단한다.
- [x] 신규 generation은 API 선택 없이 v2만 사용한다.
- [x] GET·export가 저장 manifest의 v1/v2 pipeline으로 결정론적으로 재구성한다.
- [x] 현재 safety invariant와 호환되지 않는 v1 run은 새 artifact·상태 변경 없이 fail-closed한다.
- [x] 기존 completed artifact는 bytes·SHA·metadata를 재작성하지 않으며 profile·safety 확인 전 반환하거나 download하지 않는다.
- [x] API request/response shape, production dependency, 외부 전송과 secret 사용이 변하지 않는다.
- [x] IT-DB-004, IT-GEN-001, IT-DOCX-009와 전체 quality gate가 통과하고 최신 독립 재감사 Critical/High가 0이다.

## 완료 증거

- 전체 gate: backend 832 passed, 1 OS directory-symlink 권한 skip, 2 timing deselected, branch coverage 88.88%; 별도 timing 2 passed
- frontend: 50 passed, statements 86.11%, branches 88.25%, functions 86.54%, lines 87.25%, production build와 production dependency audit 통과
- migration: 0001 synthetic case·snapshot·run·finding·completed artifact의 모든 기존 열·관계·timestamp·payload/hash 보존 및 v1 backfill, 신규 v2-only insert 검증
- generation/DOCX: exact component profile binding, migrated SQLAlchemy v1 fail-closed, current v2 export, unknown·mixed·unsafe v1 artifact 접근 차단과 원본 bytes·SHA·metadata 보존 검증
- review: 최초 독립 감사 High 4·Medium 3을 수정하고 최종 persistence·pipeline·문서/scope 재감사 Critical 0, High 0, Medium 0
- 범위: production dependency, 공개 API schema, 외부 전송, 실제 secret·기밀 fixture, remote operation 변경 0
- 미실행: 실제 사용자 사건 DB를 열거나 migration하지 않았다. synthetic DB로만 검증했으며 실제 DB는 다음 정상 애플리케이션 시작 때 forward migration 대상이다.
- 잔여 위험: historical v1이 현재 specification support·anti-fabrication·DEC-027을 충족하지 못하면 기존 파일은 보존되지만 접근이 차단되며, 현재 입력으로 새 v2 generation이 필요하다.

## 테스트와 명령

- `.\.venv\Scripts\python.exe -m pytest backend\tests\persistence -q`
- `.\.venv\Scripts\python.exe -m pytest backend\tests\generation backend\tests\documents backend\tests\api\test_cases.py -q`
- `.\.venv\Scripts\python.exe -m ruff check backend alembic`
- `.\.venv\Scripts\python.exe -m mypy backend\patentpilot backend\tests`
- `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1`
- migration row/payload/hash diff, secret·dependency·scope·Git diff와 독립 red-team audit

## 중단 조건

- destructive migration, DB reset 또는 기존 artifact 재작성 필요
- 현재 DEC-027·anti-fabrication 정책을 약화해야만 v1을 replay할 수 있음
- 신규 production dependency, 외부 provider, 실제 secret 또는 기밀 사건 사용 필요
- API 공개 schema 또는 core architecture를 승인 범위 밖으로 변경해야 함

## 롤백

코드와 forward migration commit을 되돌리되 적용된 DB에서 column을 제거하거나 데이터를 reset하지 않는다. v1 default column은 이전 코드와 공존할 수 있게 유지하고 기존 artifact는 삭제하지 않는다.

## 완료 보고 형식

- Phase와 task
- 구현 요구사항
- 변경 파일과 이유
- migration·명령·테스트 결과
- 미실행 검증과 이유
- 수정한 red-team finding
- 문서 변경
- 잔여 위험 및 backlog
- local commit hash/message
- local `main` 통합 결과와 다음 action
