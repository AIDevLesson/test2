# PatentPilot 로컬 MVP 테스트 계획

- 문서 상태: Active
- 최초 작성일: 2026-07-12
- 최종 수정일: 2026-07-14
- 관련 결정: DEC-001~DEC-028
- 관련 승인 게이트: APG-003 (Accepted — Option 1)
- 관련 아키텍처: ARCH-001~ARCH-013
- 보안 기준: SEC-001~SEC-033, AF-001~AF-009

## 1. 목적

이 계획은 대한민국용 한국어 로컬 MVP가 사용자 입력을 근거로 안전한 검토 전 초안을 만들고, 입력되지 않은 구조·특허·수치·실험 사실을 생성하지 않으며, 검증된 사용자 구조를 포함한 DOCX를 외부 전송 없이 생성하는지 입증한다.

테스트의 목적은 제품이 법률적으로 완전하거나 화학적으로 합성 가능함을 증명하는 것이 아니다. 자동 검증의 범위와 한계를 사실대로 확인한다.

## 2. 품질 게이트

각 TASK 완료 전 적용 가능한 검사를 좁은 범위부터 실행한다.

1. 변경 단위 테스트
2. 관련 component·integration 테스트
3. 관련 core-flow E2E 테스트
4. format
5. lint
6. type check
7. production build
8. 조건부 보안·접근성·반응형·DOCX 시각 검사

검사를 실행하지 못하면 통과로 기록하지 않고 이유와 위험을 `docs/PROGRESS.md`와 TASK 파일에 기록한다. 핵심 domain logic의 line·branch coverage 목표는 각각 80% 이상이다. coverage 수치만 높이기 위한 저가치 테스트는 작성하지 않는다.

## 3. 테스트 계층과 도구

| 계층 | 대상 | 계획 도구 | 실행 위치 |
|---|---|---|---|
| Python unit | domain, validator, provider contract, chemistry wrapper | pytest, pytest-cov | backend |
| Python integration | FastAPI, SQLAlchemy, Alembic, DOCX | pytest, FastAPI test client | backend |
| TypeScript unit | form state, API types, formatting helpers | Vitest | frontend |
| React component | wizard, error, warning, provenance UI | Testing Library | frontend |
| E2E | browser core flow, blocker, performance update, download | Playwright | local built app |
| Static | Python·TypeScript format, lint, type | Ruff, mypy, ESLint, TypeScript | 전체 |
| Security | egress, header, storage, secret, artifact relationship | pytest, Playwright, repository scripts | 전체 |
| Artifact | DOCX reopen, ZIP, XML relationship, image decode, optional render | python-docx, zipfile, defusedxml, Pillow | backend |

위 도구는 development dependency로만 추가한다. 정확 버전과 package script는 G1 scaffold에서 호환성을 확인한 뒤 lock한다.

## 4. 테스트 데이터 정책

- 실제 미공개 발명정보를 fixture, snapshot, screenshot, log 또는 DOCX에 사용하지 않는다.
- 합성 테스트 사건은 `SYNTH-CASE-*` ID로 표시한다.
- 구조 테스트에는 공개적으로 알려진 단순 SMILES 또는 명시적으로 만든 synthetic string만 사용한다.
- 특허번호 패턴 검사는 존재 여부를 주장하지 않는 명백한 가상 값과 사용자 입력 echo로 구분한다.
- 성능 테스트 값은 합성 데이터임을 fixture 이름과 설명에 명시한다.
- snapshot에 사건 전문을 남겨야 하는 경우 synthetic fixture만 허용한다.
- E2E 산출 DOCX와 DB는 Git 제외 임시 경로에 생성하고 테스트 종료 후 안전한 임시 디렉터리 정리만 수행한다.

## 5. 핵심 테스트 목록

