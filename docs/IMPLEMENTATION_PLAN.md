# PatentPilot 로컬 MVP 구현 계획

- 문서 상태: Active
- 최초 작성일: 2026-07-12
- 최종 수정일: 2026-07-14
- 계획 범위: G1 PLAN부터 G9 COMPLETE 및 승인된 M7 post-MVP quality cycle
- 근거: `PRD.md` v0.5, `docs/DECISIONS.md`, `docs/SECURITY.md`, `docs/ARCHITECTURE.md`, `docs/TEST_PLAN.md`

## 1. 실행 원칙

- PRD는 제품 범위의 원본이며, 최신 사용자 승인에 따른 MVP 축소는 `docs/DECISIONS.md`에서만 기록한다.
- 한 번에 정확히 하나의 TASK만 `In Progress`로 둔다.
- 각 TASK는 구현 → 검증 → 리뷰 → Critical/High 수정 → 로컬 Conventional Commit의 한 사이클로 끝낸다.
- TASK 브랜치는 `codex/<task-id>-<slug>`를 사용하고 완료 커밋은 로컬 `main`에 fast-forward로 통합한다.
- approval gate나 Blocker가 없으면 다음 준비된 TASK로 자동 진행한다.
- 실제 비밀, 외부 AI·검색, 파일 업로드, 인증, 배포와 원격 push는 수행하지 않는다.

## 2. 전체 요구사항 분류

PRD의 stable ID 167개를 모두 분류했다.

| 분류 | 수 | 의미 |
|---|---:|---|
| Included | 87 | MVP에서 전체 의미를 구현하고 검증 |
| Partial | 45 | 사용자 승인 범위만 구현하고 나머지는 명시적으로 연기 |
| Deferred | 35 | 후속 승인·정책·외부 provider가 필요하여 MVP에서 구현하지 않음 |
| Excluded | 0 | 장기 PRD에서 영구 삭제한 요구사항 없음 |

금지형 요구사항은 기능을 만들지 않는 것으로 끝내지 않고 UI, endpoint, network 동작의 부재를 테스트한다.

### 2.1 Included — 87

- 문제: `P-01`, `P-06`, `P-07`, `P-08`
- 기능:
  - `FR-001`, `FR-002`, `FR-003`, `FR-006`, `FR-007`, `FR-008`
  - `FR-101`, `FR-102`, `FR-104`, `FR-105`
  - `FR-204`, `FR-206`
  - `FR-303`, `FR-306`
  - `FR-404`~`FR-408`
  - `FR-501`, `FR-504`, `FR-505`
  - `FR-601`, `FR-602`, `FR-604`, `FR-606`
  - `FR-701`, `FR-703`~`FR-706`
- 비기능: `NFR-001`, `NFR-003`~`NFR-012`
- 예외: `EX-001`, `EX-006`, `EX-008`, `EX-013`, `EX-015`~`EX-018`
- 성공 기준: `SC-002`~`SC-006`, `SC-008`~`SC-011`
- 인수 조건:
  - `AC-001`~`AC-003`
  - `AC-010`, `AC-012`, `AC-014`, `AC-015`
  - `AC-018`~`AC-021`
- 미결정 사항 중 승인·설계로 해소:
  - `U-003`, `U-011`~`U-013`, `U-015`
  - `U-023`~`U-026`
  - `U-029`, `U-036`, `U-038`, `U-040`

### 2.2 Partial — 45

- 문제: `P-02`~`P-05`
- 기능:
  - `FR-004`, `FR-005`, `FR-010`
  - `FR-103`, `FR-205`
  - `FR-301`, `FR-302`, `FR-304`, `FR-305`
  - `FR-402`, `FR-403`
  - `FR-502`, `FR-503`
  - `FR-507`
  - `FR-603`, `FR-605`, `FR-702`
