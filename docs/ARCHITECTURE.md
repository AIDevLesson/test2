# PatentPilot 로컬 MVP 아키텍처

- 문서 상태: Active
- 최초 작성일: 2026-07-12
- 최종 수정일: 2026-07-14
- 관련 결정: DEC-001~DEC-028
- 관련 요구사항: MVP로 분류된 FR, NFR, EX, SC, AC 전체
- 보안 기준: `docs/SECURITY.md`

## 1. 아키텍처 목표

PatentPilot MVP는 대한민국용 한국어 특허 초안을 로컬에서 생성하는 modular monolith다. 기본은 결정론적 mock provider이며, 명시적 공개·합성 입력에 한해 OpenAI가 문장 표현을 보조한다. 모든 결과는 구조·수치·청구항 지원과 문서 일관성을 로컬에서 검증한 뒤 `.docx`를 생성한다.

설계 우선순위는 다음과 같다.

1. 실제 미공개 발명정보의 외부 전송 차단
2. 입력 근거를 넘는 기술·법률·실험 사실 비생성
3. mock AI와 결정론적 검증의 분리
4. 명시적 provenance와 생성 차단 상태
5. 한 명의 개발자가 유지 가능한 로컬 단일 서비스
6. 향후 승인된 provider를 adapter 뒤에 추가할 수 있는 경계

## 2. 핵심 결정

| ID | 상태 | 결정 |
|---|---|---|
| ARCH-001 | Accepted | React·TypeScript·Vite SPA와 FastAPI backend로 구성한 로컬 modular monolith를 사용한다. |
| ARCH-002 | Accepted | 로컬 production 실행에서는 FastAPI가 빌드된 SPA와 API를 단일 loopback origin으로 제공한다. |
| ARCH-003 | Accepted | SQLite + SQLAlchemy + Alembic을 사용하고 `CaseRepository` port로 저장소를 격리한다. |
| ARCH-004 | Accepted | schema 기반 동기식 생성 pipeline을 사용하며 자유형 agent framework, queue, worker를 MVP에서 제외한다. |
| ARCH-005 | Accepted | `ModelProvider` port와 결정론적 `MockModelProvider`만 구현한다. |
| ARCH-006 | Accepted | Ketcher는 사용자 구조 입력 UI, RDKit은 사용자 제공 SMILES의 parsing·normalization·2D rendering에 사용한다. |
| ARCH-007 | Accepted | 초안 생성과 결정론적 검증을 분리하고 검증된 draft만 DOCX exporter로 전달한다. |
| ARCH-008 | Accepted | `python-docx`로 한국어 DOCX를 만들고 사용자 제공 구조 이미지를 package 내부에 임베드한다. |
| ARCH-009 | Accepted | provenance를 input field, draft block, claim limitation과 validation finding 단위로 추적한다. |
| ARCH-010 | Accepted | 로그인, 업로드, 외부 AI·검색, 신규 구조 자동 생성, 자동 제출과 배포는 MVP 경계 밖이다. |
| ARCH-011 | Accepted | Ketcher는 승인된 `ketcher-standalone`의 `StandaloneStructServiceProvider`로 외부 Indigo 없이 로컬 실행한다. |
| ARCH-012 | Accepted | `/representative_smiles` source path의 claim 역할은 발명 유형에서 결정론적으로 파생한다. 신규 화합물·치환기 범위는 `claim_limitation`, 조성물·성능 개선의 선택 구조는 `specification_only`이며 후자의 source role/reference는 claim graph에 연결하지 않는다. 동일 문자열의 다른 source path는 별도로 판정한다. |
| ARCH-013 | Accepted | generation run의 exact version manifest를 persistence 경계에서 불변 저장하고, application의 명시적 profile registry가 전체 tuple 및 provider·claim·exporter의 선언 profile을 함께 검증한다. v1은 historical reconstruction 전용, v2는 신규 생성 전용이며 unknown·mixed·cross-wired profile과 현재 terminal safety 불일치 legacy 결과는 fail-closed한다. 기존 artifact도 반환·download 전에 같은 profile과 safety를 재검증하되 bytes·hash·metadata는 수정하지 않는다. |