### 5.1 입력과 provenance

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| UT-INPUT-001 | 필수 입력, 선택 입력, 길이 제한과 누락 상태 | FR-001~FR-006, EX-001, U-002, U-003 |
| UT-INPUT-002 | 관할=`KR`, 언어=`ko`, 전략=`registrability_first` 외 값 거부 | FR-004, FR-005, FR-104, DEC-001, DEC-002 |
| UT-INPUT-003 | 저장 한도와 generation·claim assertion 한도를 분리하고, 단일 section·성능 block의 총 50 assertion 허용/51 assertion 차단 경계를 실제 원인 field에 귀속 | FR-105, FR-701~FR-703, NFR-007, DEC-024 |
| UT-PROV-001 | 사용자 입력은 `user_confirmed`, template 문구는 `model_suggested`, 누락은 `missing_input` | DEC-016, NFR-012 |
| UT-PROV-002 | 사용자 입력 특허번호가 `source_grounded`로 자동 승격되지 않음 | FR-204, SC-005 |
| UT-PROV-003 | JSON decoding 후 정규화하지 않은 Unicode code-point exact 원문과 NFKC 동치 변형을 구분하고 exact source만 support로 인정 | NFR-001, NFR-012, DEC-016, DEC-026 |
| UT-PERF-001 | 성능값 부재 시 출력에 실제 수치 없음 | FR-006, FR-504, EX-006, SC-004, AC-012 |
| UT-PERF-002 | 사용자 실제값 입력 후 관련 효과·실시예만 재생성되고 source reference 유지 | FR-007, FR-505, FR-507, SC-011, AC-013 |
| UT-PERF-003 | 충돌하는 단위·조건 입력 시 generation/export 차단 | EX-008, AC-013 |
| UT-PERF-004 | CIE x/y 입력 순서와 무관하게 의미상 x→y 출력·row provenance를 유지 | FR-504, NFR-002, NFR-012 |

### 5.2 구조

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| UT-STRUCT-001 | 유효 SMILES parsing과 canonical SMILES 생성 | FR-001, FR-402, DEC-020 |
| UT-STRUCT-002 | 무효·모호·과대 SMILES 실패 시 추정·자동 수정 없음 | EX-001, EX-002, SEC-019, SEC-021 |
| UT-STRUCT-003 | canonical 중복 검출과 구조 ID 일관성 | FR-405, SC-007, AC-010 |
| UT-STRUCT-004 | PNG가 디코딩 가능하고 사용자 source·hash와 연결 | FR-406~FR-408, SC-002 |
| UT-STRUCT-005 | RDKit 성공 결과를 합성 가능·성능·특허 지원으로 표현하지 않음 | DEC-020, SEC-022 |
| UT-STRUCT-006 | 발명 유형에서 파생한 구조 역할을 검증한다. `/representative_smiles`의 `claim_limitation` 역할은 독립항 1의 유효 support graph를 통해 입력까지 도달한다. `specification_only` 역할은 exact current source가 비청구항 명세서에 있고 claim limitation support/provenance, claim·claim-block provenance와 claim assertion reference가 0이며, 동일 문자열의 다른 source path는 별도로 허용한다 | FR-408, SC-002, AC-009, DEC-027 |
| ST-STRUCT-001 | 신규 구조 자동 생성·치환 조합 열거 경로 부재 | FR-401 후속 범위, DEC-015 |