- 비기능: `NFR-002`
- 예외: `EX-002`, `EX-003`, `EX-005`, `EX-014`
- 성공 기준: `SC-001`, `SC-007`
- 인수 조건: `AC-004`, `AC-007`, `AC-009`, `AC-011`, `AC-013`, `AC-016`, `AC-017`
- 미결정 사항:
  - `U-002`, `U-005`, `U-007`, `U-016`, `U-019`
  - `U-027`, `U-034`, `U-035`, `U-037`, `U-041`

Partial 적용 경계:

- `FR-004`, `FR-301`, `AC-007`: 대한민국·한국어만 포함하고 미국 관할은 연기한다.
- `FR-005`, `U-005`: 등록 가능성 우선 단일 기본 전략만 포함한다.
- `FR-402`, `FR-403`, `SC-001`: 사용자 제공 SMILES의 RDKit parsing·normalization만 포함하고 신규 구조 생성·Markush 판정은 하지 않는다.
- `FR-502`, `AC-011`: 합성 경로와 구조 source 참조 일관성만 검사하고 실제 반응 가능성을 단정하지 않는다.
- `FR-503`: 승인된 실시예 초안만 포함하고 별도 실험예·비교예 자동 작성은 연기한다.
- `FR-507`, `AC-013`: 사용자 실제값을 효과와 실시예 초안에 재반영하고 충돌을 재검증한다. 별도 실험예·비교예 반영은 연기한다.
- `FR-603`, `FR-605`, `SC-007`: 승인된 7개 절·청구항·사용자 구조의 DOCX 포함과 해당 번호만 검증한다.
- `U-007`: 입력되지 않은 예측 수치·실험 결과를 금지하고 예시 화합물 자동 생성은 연기한다.
- `U-016`: `.docx` package 검증은 포함하되 특정 Microsoft Word 버전 보장은 연기한다.

#### 2.2.1 Partial 경계 표