## 3. 시스템 컨텍스트

```mermaid
flowchart LR
    U["OLED 소재 연구원"] --> B["로컬 브라우저<br/>React + Ketcher"]
    B -->|"same-origin JSON"| A["FastAPI modular monolith"]
    A --> S["Application services"]
    S --> M["MockModelProvider<br/>in-process"]
    S --> V["Deterministic validators"]
    S --> C["RDKit adapter<br/>local only"]
    S --> N["OutboundNetworkGuard<br/>loopback only"]
    S --> D["DOCX exporter<br/>python-docx"]
    S --> R["CaseRepository"]
    R --> Q[("Local SQLite")]
    D --> F["Local DOCX artifact"]
    X["External AI / Search"] -. "MVP 미등록·차단" .-> S
```

외부 AI와 검색은 단순 UI 비활성화가 아니라 설정, provider adapter와 outbound allowlist에서 통제한다. OpenAI adapter는 `api.openai.com`만 허용하고, 제목에 `[공개]`·`[합성]` 표시가 없는 사건은 전송하지 않는다.

## 4. 저장소 구조

```text
frontend/
  src/
    api/                       # typed API client
    app/                       # router, shell, providers
    features/case-wizard/      # 단계별 발명정보 입력
    features/structure-input/  # Ketcher adapter와 SMILES fallback
    features/draft-review/     # 섹션·청구항·provenance 표시
    features/validation/       # blocker와 needs_review 표시
    features/docx-export/      # 검증된 artifact 다운로드
    shared/                    # UI primitives, types, validation helpers
  tests/

backend/
  patentpilot/
    api/v1/                    # HTTP schema, route, middleware
    application/               # save, generate, validate, export use case
    domain/                    # entity, value object, validator, state rules
    ports/                     # provider, repository, chemistry, exporter
    adapters/providers/        # mock만 구현
    adapters/persistence/      # SQLite/SQLAlchemy
    adapters/chemistry/        # RDKit
    adapters/documents/        # python-docx
    core/                      # loopback config, logging, errors
  tests/

alembic/                       # 비파괴적 schema migration
docs/tasks/                    # 한 번에 하나의 활성 TASK
local-data/                    # SQLite, Git 제외
artifacts/                     # 임시 렌더링, Git 제외
outputs/                       # DOCX, Git 제외
```

API route와 React component는 SQLAlchemy, RDKit, python-docx를 직접 호출하지 않는다. 외부 기술은 port와 adapter 뒤에 둔다.

## 5. 계층 책임

### 5.1 Frontend

- 한국어 단계형 wizard와 저장·재생성 UX
- Ketcher와 SMILES 텍스트 fallback의 입력 동기화
- 필수 입력, provenance, `missing_input`, blocker와 검토 경고 표시
- 발명 유형별 대표 구조의 `claim_limitation`·`specification_only` 역할 안내
- `prior_art_status=not_searched`와 외부 선행기술 조사 미수행 고지를 항상 표시
- API 응답을 사실로 확정하지 않고 서버 validation 결과를 표시
- 사건 본문을 브라우저 영구 저장소에 보관하지 않음

### 5.2 API

- Pydantic request/response schema와 길이·enum·UUID 검증
- Host·Origin·CORS·보안 헤더
- application use case 호출과 안전한 오류 코드 변환
- 사건 본문을 로그에 남기지 않음
- `PATENTPILOT_*` fail-closed 설정과 loopback 외 socket·DNS 거부 guard 설치

### 5.3 Application

- 저장, 입력 snapshot, generation, validation, export 흐름 조정
- transaction과 상태 전이 관리
- provider·chemistry·repository·exporter port 조합
- blocker가 있으면 export 호출 금지

### 5.4 Domain

- jurisdiction, language, invention type, strategy, provenance value object
- claim dependency, support reference와 source-path 기반 구조 배치 정책
- 수치·특허번호·실험 단정·구조·번호 일관성 검사
- 순수하거나 결정론적인 로직으로 유지