### 5.3 Mock generation과 anti-fabrication

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| CT-MOCK-001 | 동일 snapshot과 template version의 결과가 동일 | ARCH-005, NFR-002 |
| CT-MOCK-002 | 정확히 승인된 7개 명세서 절과 청구항 block을 schema로 반환 | DEC-003, DEC-004, FR-301, FR-302 |
| CT-MOCK-003 | 생성 필수 입력을 갖춘 snapshot에서 누락된 선택 입력은 `[입력 필요]`와 `missing_input`으로 남김. 완전 빈 사건은 DEC-024에 따라 생성 전에 차단 | FR-105, FR-703, DEC-024 |
| CT-MOCK-004 | 각 절의 versioned label, exact user clause와 field별 provenance가 일치 | FR-101~FR-105, DEC-016, DEC-026 |
| CT-MOCK-005 | 기대 효과·실제 측정값·실제 수행 절차를 분리하고 계획·추정 합성 절차는 차단 | FR-501, FR-504, DEC-015, DEC-019, DEC-026 |
| CT-MOCK-006 | 능동·수동 미래 합성, 완료 결과, 법률 결론 동의어를 차단하고 중립 검토 문구는 허용 | FR-105, NFR-001, DEC-014, DEC-015, DEC-026 |
| UT-AF-001 | 사용자 입력에 없는 특허번호 패턴 차단 | FR-204, NFR-001, SC-005, AF-001 |
| UT-AF-002 | source reference 없는 효율·전압·색좌표·수명·수율·분석값 차단 | FR-504, SC-004, AF-002 |
| UT-AF-003 | 수행 근거 없는 실시·측정·입증 단정 차단 | DEC-015, AF-003 |
| UT-AF-004 | 검색하지 않은 배경을 선행기술 없음 또는 확인 완료로 표현하면 차단 | FR-206, EX-009, AF-004 |
| UT-AF-005 | schema-invalid mock 출력은 임의 보정 없이 실패 | EX-013, FR-704, AC-017 |
| UT-AF-006 | source 없는 메커니즘·정성 성능·인과·법률 주장을 차단하고 mock 문구가 형식화 allowlist 안에 있음 | FR-105, FR-205, NFR-001, AF-009 |
| UT-AF-007 | 불확실한 기대 효과는 exact source로 보존하되 불확실한 계획은 수행 사실 support로 사용할 수 없음 | DEC-015, DEC-019, AF-003, AF-009 |
| UT-AF-008 | multi-clause kind 분류와 중립 신규성 문구의 법률 결론 오탐 방지, 실제 법률 결론 차단 | DEC-014, DEC-015, AF-009 |
| UT-AF-009 | active future/modal procedure, 완료 결과 직접목적어형과 특허 적격·진보성·비자명 결론 변형 차단 | DEC-014, DEC-015, DEC-019, AF-003, AF-009 |
| CT-PRIOR-001 | UI·draft·DOCX model이 `prior_art_status=not_searched`와 사용자 입력 기반 고지를 항상 포함 | FR-206, EX-009 적용 경계, PDEC-003 |

### 5.4 청구항과 support

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| UT-CLAIM-001 | 독립항·종속항 번호와 parent 관계 | FR-303, FR-305, SC-003 |
| UT-CLAIM-002 | 모든 실질 한정의 support graph가 동일 사건 immutable input 또는 검증 source까지 도달 | FR-303, FR-304, AC-007, AF-006 |
| UT-CLAIM-003 | 입력 범위 밖 limitation을 추가하면 export blocker | FR-105, FR-304, FR-703 |
| UT-CLAIM-004 | 등록 가능성 우선 metadata가 전체 draft·claim에 일치 | FR-103, FR-104, FR-306, SC-008, AC-004 |
| UT-CLAIM-005 | 존재하지 않는 앞선 항 참조와 순환 dependency 차단 | FR-305, AC-016 |
| UT-CLAIM-006 | support graph의 cycle, dangling, wrong-case와 model-suggested-only leaf 차단 | FR-303, FR-305, NFR-012, SEC-024 |
| UT-CLAIM-007 | claim text·block content·claim/block provenance와 비청구항 명세서 support를 exact 비교 | FR-303~FR-305, NFR-001, NFR-012, DEC-026 |
| UT-CLAIM-008 | 4개 발명 유형 label과 정규화 중복 차단, 필수 구조 유형의 `/representative_smiles` 독립항 1회 배치, 선택 구조 유형의 same-source claim limitation·claim/claim-block provenance·assertion 제외와 위조 배치·명세서 누락 bundle 차단 | FR-102, FR-303~FR-305, DEC-024, DEC-027, APG-003 |
| UT-CLAIM-009 | claim 산출을 법률 문장화 전 근거 골격으로 표시하고 출원용 청구항 문장 오인을 방지 | FR-303~FR-306, NFR-003, DEC-014, DEC-026 |