| ID | MVP에 포함하는 부분 | 연기하는 부분 | 재개 조건 |
|---|---|---|---|
| `P-02`~`P-05` | 사용자 발명 포인트·KR 전략·입력 구조·보수적 claim의 일관성 | 외부 선행기술·US·자동 생성 구조 기반 권리화 | 관련 provider·US·구조 생성 승인 |
| `FR-004` | KR 선택을 고정 지원 | US 또는 양 관할 선택 | US 관할 승인 |
| `FR-005` | 등록 가능성 우선 단일 전략 | 추가 전략 mode | 전략 종류 승인 |
| `FR-010` | 외부 provider를 port 뒤에 둘 수 있는 schema 경계 | 실제 기밀 데이터의 provider 전송 | 전송·보존·provider 승인 |
| `FR-103` | KR 초안·claim·사용자 구조·실시예 초안의 전략 일관성 | 자동 생성 구조·비교예·US 전체 | 해당 산출물 승인 |
| `FR-205` | 사용자 입력과 검증 source에 모순되는 문구 차단 | 외부 검색 결과와의 실제 대조 | 검색 provider 승인 |
| `FR-301` | 대한민국용 한국어 명세서·claim | 미국 문서 | US 관할 승인 |
| `FR-302` | 명세서→claim→실시예 초안 순서 | 별도 실험예·비교예 | 해당 산출물 승인 |
| `FR-304`, `FR-305` | 사용자 입력에 존재하는 발명 유형과 support 관계 | 자동 생성 일반식·구조·비교예까지의 전체 일관성 | 구조 생성·비교예 승인 |
| `FR-402`, `FR-403` | 사용자 SMILES RDKit parsing과 invalid 구조 차단 | 합성 가능성·Markush·자동 생성 구조의 claim 포함 판정 | 화학·claim 정책 승인 |
| `FR-502` | 합성 입력과 structure source ID의 참조 일관성 | 실제 반응·합성 가능성 판정 | chemistry policy·도구 승인 |
| `FR-503` | 입력 근거 기반 실시예 초안 | 별도 실험예·비교예 자동 작성 | 증거 수준 정책 승인 |
| `FR-507` | 사용자 실제값을 효과·실시예 초안에 재반영 | 별도 실험예·비교예 갱신 | 해당 산출물 승인 |
| `FR-603`, `FR-605` | 승인된 7개 절·claim·사용자 구조와 해당 번호 | 별도 실험예·비교예·US·도면 전체 | 후속 산출물 승인 |
| `FR-702` | MVP 절·claim·사용자 구조·수치·DOCX 자동 검증 | 자동 생성 구조·비교예·US 검증 | 후속 기능 승인 |
| `NFR-002` | MVP entity와 output 간 일관성 | 후속 산출물까지의 전체 일관성 | 후속 기능 승인 |
| `EX-002`, `EX-003` | 사용자 구조의 모호성·invalid 상태 차단 | 자동 생성 구조·Markush 판정 | 구조 생성 승인 |
| `EX-005` | 불일치 합성 입력을 실제 합성예로 단정하지 않음 | 대체 합성 경로 제안 | 합성 제안 정책 승인 |
| `EX-014` | template 없이 기본 DOCX | 업로드된 손상 template 처리 | 업로드 승인 |
| `SC-001` | 사용자 제공 구조 중 RDKit 실패 구조 0건 | 자동 생성·Markush 구조 전체 | 구조 생성 승인 |
| `SC-007` | MVP 절·claim·구조 번호 불일치 0건 | 후속 실험·비교·도면 번호 | 후속 산출물 승인 |
| `AC-004` | MVP 산출물의 단일 전략 | 후속 산출물 | 후속 기능 승인 |
| `AC-007` | 대한민국용 claim dependency·support | 미국 관할 claim | US 승인 |
| `AC-009` | invalid 사용자 구조 제외 | 자동 생성 구조 claim 위반 판정 | 구조 생성 승인 |
| `AC-011` | 입력 합성경로·구조 reference 및 비조작 | 실제 반응 가능성 판정 | chemistry 정책 승인 |
| `AC-013` | 실제값의 효과·실시예 초안 반영과 충돌 재검증 | 별도 실험예·비교예 갱신 | 해당 산출물 승인 |
| `AC-016` | MVP 번호·참조 일관성 | 후속 도면·비교예 번호 | 후속 산출물 승인 |
| `AC-017` | mock schema·검증 실패 시 finalization 차단 | 실제 GPT·검색 장애 | external provider 승인 |
| `U-002` | case 저장·generation·claim·export에 DEC-024의 type-conditioned matrix 적용 | 추가 발명 유형별 규칙 | 새 사용자 정책 승인 |
| `U-005` | 등록 가능성 우선만 제공 | 추가 전략 | 전략 승인 |
| `U-007` | 입력 없는 예측 수치·결과 금지 | 자동 예시 화합물 | 구조 생성 승인 |
| `U-016` | 표준 `.docx`, package·render·Word smoke 계획 | 공식 지원 Word matrix | G8 실제 검증과 배포 승인 |
| `U-019` | provenance·검색 미실행을 UI·DOCX에 표시 | 외부 evidence dossier | 검색 승인 |
| `U-027` | 외부 backup 없음, synthetic 검증 | 실제 보존·삭제·backup | 실제 사건 사용 전 정책 승인 |
| `U-034` | 결정론적 mock은 자동 retry 없음, I/O 최대 1회 | 외부 provider retry | provider 승인 |
| `U-035` | Windows·loopback과 실제 검증 browser | 공식 지원 matrix·offline/LAN | G8·배포 승인 |
| `U-037` | 승인 stack의 사용자 구조·DOCX 기능 | 자동 구조 생성·agent framework | 후속 architecture 승인 |
| `U-041` | `PatentPilot` 작업명 | 정식 제품명 | branding 승인 |

### 2.3 Deferred — 35

- 기능:
  - 파일 업로드: `FR-009`
  - 선행기술 조사: `FR-201`~`FR-203`
  - 신규 구조 자동 생성: `FR-401`
  - 추가 성능 항목·비교 조건: `FR-506`, `FR-508`