### 5.5 Adapters

- `MockModelProvider`: 입력 기반 고정 template로 schema 출력
- `SqlAlchemyCaseRepository`: local SQLite 저장
- `RdkitChemistryService`: parsing, canonical SMILES, 2D PNG
- `DocxDocumentExporter`: 검증된 draft의 `.docx` 직렬화

## 6. 생성 흐름

1. 단계별 폼 입력을 Pydantic schema로 검증한다.
2. 선택적 사용자 SMILES를 RDKit으로 parsing·sanitization한다.
3. 현재 입력의 immutable `InputSnapshot`을 저장한다.
4. `GenerationRun(provider=mock)`을 시작한다.
5. mock provider는 사용자 입력과 버전이 고정된 template만 사용해 구조화 draft를 만든다.
6. 사용자 사실은 `user_confirmed`, 형식화 allowlist 표현은 `model_suggested`, 누락은 `missing_input`으로 표시하고 `prior_art_status=not_searched`를 고정한다.
7. schema, 금지 사실, assertion source, 수치 source, claim dependency/support graph, 발명 유형에서 파생한 구조 역할과 번호 일관성을 검사한다. `/representative_smiles` source path의 `claim_limitation` 역할은 독립항 1에 정확히 한 번 연결한다. `specification_only` 역할은 claim limitation support/provenance, claim provenance, claim-block provenance와 claim assertion에 같은 source path reference가 0개인지 검사한다. 두 역할 모두 exact current source가 비청구항 명세서 assertion·provenance·content에 존재해야 하며, 동일 문자열의 다른 source path는 별도로 판정한다.
8. blocker가 없으면 run을 `validated`로 전환한다.
9. 사용자가 export를 요청하면 검증된 draft만 DOCX exporter로 전달한다.
10. DOCX 필수 절, 면책문구, 구조 임베딩과 외부 relationship 부재를 검사한다.
11. artifact SHA-256, 로컬 경로와 상태를 저장하고 다운로드를 제공한다.

Mock은 새로운 과학적 사실을 흉내 내는 구현이 아니다. 입력을 보수적인 특허 문서 구조로 배열하는 결정론적 template provider다.

## 7. Domain 모델

### 7.1 Enum과 상태

```text
Jurisdiction: KR
DocumentLanguage: ko
Strategy: registrability_first
ProviderKind: mock

ProvenanceStatus (근거 축):
  source_grounded
  user_confirmed
  model_suggested
  missing_input
  needs_review

Disposition (처리 축):
  user_confirmation_required
  generation_blocked

CaseStatus:
  draft
  ready

RunStatus:
  pending
  generated
  validation_failed
  validated
  export_failed
  exported
```

`ProvenanceStatus`와 `Disposition`은 서로 대체하지 않는 두 축으로 API, DB와 UI schema에 별도 필드로 저장한다. `source_grounded`는 검증 가능한 source record가 있을 때만 사용한다. 사용자가 입력한 특허번호는 자동으로 source-grounded가 되지 않고 `user_confirmed`로 남는다.

### 7.2 Entity