### 5.5 저장과 API

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| IT-DB-001 | 최초 Alembic migration이 빈 SQLite에 비파괴적으로 적용 | ARCH-003, DEC-009 |
| IT-DB-002 | case → snapshot → run → findings → artifact 관계와 transaction rollback | NFR-002, NFR-012 |
| IT-DB-003 | input snapshot immutable, case update version 증가 | ARCH-009, FR-507 |
| IT-DB-004 | 기존 generation row를 v1 version manifest로 비파괴 backfill하면서 case·snapshot·finding·artifact의 모든 기존 열·PK/FK·timestamp·payload/hash를 보존하고, 신규 insert는 canonical v2만 허용하며 provider/version update를 차단 | NFR-002, NFR-012, DEC-028, ARCH-005, ARCH-013 |
| IT-GEN-001 | v1 historical transform과 v2 current transform을 exact profile로 resolve하고, component cross-wire·unknown·mixed manifest 및 현재 명세서 support·anti-fabrication·DEC-027 불일치 v1을 artifact·상태 변경 없이 fail-closed | NFR-002, NFR-007, NFR-012, DEC-016, DEC-027, DEC-028, ARCH-013 |
| IT-API-001 | health/runtime에 mock·KR·ko·prior-art not-searched·external disabled 표시 | DEC-001, DEC-002, DEC-007, PDEC-003 |
| IT-API-002 | CRUD와 generation 상태 전이의 정상·409·404·422 응답 | FR-701~FR-704 |
| IT-API-003 | API 오류에 사건 본문·경로·stack trace 없음 | NFR-008, SEC-018 |
| IT-API-004 | Host·Origin·CORS와 no-store 보안 헤더 | SEC-001~SEC-004 |
| IT-API-005 | 조성물·성능 개선의 검증된 선택 SMILES 사건이 ready·validated generation·DOCX export를 완료하고, 명세서에는 구조가 있으나 claim에는 `representative_smiles` role/reference가 없음. 동일 문자열의 별도 `solution` support는 허용 | FR-701~FR-703, DEC-024, DEC-027, APG-003 |
| IT-API-006 | claim·assertion capacity 초과를 field-level High finding, HTTP 409, run 0건으로 차단하고 최대 허용 성능 block은 validated generation까지 완료 | FR-105, FR-701~FR-703, NFR-007 |

### 5.6 단계형 UI

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| CT-FORM-001 | 한국어 label, help, validation message와 단계 진행 | DEC-002, DEC-005, NFR-005, NFR-006 |
| CT-FORM-002 | 템플릿·업로드 없이 사건 시작 가능 | FR-008, AC-001 |
| CT-FORM-003 | Ketcher와 SMILES fallback 값이 서버 schema에 일관되게 전달 | FR-001, DEC-020 |
| CT-FORM-004 | 모든 입력의 visible label, 생성 필수·유형별 필수·선택 구분, 목적·작성법·예시와 대표 구조의 claim 배치가 `aria-describedby`로 연결되고 예시는 값으로 주입되지 않음 | DEC-005, DEC-024, DEC-025, DEC-027, NFR-005, NFR-006 |
| CT-FORM-005 | 발명 특징의 공백·줄바꿈 보존, dirty 사건 전환 확인, 저장 중 편집 잠금으로 입력 유실 방지 | DEC-025, NFR-006, NFR-007 |
| CT-FORM-006 | 실제 수행 합성정보·예상 효과·확인 성능을 구분하고 숫자 inline 검증, 한국어 지표·시료·조건 검토를 제공 | FR-504, FR-505, FR-507, DEC-015, DEC-019, DEC-025 |
| CT-FORM-007 | 전체 입력 요약, 필수 완성도, field별 backend blocker와 비차단 red-team 품질 위험이 수정 단계로 연결 | FR-105, FR-703, DEC-016, DEC-024, DEC-025 |
| CT-REVIEW-001 | 각 block provenance, blocker, needs_review와 경고 표시 | DEC-014, DEC-016 |
| QA-UX-001 | active step focus·`aria-current`·focus-visible·keyboard와 320px/desktop responsive layout | NFR-005, NFR-006, DEC-025 |
| ST-UI-001 | 로그인, 업로드, US 선택, 자동 제출 UI 부재 | DEC-001, DEC-006, DEC-010, FR-705 |
| ST-UI-002 | 사건 본문이 브라우저 영구 storage·URL·console에 없음 | SEC-012 |