- 예외:
  - 자동 구조 열거: `EX-004`
  - 비교예 직접 비교: `EX-007`
  - 검색·외부 문헌: `EX-009`~`EX-011`
  - 실제 외부 GPT 자격증명 장애: `EX-012`
- 인수 조건:
  - 선행기술: `AC-005`, `AC-006`
  - 자동 실시예 구조 생성: `AC-008`
  - 파일 첨부: `AC-022`
- 미결정 사항:
  - 역할·소재 범위: `U-001`, `U-004`
  - 자동 구조 수·비교예: `U-006`, `U-008`
  - ChemDraw 원본·Word 직접 편집: `U-009`, `U-010`
  - 미국 영문 출력: `U-014`
  - 선행기술·보유자료: `U-017`, `U-018`, `U-020`~`U-022`
  - 실제 API 키: `U-028`
  - 정식 평가·운영 SLA·비용: `U-030`~`U-033`
  - 선행기술 subagent 구성: `U-039`

PRD ID 없이 MVP에서 제외되는 로그인·권한, 실제 외부 AI, 공동 편집, 원격 배포도 DEC-006~DEC-011에 따라 구현하지 않는다.

## 3. 마일스톤과 TASK

| 마일스톤 | TASK | 목적 | 주 소유 요구사항 | 완료 증거 |
|---|---|---|---|---|
| M0 Foundation | TASK-001 scaffold | 승인 stack, local toolchain, 한국어 app shell, quality scripts | NFR-005, NFR-010, NFR-011, U-035, U-037, U-040, U-041 | no-key 실행, format/lint/type/unit/build |
| M1 Domain | TASK-002 domain-contracts | 입력·출력 schema, provenance, state와 anti-fabrication 규칙 | FR-001~FR-006 적용 부분, FR-101~FR-105, FR-204, FR-206, FR-504, NFR-001~NFR-003, NFR-007, NFR-012 | Python unit, coverage |
| M1 Persistence | TASK-003 local-persistence-api | SQLite migration, repository, case/snapshot/run API | FR-007, FR-507, NFR-002, NFR-006, NFR-008~NFR-011, U-026, U-027 | migration·API integration |
| M1 Chemistry | TASK-004 structure-validation | RDKit parsing, canonical 중복, PNG와 source link | FR-402~FR-408 적용 부분, EX-001~EX-003, SC-001, SC-002, AC-009, AC-010 | chemistry unit·PNG 검사 |
| M2 Input | TASK-005 invention-wizard | 한국어 단계형 폼, Ketcher/SMILES, 성능값 입력·재개 | FR-001~FR-008 적용 부분, FR-104, FR-505, FR-507, AC-001, AC-003, AC-013 | React component·UI integration, DEC-023 |
| M3 Draft | TASK-006 grounded-mock-draft | mock provider, 7개 절, 누락 상태, 합성·성능 근거 반영 | P-01, FR-101, FR-301, FR-302, FR-501~FR-503 적용 부분, FR-602, EX-005~EX-008, EX-013, EX-017, SC-004, SC-005 | provider contract·anti-fabrication |
| M3 Claims | TASK-007 claim-support | 청구항 초안, dependency, support와 전략 일관성 | P-02~P-05 적용 부분, FR-103, FR-303~FR-306, FR-701~FR-703, SC-003, SC-008, AC-004, AC-007, AC-016, AC-018 | claim unit·generation integration |
| M4 Document | TASK-008 docx-export | python-docx, 구조 임베딩, 경고, 번호·package 검증 | P-07, FR-406, FR-601~FR-606 적용 부분, NFR-004, EX-015, SC-006, SC-007, SC-010, AC-014~AC-016 | DOCX reopen·ZIP·render |
| M5 Security | TASK-009 security-hardening | loopback, no-egress, logging, error, 금지 기능 부재 | P-08, FR-704~FR-706, NFR-003, NFR-008, NFR-009, EX-016, EX-018, SC-009, AC-017, AC-019~AC-021 | security integration·secret audit |
| M6 Audit | TASK-010 mvp-e2e-audit | core E2E, performance update, a11y, responsive, build, traceability | 모든 Included·Partial 적용 범위 | 전체 gate, requirement audit |
| M7 Quality | TASK-011 input-clarity-red-team — Done | 입력 필수성·도움말·검토·오류 명료화, 데이터 유실·접근성·모바일 hardening | FR-001~FR-008 적용 부분, FR-101, FR-102, FR-105, FR-504~FR-507 적용 부분, NFR-005~NFR-007, DEC-025 | component·a11y·responsive·full regression 통과 |
| M7 Quality | TASK-012 grounded-draft-quality — Done | Unicode code-point exact 입력 근거를 보존하는 명세서, 발명 유형별 claim 근거 골격, 서면 support와 generation readiness 개선 | FR-101~FR-105, FR-301~FR-306, FR-402, FR-408, FR-501~FR-505, FR-601~FR-604, FR-701~FR-703, NFR-001~NFR-003, NFR-007, NFR-012, DEC-015, DEC-016, DEC-024~DEC-027, APG-003 | CT-MOCK-004~006, UT-AF-007~009, UT-CLAIM-007~009, UT-INPUT-003, UT-PROV-003, UT-PERF-004, IT-API-005~006, IT-DOCX-008·010, E2E-STRUCT-001, full gate·독립 재감사 통과 |
| M7 Quality | TASK-013 generation-version-pinning — Done | 기존 validated run의 provider/template/schema version 고정과 재구성 불변성 | NFR-002, NFR-007, NFR-012, DEC-007, DEC-016, DEC-027, DEC-028 | IT-DB-004, IT-GEN-001, IT-DOCX-009와 전체 gate 통과 |