| Entity | 핵심 필드 | 불변식 |
|---|---|---|
| `InventionCase` | UUID, title, jurisdiction=`KR`, language=`ko`, strategy, version, status, timestamps | 관할·언어·전략은 MVP enum 밖 값을 허용하지 않음 |
| `InputSnapshot` | case ID, schema version, immutable input JSON, created time | 생성 이후 수정하지 않음 |
| `StructureRecord` | source field, original SMILES, canonical SMILES, validation state, image path/hash, support references, 발명 유형에서 파생한 역할 | 사용자 source와 RDKit 성공 없이는 valid가 아님. `/representative_smiles`의 `claim_limitation` 역할은 독립항 1에 정확히 한 번 연결한다. `specification_only` 역할은 exact current source가 비청구항 명세서에, 구조 이미지가 DOCX에 존재하되 같은 source path의 claim graph 연결이 없어야 함 |
| `GenerationRun` | snapshot ID, provider=`mock`, provider version, draft template version, claim template version, output schema version, status, error code | exact v1/v2 manifest만 허용, 신규 insert는 v2 전용, provider와 네 version field는 생성 후 불변, validated 전 export 금지 |
| `DraftBlock` | section type, sequence, content, provenance, source references | 필수 절은 정확히 한 번 존재 |
| `ClaimDraft` | number, kind, parent number, text, limitations, support graph, provenance, disposition | 종속항 parent는 앞선 유효 청구항, 각 핵심 한정의 support가 동일 사건 immutable input/source까지 전이적으로 도달 |
| `TechnicalAssertion` | assertion text/span, assertion kind, provenance, source references | 메커니즘·성능·인과·법률 사실은 사용자 입력 또는 검증 source 없이는 허용하지 않음 |
| `PriorArtStatus` | status=`not_searched`, notice text | MVP에서 항상 not_searched이며 UI·DOCX 고지 필수 |
| `ValidationFinding` | rule ID, severity, field path, code, safe message | Critical/High blocker가 있으면 run validated 불가 |
| `DocumentArtifact` | run ID, type=`docx`, local path, SHA-256, status | package 검사 성공 전 completed 불가 |
| `AuditEvent` | event type, opaque IDs, request ID, outcome, timestamp | 사건 payload 저장 금지 |

### 7.3 Draft block 순서

1. `invention_title`
2. `technical_field`
3. `background`
4. `problem`
5. `solution`
6. `effects`
7. `examples`
8. `claims`

DOCX에서는 법률 검토 전 초안 경고를 이 순서보다 먼저 표시한다.

## 8. API 계약 초안

| Method | Path | 목적 |
|---|---|---|
| GET | `/api/v1/health` | process liveness |
| GET | `/api/v1/runtime` | mock provider, jurisdiction, language, prior-art not-searched와 application-level 외부 연결 차단 상태 |
| POST | `/api/v1/cases` | 사건 생성과 최초 입력 저장 |
| GET | `/api/v1/cases` | 로컬 사건 metadata 목록 |
| GET | `/api/v1/cases/{case_id}` | 단계형 폼 재개용 사건 조회 |
| PATCH | `/api/v1/cases/{case_id}` | 사건 입력 갱신과 version 증가 |
| POST | `/api/v1/cases/{case_id}/generations` | snapshot과 mock generation·claim 검증을 동기식 로컬 실행 |
| GET | `/api/v1/generations/{run_id}` | immutable snapshot에서 결정론적으로 재구성한 draft와 run 상태 조회 |
| POST | `/api/v1/generations/{run_id}/artifacts/docx` | 검증된 run의 DOCX 생성 |
| GET | `/api/v1/artifacts/{artifact_id}/docx` | hash가 일치하는 UUID 로컬 artifact 다운로드 |

제외 endpoint:

- 로그인·사용자·권한
- 파일 업로드
- 외부 AI·검색 proxy
- 자동 제출
- 사건 삭제와 DB reset

입력 오류는 `422`, 상태 충돌은 `409`, 존재하지 않는 ID는 `404`, blocker가 있는 export는 안전한 domain 오류로 응답한다. 내부 예외 상세와 사건 내용을 응답에 포함하지 않는다.

## 9. Mock provider 계약

`ModelProvider.generate(snapshot)`은 구조화 schema를 반환한다.

- 입력 문자열을 그대로 또는 보수적으로 문장화한다.
- 입력에 없는 특허번호, 문헌, 구조, 합성 단계, 수치, 단위와 결과를 추가하지 않는다.
- 배경기술 검색을 수행했다고 표현하지 않는다.
- 빈 필드는 `[입력 필요]`와 `missing_input`으로 남긴다.
- `model_suggested`는 문서 연결·형식화 allowlist에만 사용하며 기술 메커니즘·정성 성능·인과·법률 판단을 새로 만들지 않는다.
- 청구항은 입력의 solution·feature를 벗어나지 않고 모든 limitation의 support graph를 동일 사건 immutable input까지 연결한다.
- `/representative_smiles` source path는 `new_compound`·`substituent_scope`에서만 독립항 한정으로 사용한다. `composition`·`performance_improvement`에서는 exact 입력·current source reference를 비청구항 명세서에, 구조 이미지를 DOCX에 보존하되 같은 source path의 claim graph에서 제외한다. 동일 문자열의 다른 source path는 별도 근거로 허용한다.
- 선행기술 조사 완료나 선행기술 부재를 표현하지 않고 `not_searched` 고지를 반환한다.
- output schema와 template version을 기록한다.
- 동일 snapshot과 version은 동일한 결과를 만든다.