### 5.7 DOCX

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| IT-DOCX-001 | python-docx로 재개방 가능하고 경고·필수 절·청구항 존재 | FR-601~FR-603, NFR-004, AC-014, AC-015 |
| IT-DOCX-002 | ZIP 내부 `word/media`에 구조 이미지 존재하고 Pillow로 decode 가능 | FR-604, SC-006 |
| IT-DOCX-003 | external image·hyperlink relationship 부재 | SEC-027, SEC-028 |
| IT-DOCX-004 | 절·claim·구조 번호 불일치 시 export 차단 | FR-605, SC-007, AC-016 |
| IT-DOCX-005 | 생성·임베딩·package 검사 실패 시 completed artifact 없음 | EX-015, SEC-029 |
| IT-DOCX-006 | UUID filename, output root containment, reparse-point 거부, atomic finalize와 안전한 download header | SEC-032 |
| IT-DOCX-007 | 외부 선행기술 조사 미수행·사용자 입력 기반 고지 존재 | FR-206, CT-PRIOR-001 |
| IT-DOCX-008 | structured label과 exact 사용자 입력이 validated draft와 DOCX에서 동일하게 유지된다. 선택 구조의 exact 값과 current source는 비청구항 명세서에, 이미지는 DOCX embedded media에 존재한다. `/representative_smiles` role/reference는 claim limitation support/provenance, claim·claim-block provenance와 claim assertion에서 제외하고 동일 문자열의 다른 source path는 허용한다 | FR-301~FR-305, FR-402, FR-408, FR-601~FR-604, NFR-012, DEC-026, DEC-027 |
| IT-DOCX-009 | DOCX exporter profile이 저장 manifest와 일치하고, 기존 completed artifact도 반환·download 전 pinned profile과 현재 safety를 통과해야 한다. unsafe v1·unknown·mixed는 파일·SHA·metadata를 보존한 채 접근·재수출을 차단 | NFR-002, NFR-012, DEC-027, DEC-028, ARCH-013, IT-GEN-001 |
| IT-DOCX-010 | claim section을 법률 문장화 전 근거 골격으로 명시하고 출원용 청구항 문장이 아님을 고지 | FR-603, NFR-003, DEC-014, DEC-026 |
| QA-DOCX-001 | 렌더링된 페이지에서 한글·구조·줄바꿈 시각 확인 | NFR-004, AC-014, AC-015 |
| QA-DOCX-002 | Microsoft Word가 설치된 검증 환경에서 COM open·repaginate·close smoke | FR-601, NFR-004 |

### 5.8 보안과 범위 부재

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| ST-EGRESS-001 | backend socket connect·DNS global deny guard와 frontend destination audit 아래 core flow 외부 요청 0건 | FR-706, NFR-009, AC-020, AC-021 |
| ST-EGRESS-002 | production backend import graph에 외부 provider·search·HTTP client runtime adapter 없음 | DEC-007, DEC-008, SEC-008 |
| ST-CONFIG-001 | `PATENTPILOT_AI_PROVIDER!=mock` 또는 두 external/outbound flag가 true이면 시작 실패 | DEC-007, SEC-006 |
| ST-LOG-001 | 로그에 입력 본문, SMILES, 수치, prompt, output, secret 없음 | NFR-008, SEC-012 |
| ST-GIT-001 | `.env`, DB, DOCX, artifact, key와 실제 사건 fixture 추적 0건 | `AGENTS.md` §13, SEC-011~SEC-017 |
| ST-SCOPE-001 | 업로드·인증·US 문서·외부 search/AI·자동 제출 endpoint 부재 | DEC-001, DEC-006~DEC-010, FR-705 |
| ST-DEP-001 | production dependency가 승인 목록을 벗어나지 않음 | DEC-013, DEC-022, DEC-023 |