## 4. 의존성과 실행 순서

```text
TASK-001
  → TASK-002
    → TASK-003
    → TASK-004
      → TASK-005
      → TASK-006
        → TASK-007
          → TASK-008
            → TASK-009
              → TASK-010
                → TASK-011
                  → TASK-012
                    → TASK-013
```

- Domain contract가 persistence, chemistry, UI와 provider보다 먼저다.
- Wizard와 mock provider는 동일 schema에 의존하므로 TASK-002 후 병렬 가능하지만, 한 TASK 원칙 때문에 순차 실행한다.
- DOCX는 validated draft와 structure image 계약이 완성된 뒤 구현한다.
- Security hardening은 설계가 처음부터 적용되지만 repository-wide 부재·egress 검증은 기능 완성 후 수행한다.
- TASK-010은 새 기능을 추가하지 않고 audit에서 확인된 bounded Critical/High만 수정한다.
- APG-003 선택지 1은 DEC-027로 승인됐다. TASK-012 checkpoint는 전체 검증 뒤 만들되 곧바로 `main`에 반영하지 않는다. TASK-013에서 기존 row의 v1 backfill과 v1/v2 고정 재생성을 검증한 뒤 두 task를 함께 local `main`에 fast-forward한다.

## 5. TASK별 상세 계획

### TASK-001 — Scaffold와 local toolchain

- In scope: backend/frontend project, approved runtime dependency, dev quality tool, PowerShell scripts, app shell, health/runtime
- Data/API: persistent domain data 없음, health/runtime only
- Tests: Python·TypeScript smoke, no-key startup, build
- Rollback: 생성 파일을 해당 task commit 전 상태로 되돌릴 수 있는 단일 commit
- Stop: Python 3.12 또는 승인 dependency 조합이 설치 불가능하거나 새 production dependency 필요

### TASK-002 — Domain contracts

- In scope: enum, input snapshot, draft, claim, provenance, finding, state rule, anti-fabrication validator
- Data/API: persistence 독립 schema
- Tests: UT-INPUT, UT-PROV, UT-PERF, UT-AF, CT-MOCK schema subset
- Rollback: domain package와 tests 단일 commit
- Stop: DEC-024를 벗어나는 새 claim/chemical policy가 필요

### TASK-003 — Local persistence와 API