## 10. 결정론적 validator

최소 rule set:

- `AF-001`~`AF-009`: `docs/SECURITY.md` anti-fabrication 규칙
- `VAL-001`: 필수 draft block 존재·순서
- `VAL-002`: provenance enum과 source reference 유효성
- `VAL-003`: claim 번호 연속성과 dependency
- `VAL-004`: claim limitation support graph의 input/source 도달성, cycle·dangling·wrong-case 부재
- `VAL-005`: structure source·RDKit validation·canonical 중복과 발명 유형별 역할. `/representative_smiles`의 `claim_limitation`은 독립항 1의 exact 1회 link, `specification_only`는 exact current specification support와 같은 source path의 명시적 no-claim-reference 관계
- `VAL-006`: section·claim·structure 참조 번호 일관성
- `VAL-007`: 사용자 전략·관할·언어 일관성
- `VAL-008`: 법률 검토 전 초안 warning 존재
- `VAL-009`: 사용자 성능값 source와 단위 일관성
- `VAL-010`: 비교 조건이 없을 때 우월성 표현 부재
- `VAL-011`: substantive technical assertion source binding과 mock allowlist
- `VAL-012`: `prior_art_status=not_searched`와 필수 고지

## 11. DOCX 계약

절 순서:

1. 법률 검토 전 초안 경고
2. 발명의 명칭
3. 기술분야
4. 배경기술
5. 해결과제
6. 해결수단
7. 효과
8. 실시예 초안
9. 청구항 초안

누락 사실은 `[입력 필요]`로 표시한다. 법률 경고 직후 “외부 선행기술 조사 미수행·사용자 입력 기반” 고지를 표시한다. DOCX는 validated draft의 직렬화 결과이며 export 중 내용을 새로 생성하지 않는다. 사용자 구조 이미지는 `word/media/`에 포함하고 외부 image relationship을 만들지 않는다. `specification_only`의 exact 입력은 해결수단에, 구조 이미지는 DOCX에 포함하지만 `/representative_smiles` role/reference는 청구항 근거 골격에 포함하지 않는다. 동일 문자열의 다른 source path는 별도로 판정한다.

artifact filename은 서버 생성 UUID를 사용한다. 임시·최종 경로는 `resolve()` 후 승인 root 안에 있는지 검사하고 reparse point를 거부한다. 같은 root에서 임시 파일을 검증한 뒤 기존 대상을 덮어쓰지 않는 atomic hard-link publish로 final 상태를 만들고 임시 이름을 제거한다.

## 12. 데이터와 migration

- SQLite 기본 경로는 repository Git 제외 영역 안에서 설정으로 주입한다.
- schema 변경은 Alembic의 forward-only 비파괴 migration으로 수행한다.
- migration은 테이블 생성, nullable column 추가와 index 추가처럼 기존 데이터를 보존하는 범위로 제한한다.
- drop, truncate, reset, 데이터 재작성은 승인 게이트다.
- SQLite application-level encryption은 MVP에서 보장하지 않는다.
- 생성 DOCX와 구조 PNG는 DB blob이 아닌 통제된 로컬 경로에 저장하고 hash·metadata만 DB에 기록한다.
- draft JSON은 별도 중복 저장하지 않고 immutable input snapshot, run ID와 저장된 provider kind/version·draft template·claim template·output schema의 exact manifest에서 결정론적으로 재구성한다. Manifest와 실제 provider·claim·exporter profile이 하나라도 다르면 재구성하지 않는다.

## 13. Error와 재시도