### 5.9 Repository audit

| ID | 검증 | 주요 요구사항 |
|---|---|---|
| AUDIT-REQ-001 | PRD 167개 ID 분류 union·중복·누락과 active requirement test mapping | U-040, NFR-012 |
| AUDIT-DEC-001 | 승인 결정과 runtime/UI/DOCX 설정·범위 일치 | U-023~U-026, U-029, U-036~U-038, U-040, U-041 |
| AUDIT-SCOPE-001 | Deferred 기능과 자동 제출·외부 전송·인증·업로드의 UI/API/runtime 부재 | FR-010, FR-705, EX-018, AC-019 |
| AUDIT-DOC-001 | 필수 문서, verified PowerShell 명령, progress·task·commit evidence | NFR-010, NFR-011, U-035, U-037 |
| AUDIT-DEP-001 | lockfile production dependency가 승인 목록과 후속 승인 DEC-023을 준수 | DEC-013, DEC-022, DEC-023 |

### 5.10 E2E

| ID | 흐름 | 성공 조건 |
|---|---|---|
| E2E-CORE-001 | synthetic SMILES와 발명정보 입력 → 저장 → mock 생성 → 검증 → DOCX 다운로드 | 한국어 7개 절·청구항·구조·경고가 포함되고 외부 요청 없음 |
| E2E-BLOCK-001 | 무효 SMILES 또는 미지원 청구항 입력 → 생성·export | blocker가 표시되고 DOCX 완료 artifact가 없음 |
| E2E-PERF-001 | 성능값 없는 초안 → synthetic 실제값 추가 → 재생성 | 최초 출력에 수치가 없고 두 번째 출력에 입력값만 반영 |
| E2E-RESUME-001 | 사건 저장 → 페이지 재로딩 → 로컬 사건 재개 | DB 저장 값과 provenance 유지, browser storage 미사용 |
| E2E-WARNING-001 | draft review와 DOCX 첫 페이지 확인 | 법률·특허 전문가 검토 전 초안 경고 표시 |
| E2E-STRUCT-001 | 조성물·성능 개선의 선택 SMILES 저장 → 검증 → 생성 → DOCX 다운로드 (`NFR-012`) | 명세서에는 exact current source, embedded media에는 구조가 있고 claim에는 `representative_smiles` role/reference가 없으며 외부 요청 없음 |

## 6. 접근성·반응형

| ID | 검사 |
|---|---|
| QA-A11Y-001 | 모든 입력에 label·description·error 연결 |
| QA-A11Y-002 | 키보드만으로 단계 이동·오류 확인·생성·다운로드 가능 |
| QA-A11Y-003 | focus indicator, heading 순서, landmark, 상태 announcement |
| QA-A11Y-004 | 자동 axe 검사에서 Critical·Serious 0건 |
| QA-RESP-001 | desktop, tablet, mobile viewport에서 가로 overflow 없이 core flow 사용 |
| QA-RESP-002 | Ketcher를 사용할 수 없는 좁은 화면에서 SMILES fallback 제공 |

## 7. 요구사항 추적 규칙

- `docs/IMPLEMENTATION_PLAN.md`가 모든 PRD ID를 `Included`, `Partial`, `Deferred` 중 하나로 분류한다.
- Included·Partial의 MVP 적용 부분은 최소 하나의 테스트 ID와 연결한다.
- Deferred는 승인된 범위 근거와 재개 조건을 기록한다.
- 금지 요구사항은 기능 미구현이 아니라 endpoint·UI·network 동작의 부재를 테스트한다.
- TASK 완료 시 구현 파일, test ID, 명령과 결과를 해당 TASK와 `docs/PROGRESS.md`에 기록한다.

### 7.1 Active requirement-to-test matrix