- In scope: SQLAlchemy model, Alembic initial migration, repository, case/snapshot/run endpoints
- Migration: create-only, destructive action 없음
- Tests: IT-DB-001~003, IT-API-001~003
- Rollback: 새 개발 DB를 지우지 않고 migration/code commit만 되돌림. 실제 data reset은 하지 않음
- Stop: destructive migration 또는 다른 DB 필요

### TASK-004 — Structure validation

- In scope: RDKit adapter, canonical SMILES, duplicate, PNG, structure source
- Out: 신규 구조 생성, 합성 가능성, Markush
- Tests: UT-STRUCT-001~005, ST-STRUCT-001
- Handoff: UT-STRUCT-006의 structure-to-valid-claim/support 완결 검증은 claim graph가 생기는 TASK-007과 export blocker를 검증하는 TASK-008에서 수행
- Rollback: chemistry adapter와 tests commit
- Stop: 지원 화학 범위를 확정해야만 진행 가능한 동작 발견 시 해당 동작만 연기

### TASK-005 — Invention wizard

- In scope: Korean steps, Ketcher adapter, SMILES fallback, case save/resume, optional performance fields
- Out: upload, auth, US, browser permanent storage
- Tests: CT-FORM, CT-REVIEW, ST-UI, responsive smoke
- Rollback: frontend feature commit
- Stop: DEC-023 승인 stack 안에서 Ketcher production build 불가 또는 다른 struct service 필요

### TASK-006 — Grounded mock draft

- In scope: deterministic mock, 7 sections, missing markers, synthesis/performance input reflection
- Out: external AI/search, invented background, experiment/comparison result
- Tests: CT-MOCK-001~003, UT-AF-001~006
- Rollback: provider/template/tests commit
- Stop: 기술·특허 사실을 발명해야만 acceptance를 만족할 수 있는 경우

### TASK-007 — Claims와 support

- In scope: conservative independent/dependent draft, limitation source, consistency, blocking
- Out: patentability opinion, Markush legal interpretation, unsupported scope
- Tests: UT-CLAIM-001~006, UT-STRUCT-006 claim/support 단계
- Rollback: claim service/tests commit
- Stop: 사용자 정책 없이 claim 범위를 결정해야 하는 경우 `missing_input` 또는 block으로 처리하고, 그것도 불가능하면 중단

### TASK-008 — DOCX export

- In scope: fixed section order, warning, claims, embedded user structure, package hash/check
- Out: ChemDraw round-trip, external relationship, US document
- Tests: IT-DOCX-001~007, QA-DOCX-001 render와 설치된 Microsoft Word의 QA-DOCX-002 smoke
- Rollback: exporter/tests commit, 생성 test artifact는 Git 밖
- Stop: 새 production document dependency가 필요하거나 Microsoft Word smoke를 수행할 환경이 없어 FR-601/NFR-004를 입증할 수 없음. 후자는 사용자 승인 예외 없이는 G8 통과 불가

### TASK-009 — Security hardening

- In scope: SEC-001~SEC-033 적용, no-egress, safe log/error, scope absence
- Tests: ST-EGRESS, ST-CONFIG, ST-LOG, ST-GIT, ST-SCOPE, ST-DEP
- Rollback: bounded middleware/config/test commit
- Stop: 인증·암호화·LAN 등 core architecture change 필요

### TASK-010 — MVP E2E와 audit

- In scope: E2E-CORE/BLOCK/PERF/RESUME/WARNING, accessibility, responsive, production serve, traceability
- Out: Medium/Low post-MVP 개선
- Tests: 모든 quality gate와 repository audit
- Rollback: audit에서 생긴 bounded fix만 한 commit
- Stop: Critical/High가 active task 밖 core architecture change를 요구

### TASK-011 — 입력 명료성 및 Red-team UX 강화