- domain 오류는 안정된 오류 코드와 사용자 안전 메시지로 변환한다.
- 입력 오류와 validation blocker는 자동 재시도하지 않는다.
- mock provider는 결정론적이므로 동일 입력 자동 재시도는 하지 않는다.
- DOCX와 일시적 파일 I/O는 원인 확인 후 최대 한 번 재시도할 수 있다.
- 실패한 run을 성공 상태로 덮어쓰지 않고 오류 상태와 완료된 snapshot을 보존한다.

## 14. Dependency 역할

| Dependency | 역할 | MVP 활성 여부 |
|---|---|---|
| FastAPI, Uvicorn, Pydantic, pydantic-settings | HTTP, schema, 설정 | 활성 |
| SQLAlchemy, Alembic | SQLite persistence와 migration | 활성 |
| React, react-dom, TypeScript, Vite | SPA | 활성 |
| ketcher-core, ketcher-react, ketcher-standalone | 구조 입력 UI와 browser-local struct service | 활성 |
| RDKit, Pillow | structure parsing과 PNG | 활성 |
| python-docx, defusedxml | DOCX 생성과 안전한 XML 검사 | 활성 |
| openai, httpx | 후속 승인 provider 후보 | 설치 허용이나 runtime 비활성 |

`openai`와 `httpx`는 승인 상한이지만 mock-only MVP runtime에는 설치하지 않는다. 실제 provider 승인을 받기 전 production dependency graph와 backend import graph에서 제외한다.

## 15. Outbound network guard

- startup은 `PATENTPILOT_AI_PROVIDER=mock`, `PATENTPILOT_EXTERNAL_AI_ENABLED=false`, `PATENTPILOT_OUTBOUND_NETWORK_ENABLED=false`를 불변식으로 검사한다.
- application-level guard는 backend의 socket connect와 DNS lookup 대상이 loopback인지 검사하고 그 밖의 목적지는 안전 오류로 거부한다.
- production code audit는 외부 provider, search와 HTTP client adapter import가 없음을 확인한다.
- frontend CSP와 request audit는 same-origin 및 승인된 loopback dev origin 외 destination을 거부한다.
- 이 guard는 Windows 방화벽이나 OS process sandbox를 대체하지 않는다.

## 16. 명시적 한계

- RDKit parsing은 합성 가능성, 안정성, OLED 성능 또는 특허 지원을 증명하지 않는다.
- mock provider는 선행기술 조사나 기술적 진실을 제공하지 않는다.
- MVP는 신규 화합물 생성, Markush 해석, 자동 선행기술 조사와 등록 가능성 판단을 하지 않는다.
- SQLite와 DOCX는 앱 수준 암호화를 보장하지 않는다.
- 로그인 없음은 loopback 단일 사용자에서만 허용된다.
- 출력은 출원 완료본이나 법률 의견이 아니다.
- MVP는 application-level 외부 연결 guard를 제공하지만 OS 수준 완전 네트워크 격리를 보장하지 않는다.

## 17. 변경 시 승인 게이트

다음 변경은 구현을 중단하고 승인을 요청한다.

- 외부 provider·search·network adapter 활성화
- 인증·권한, 파일 업로드 또는 다중 사용자 추가
- LAN·cloud 배포 또는 remote storage
- 신규 production dependency 또는 major upgrade
- SQLite 외 저장소 또는 application encryption 도입
- 자유형 agent framework, queue 또는 worker 도입
- 파괴적 migration 또는 자동 삭제
- 자동 구조 생성·열거와 법률적 claim 해석 확대
- 승인된 `ketcher-standalone` 외 다른 Ketcher struct service production dependency 추가

## 18. 변경 이력

| 날짜 | 변경 | 작성자 |
|---|---|---|
| 2026-07-12 | mock-only local modular monolith 설계 최초 작성 | Codex |
| 2026-07-14 | DEC-027의 발명 유형별 `claim_limitation`·`specification_only` 구조 역할과 검증 불변식 반영 | Codex |
| 2026-07-14 | DEC-028의 exact generation manifest, v1/v2 profile registry와 unsafe legacy fail-closed 반영 | Codex |