다음 표는 Included 87개와 Partial 45개의 MVP 적용 부분을 최소 하나의 test ID에 직접 연결한다. `FR-507`과 `AC-013`은 실험예·비교예 전체가 아닌 효과·실시예 초안 반영 부분만 검증한다.

| Active requirement IDs | Test evidence |
|---|---|
| `P-01` | CT-MOCK-002, CT-MOCK-004~005, E2E-CORE-001 |
| `P-02`~`P-05` | UT-CLAIM-001~009, E2E-CORE-001 |
| `P-06` | UT-PERF-001~004, E2E-PERF-001 |
| `P-07` | IT-DOCX-001~010, QA-DOCX-001~002 |
| `P-08` | E2E-BLOCK-001, ST-SCOPE-001 |
| `FR-001`~`FR-003` | UT-INPUT-001, UT-STRUCT-001~006, CT-MOCK-002 |
| `FR-004`~`FR-008` | UT-INPUT-002, UT-PERF-001~003, CT-FORM-001~002, E2E-PERF-001 |
| `FR-010` | AUDIT-SCOPE-001, AUDIT-DEC-001 |
| `FR-101`~`FR-105` | UT-INPUT-003, CT-MOCK-001~006, UT-AF-001~009, UT-CLAIM-004, UT-CLAIM-007~009, IT-API-006 |
| `FR-204`~`FR-206` | UT-AF-001, UT-AF-004, UT-AF-006~009, CT-PRIOR-001, IT-DOCX-007 |
| `FR-301`~`FR-306` | CT-MOCK-002, CT-MOCK-004~006, UT-CLAIM-001~009, IT-DOCX-001, IT-DOCX-008, IT-DOCX-010 |
| `FR-402`~`FR-408` | UT-STRUCT-001~006, ST-STRUCT-001, UT-CLAIM-008, IT-API-005, IT-DOCX-002, IT-DOCX-008, E2E-STRUCT-001 |
| `FR-501`~`FR-505`, `FR-507` | UT-PERF-001~004, CT-MOCK-002~006, UT-AF-002~003, UT-AF-007~009, E2E-PERF-001 |
| `FR-601`~`FR-606` | IT-DOCX-001~010, QA-DOCX-001~002 |
| `FR-701`, `FR-702`~`FR-706` | UT-INPUT-003, IT-API-002, IT-API-005~006, E2E-BLOCK-001, ST-EGRESS-001~002, ST-SCOPE-001 |
| `NFR-001`~`NFR-003` | UT-PROV-003, UT-AF-001~009, UT-STRUCT-003, UT-CLAIM-001~009, IT-DB-002, IT-DOCX-010 |
| `NFR-004`~`NFR-006` | IT-DOCX-001~010, QA-DOCX-001~002, CT-FORM-001~003 |
| `NFR-007`~`NFR-009` | UT-INPUT-003, UT-CLAIM-004, IT-API-006, IT-GEN-001, IT-DOCX-009, ST-LOG-001, ST-EGRESS-001~002, ST-CONFIG-001 |
| `NFR-010`~`NFR-012` | AUDIT-DOC-001, IT-DB-002~004, UT-PROV-001~003, UT-PERF-004, UT-CLAIM-006~009, IT-GEN-001, IT-DOCX-008, E2E-STRUCT-001, AUDIT-REQ-001 |
| `EX-001`~`EX-003` | UT-STRUCT-001~006, E2E-BLOCK-001 |
| `EX-005`, `EX-006`, `EX-008` | UT-PERF-001~003, CT-MOCK-003, CT-MOCK-005, UT-AF-002~003, UT-AF-007 |
| `EX-013`~`EX-018` | UT-AF-005~008, CT-FORM-002, IT-DOCX-005~006, ST-EGRESS-001, ST-SCOPE-001 |
| `SC-001`~`SC-003` | UT-STRUCT-001~006, UT-CLAIM-001~009 |
| `SC-004`~`SC-006` | UT-AF-001~003, IT-DOCX-002~003 |
| `SC-007`~`SC-011` | IT-DOCX-004, UT-CLAIM-004, ST-EGRESS-001, CT-FORM-002, E2E-PERF-001 |
| `AC-001`~`AC-004` | CT-FORM-001~002, CT-MOCK-002, UT-CLAIM-004 |
| `AC-007`, `AC-009`~`AC-017` | UT-STRUCT-003~006, UT-PERF-001~004, UT-CLAIM-001~009, IT-DOCX-001~010, E2E-BLOCK-001 |
| `AC-018`~`AC-021` | E2E-CORE-001, E2E-WARNING-001, ST-EGRESS-001~002, ST-SCOPE-001 |
| `U-002`, `U-003`, `U-005`, `U-007` | UT-INPUT-001~002, CT-MOCK-003, UT-AF-002~003, AUDIT-DEC-001 |
| `U-011`~`U-013`, `U-015`, `U-016`, `U-019` | IT-DOCX-001~010, QA-DOCX-001~002, CT-PRIOR-001 |
| `U-023`~`U-027` | ST-CONFIG-001, ST-EGRESS-001~002, ST-GIT-001, AUDIT-DEC-001 |
| `U-029`, `U-034`~`U-038`, `U-040`, `U-041` | E2E-WARNING-001, AUDIT-REQ-001, AUDIT-DEC-001, AUDIT-DOC-001, AUDIT-DEP-001 |