- Status: Done
- In scope: 영구 label·도움말·필수성, 조건부 SMILES, 입력 한도, 사건 전환·Ketcher·성능 draft 유실 방지, 전체 검토, 접근성·320px 반응형
- Tests: CT-FORM-004~007, QA-UX-001, API response correlation, 전체 회귀와 실제 브라우저 QA
- Result: frontend 50 passed, 전체 repository gate 통과, 독립 재검토 Critical 0, High 0
- Rollback: TASK-011 단일 local commit
- Stop: schema/API/DB 또는 새 production dependency가 필요한 경우

### TASK-012 — 근거 기반 명세서·청구항 품질

- Status: Done — APG-003 Option 1 Applied
- In scope: 입력 사실을 중립 구조로 분리하는 7개 절, 발명 유형별 법률 문장화 전 claim 근거 골격, JSON decoding 후 정규화하지 않은 Unicode code-point exact 명세서 support, 수행 사실과 계획·예상/실측 분리, anti-fabrication 정밀도, capacity·semantic·승인 blocker
- Tests: CT-MOCK-004~006, UT-AF-007~009, UT-CLAIM-007~009, UT-INPUT-003, UT-PROV-003, UT-PERF-004, IT-API-005~006, IT-DOCX-008·010과 전체 gate
- Integration: DEC-027 배치 정책, 전체 gate와 독립 재감사를 통과했다. 이 task checkpoint commit만 만들고 TASK-013 완료 전 local `main` fast-forward는 금지한다.
- Rollback: TASK-013의 version manifest·v1 backfill 호환 계약과 함께 수행하며 사용자 DB·사건·artifact를 삭제하지 않음
- Stop: 사용자 입력 밖 기술·특허 사실 또는 추가 핵심 청구항 정책을 결정해야 하는 경우

### TASK-013 — Generation version pinning

- Status: Done
- In scope: validated run에 provider kind/version, draft template version, claim template version, output schema version을 불변 저장하고 과거 run 재구성에 당시 version만 사용. 기존 row는 v1으로 비파괴 backfill하고 신규 DB insert는 v2로 제한하며 미지원·혼합·cross-wired profile은 fail-closed
- Tests: IT-DB-004, IT-GEN-001, IT-DOCX-009를 포함한 case·snapshot·finding·artifact 보존 migration, 실제 migrated SQLAlchemy v1 경로, v1/v2 profile binding과 DOCX·download 회귀
- Rollback: 코드와 forward migration commit을 되돌리되 사용자 DB 삭제·reset은 하지 않음
- Safety: v1 historical transform의 출력 형식은 소급 변경하지 않지만 명세서 support, anti-fabrication과 DEC-027을 포함한 현재 terminal safety는 그대로 적용한다. 불일치 legacy run은 자동 변환하지 않고 fail-closed하며 기존 completed artifact는 삭제·재작성하지 않되 접근·재수출도 허용하지 않는다.
- Stop: destructive migration 또는 승인되지 않은 provider/architecture 변경 필요
- Result: 전체 gate backend 832 passed·1 OS 권한 skip·2 timing deselected, 별도 timing 2 passed, branch coverage 88.88%; frontend 50 passed와 production build·audit 통과. persistence·pipeline·문서 독립 재감사 최종 Critical/High/Medium 0.

## 6. 파일·데이터·API·환경 영향

| 영역 | 계획 |
|---|---|
| 파일 | `backend/`, `frontend/`, `alembic/`, `scripts/`, test와 config 추가 |
| 로컬 data | `local-data/patentpilot.db` 기본, Git 제외 |
| artifact | `artifacts/`, `outputs/`, test temp 경로, Git 제외 |
| API | `/api/v1` 아래 ARCHITECTURE의 approved route만 추가 |
| 환경 | mock provider, loopback host, port, SQLite URL, artifact path. 실제 secret 없음 |
| migration | 최초 create-only migration, 이후 비파괴적 forward migration만 |
| network | package install을 제외한 runtime external egress 없음 |

## 7. 테스트와 acceptance

각 TASK의 acceptance는 다음 공통 조건을 포함한다.