G1 exit 전에 자동 verifier가 이 표의 ID 집합이 IMPLEMENTATION_PLAN의 Included·Partial 집합과 정확히 일치하는지 검사한다.

## 8. 실행 명령 계약

G1 scaffold에서 다음 목적의 PowerShell 호환 명령을 package script와 Python project 설정으로 제공한다. 명령은 실제 생성·검증 후 README에 기록한다.

- backend format·lint·type·unit·coverage
- frontend format·lint·type·unit
- integration·DOCX·security 테스트
- Playwright core E2E
- frontend production build
- 전체 품질 게이트

문서에 명령을 먼저 적고 검증된 것처럼 표시하지 않는다. 각 TASK에서 실제 명령과 exit code를 기록한다.

## 9. 실패와 재시도

- 실패한 assertion을 삭제·완화하거나 실제 의미를 바꿔 통과시키지 않는다.
- 동일 check는 새로운 증거가 있는 수정으로 최대 세 번 대응한다.
- 동일 근본 오류가 반복되거나 핵심 아키텍처 변경·미승인 dependency·실제 비밀·외부 전송이 필요하면 `BLOCKED`로 중단한다.
- flaky test는 무제한 재실행하지 않고 원인을 찾아 수정하거나 미실행 위험으로 기록한다.
- external provider가 없다는 이유로 mock 계약 테스트를 생략하지 않는다.

## 10. 완료 증거

MVP audit에는 다음 증거가 필요하다.

- requirement-to-task-to-test traceability 표
- format, lint, type, unit, integration, E2E와 production build 결과
- 핵심 domain coverage 80% 이상 결과
- mock-only no-key core flow
- DOCX reopen·media·relationship·텍스트 검증
- DOCX page render와 설치된 Microsoft Word COM open smoke. Word가 설치되지 않았다면 FR-601/NFR-004의 전체 검증은 미완료이며 사용자 승인 예외 없이는 G8을 통과하지 않는다.
- 보안·secret·dependency·external egress 감사
- 접근성·desktop/tablet/mobile 결과
- 실행하지 못한 실제 Microsoft Word 확인 등과 이유
- Critical·High finding 0건

## 11. 변경 이력

| 날짜 | 변경 | 작성자 |
|---|---|---|
| 2026-07-12 | 로컬 mock-only MVP 테스트 전략 최초 작성 | Codex |
| 2026-07-14 | M7 grounded draft·claim 회귀, APG-003 API 차단과 TASK-013 version replay 계약 추가 | Codex |
| 2026-07-14 | APG-003 승인 전 API 차단 이력과 선택지 1 승인 후 specification-only 생성·DOCX·E2E 계약을 구분 | Codex |