- task file의 요구사항과 파일 범위 충족
- 관련 test ID 통과
- format·lint·type·unit 및 applicable build 통과
- diff review에서 scope creep 없음
- Critical·High finding 0건
- 실제 비밀·사건 fixture·generated artifact staged 0건
- `docs/PROGRESS.md`, task status, README와 `.env.example` 갱신
- 하나의 로컬 Conventional Commit

TASK-010과 G8 audit의 추가 조건:

- Included·Partial 적용 요구사항 모두 구현·test evidence 연결
- mock/no-key core flow 성공
- 한국어 DOCX 필수 절·청구항·구조·경고 검증
- 외부 network, 업로드, 인증, US, 자동 제출 동작 부재
- 핵심 domain coverage 80% 이상
- production build와 local production serve 검증

## 8. 위험과 완화

| 위험 | 영향 | 완화 | Gate |
|---|---|---|---|
| RDKit Windows 설치·Ketcher build 호환 | scaffold 지연 | 승인 dependency 범위에서 호환 버전 lock, 대체 production dependency 전 승인 | 예 |
| mock template가 사실을 확장 | 허위 초안 | input source reference와 AF rule, snapshot regression | 아니요, task 내 수정 |
| claim support 과대판정 | 권리범위 위험 | limitation별 source, unsupported blocker, needs_review | core policy 변경 시 예 |
| DOCX 한글·구조 렌더링 | 사용 불가 artifact | reopen, ZIP/media, render, 실제 Word 미검증 투명 보고 | dependency 변경 시 예 |
| localhost no-auth 오노출 | 기밀 유출 | loopback bind, Host/Origin, same-origin, CSP | LAN/auth 변경 시 예 |
| SQLite 평문·보존 미정 | 로컬 기밀 위험 | OS 경계, Git 제외, 제한 문구, synthetic test | encryption/삭제 추가 시 예 |
| 실제 provider 요구 | 외부 반출·비용 | mock-only fail-closed | 항상 예 |
| Ketcher local struct provider 호환 실패 | 단계형 구조 editor 구현 불가 | DEC-023 호환 버전 lock, 실패 시 핵심 UX 재승인 | 새 dependency 시 예 |
| 최소 입력 정책 drift | generation/export 정확성 저하 | DEC-024 schema·test로 고정 | 정책 변경 시 예 |

## 9. 승인 게이트

다음 상황이면 관련 TASK를 `BLOCKED` 형식으로 중단한다.

- 승인되지 않은 production dependency 또는 major upgrade
- 핵심 아키텍처 변경, queue/worker/다른 DB 도입
- 대규모 task 밖 refactor
- destructive migration, DB reset 또는 data deletion
- 실제 미공개 발명정보 외부 전송
- 실제 secret, paid API 또는 paid account
- 인증·권한·LAN/cloud 전략 변경
- 파일 업로드
- 원격 push, PR, tag, release 또는 deploy

## 10. G8/G9 완료 절차

1. PRD 167개 ID의 현재 분류와 evidence를 재검증한다.
2. 모든 TASK status, commit, test command와 결과를 감사한다.
3. full format/lint/type/unit/integration/E2E/build/security/a11y/responsive gate를 실행한다.
4. Critical·High를 bounded task로 되돌려 수정하고 재검증한다.
5. Medium·Low는 backlog에 기록하고 scope를 확대하지 않는다.
6. `docs/PROGRESS.md`를 Complete, Active task None으로 갱신한다.
7. 마지막 local commit을 기록하고 push/deploy가 없었음을 명시한다.
8. post-MVP 작업을 자동으로 시작하지 않는다.

## 11. 변경 이력

| 날짜 | 변경 | 작성자 |
|---|---|---|
| 2026-07-12 | 167개 PRD ID와 10개 TASK를 연결한 최초 구현 계획 | Codex |
| 2026-07-14 | 승인된 M7 quality cycle의 TASK-011~013과 TASK-011 완료 증거 추가 | Codex |
| 2026-07-14 | TASK-012 APG-003 차단 상태와 TASK-013 완료 후 두 checkpoint 동시 local main 통합 규칙 추가 | Codex |
