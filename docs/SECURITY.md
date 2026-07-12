# PatentPilot 보안 및 기밀성 설계

- 문서 상태: Active
- 최초 작성일: 2026-07-12
- 최종 수정일: 2026-07-13
- 적용 범위: 대한민국용 로컬 MVP
- 관련 결정: DEC-006~DEC-011, DEC-014~DEC-024
- 관련 요구사항: FR-204, FR-404, FR-504, FR-703~FR-706, NFR-001, NFR-003, NFR-008, NFR-009, EX-009~EX-018, AC-017, AC-019~AC-021

## 1. 보안 목표

1. 실제 미공개 발명정보가 승인되지 않은 외부 서비스로 전송되지 않게 한다.
2. 비밀, 사건 본문, 구조, 초안과 생성 산출물이 로그·Git·브라우저 저장소에 노출되지 않게 한다.
3. 입력과 mock 출력을 불신 데이터로 취급하고 스키마와 결정론적 규칙으로 검증한다.
4. 허위 기술·특허·수치·실험 사실이 완성된 초안으로 내보내지는 것을 차단한다.
5. 로그인 없는 실행을 loopback 단일 사용자 환경으로 제한한다.
6. DOCX 구조식과 본문을 외부 링크 없이 파일 내부에 포함한다.

## 2. 데이터 분류

| 분류 | 예시 | MVP 처리 |
|---|---|---|
| 사건 기밀 데이터 | 발명 아이디어, SMILES, 구조, 합성정보, 실제 성능값, 초안, 청구항 | 로컬 API·SQLite·DOCX 안에서만 처리, 외부 전송 금지 |
| 비밀정보 | 향후 API 키, 토큰, 자격증명 | MVP에서는 사용하지 않음. 브라우저·DB·로그·Git 저장 금지 |
| 운영 메타데이터 | 불투명 case/run ID, 상태, 오류 코드, 처리시간 | 사건 본문 없이 최소한으로 로컬 기록 가능 |
| 테스트 데이터 | 합성 OLED 발명 설명, 합성 SMILES와 합성 성능 필드 | 실제 미공개 정보 금지, repository fixture로 사용 가능 |
| 공개 소스 | 사용자가 별도 제공한 공개 자료 | MVP 외부 검색은 하지 않으며 자동으로 `source_grounded`로 승격하지 않음 |

모든 사건 입력은 사용자가 별도로 기밀 표시하지 않아도 기본적으로 기밀 데이터로 취급한다.

## 3. 신뢰 경계

| ID | 경계 | 주요 위험 | 통제 |
|---|---|---|---|
| TB-01 | 로컬 브라우저 → FastAPI | 조작 입력, XSS, oversized payload, cross-origin 요청 | same-origin, Host·Origin 검사, Pydantic 검증, 길이 제한, React escaping |
| TB-02 | API → 애플리케이션 서비스 | 잘못된 상태 전이, 사건 혼합, IDOR 형태의 로컬 오용 | UUID 검증, typed command, 명시적 상태 머신, repository 단위 조회 |
| TB-03 | 애플리케이션 → model provider | 기밀 반출, prompt/output 조작, 스키마 이탈 | mock-only registry, 외부 provider 미등록, schema 검증, fail-closed |
| TB-04 | 애플리케이션 → SQLite | SQL injection, 평문 유출, 동시 갱신 손실 | SQLAlchemy binding, transaction, optimistic version, Git 제외 |
| TB-05 | 애플리케이션 → RDKit | 악성·과대 구조 입력, 파싱 오류, 과도한 계산 | 입력 길이·원자·결합·component 정적 예산, 로컬 parsing 직렬화, 실패 시 추정 금지. in-process hard timeout은 보장하지 않으며 필요 시 별도 process 격리를 승인받아야 함 |
| TB-06 | 검증된 draft → DOCX | 외부 링크, 경로 조작, 구조 누락, XML 오류 | 서버 생성 경로, python-docx, embedded image, export 후 package 검사 |
| TB-07 | 향후 외부 AI·검색 | 보존, 비용, 하위처리자, 기밀·법률 위험 | 현재 미구현·차단, 별도 승인 후 재설계 |

## 4. 필수 보안 통제

### 4.1 네트워크와 실행 경계

| ID | 통제 | 검증 근거 |
|---|---|---|
| SEC-001 | 서버는 기본적으로 `127.0.0.1`에만 바인딩한다. `0.0.0.0` 또는 LAN 바인딩은 승인 전 금지한다. | 설정 단위 테스트, 실행 명령, socket/HTTP 확인 |
| SEC-002 | 로컬 production 검증에서는 정적 SPA와 API를 같은 origin으로 제공한다. 개발 CORS는 명시된 loopback origin만 허용한다. | API 설정 테스트, 브라우저 네트워크 검사 |
| SEC-003 | 허용 Host를 `127.0.0.1`과 `localhost`로 제한하고 상태 변경 요청의 Origin을 검사한다. | 통합 테스트 |
| SEC-004 | 보안 헤더는 최소 `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control: no-store`를 포함한다. | API·E2E 응답 헤더 테스트 |
| SEC-005 | 프런트엔드는 CDN, 원격 폰트, 분석 SDK, 외부 AI 또는 검색 endpoint에 직접 연결하지 않는다. | production bundle·CSP·코드 검색 |

### 4.2 AI와 외부 전송

| ID | 통제 | 검증 근거 |
|---|---|---|
| SEC-006 | `PATENTPILOT_AI_PROVIDER=mock`만 허용한다. `PATENTPILOT_EXTERNAL_AI_ENABLED` 또는 `PATENTPILOT_OUTBOUND_NETWORK_ENABLED`가 `true`이거나 provider가 mock이 아니면 시작을 거부한다. | 설정 단위 테스트 |
| SEC-007 | MVP provider registry에는 `MockModelProvider`만 등록한다. | provider registry 테스트 |
| SEC-008 | generation 경로에서 외부 HTTP 또는 검색 호출을 수행하지 않는다. backend는 loopback 외 DNS 조회와 TCP connect/connect_ex 및 UDP sendto 목적지를 거부하는 application-level outbound guard를 시작 시 설치한다. | adapter 테스트, DNS·TCP·UDP 차단 integration, 네트워크 차단 E2E |
| SEC-009 | mock 출력도 불신 입력으로 취급하고 Pydantic schema와 anti-fabrication validator를 통과시킨다. | provider contract·validator 테스트 |
| SEC-010 | `openai` 또는 `httpx` 설치 여부는 실제 provider 활성화 권한을 부여하지 않는다. | runtime 설정과 import 경로 감사 |

### 4.3 로컬 저장과 Git

| ID | 통제 | 검증 근거 |
|---|---|---|
| SEC-011 | SQLite, 생성 DOCX와 임시 artifact는 Git에서 제외된 `local-data/`, `artifacts/`, `outputs/`에만 저장한다. | `.gitignore`, 경로 단위 테스트 |
| SEC-012 | 사건 본문을 `localStorage`, `sessionStorage`, IndexedDB, URL query 또는 브라우저 console에 저장하지 않는다. | 프런트 코드 감사·E2E |
| SEC-013 | 실제 `.env`, DB, journal/WAL, DOCX, 임시 구조 이미지와 로그를 Git에 추적하지 않는다. | staged-file·secret audit |
| SEC-014 | MVP는 애플리케이션 수준 저장 암호화를 보장하지 않는다. 기밀성은 Windows 계정·파일 권한·로컬 경계에 의존함을 문서화한다. | README·UI 안내 확인 |
| SEC-015 | 자동 클라우드 백업, 원격 동기화와 telemetry를 구현하지 않는다. | dependency·코드·network 감사 |

### 4.4 비밀과 설정

| ID | 통제 | 검증 근거 |
|---|---|---|
| SEC-016 | MVP 실행에 실제 비밀을 요구하지 않는다. `.env.example`에는 mock과 로컬 경로만 포함한다. | no-key 실행 테스트 |
| SEC-017 | 향후 API 키는 별도 승인 후 서버 환경변수 또는 OS 비밀 저장소로만 주입하며 브라우저·SQLite·로그에 저장하지 않는다. | 후속 승인 게이트 |
| SEC-018 | 오류 응답과 stack trace에 설정값, 입력 본문, 파일 경로 또는 비밀을 노출하지 않는다. | 오류 통합 테스트 |

### 4.5 입력·출력 검증

| ID | 통제 | 검증 근거 |
|---|---|---|
| SEC-019 | 모든 API 입력의 문자열 길이, enum, UUID, 숫자 단위·범위와 상태 전이를 검증한다. | schema 단위·property 테스트 |
| SEC-020 | React 기본 escaping을 유지하고 `dangerouslySetInnerHTML`을 사용하지 않는다. | lint·코드 감사 |
| SEC-021 | 사용자 SMILES는 로컬 RDKit으로 parsing·sanitization하며 실패한 구조를 수정하거나 추정하지 않는다. | chemistry 단위 테스트 |
| SEC-022 | RDKit 통과를 합성 가능성, 안정성, 성능 또는 특허 지원으로 표현하지 않는다. | UI·DOCX 문구 테스트 |
| SEC-023 | 특허번호·논문·측정 수치·수율·분석값·실험 결과는 대응하는 사용자 입력 reference가 없으면 차단한다. | anti-fabrication regression 테스트 |
| SEC-024 | 청구항의 모든 실질 한정은 support graph를 따라 동일 사건의 immutable `InputSnapshot.user_confirmed` 또는 검증된 source record까지 도달해야 한다. `model_suggested`·`missing_input` block만으로는 support할 수 없고 cycle, dangling, wrong-case reference는 export blocker다. | claim support graph 단위 테스트 |
| SEC-025 | 문서 섹션, 청구항, 구조와 실시예 번호가 일치하지 않으면 export를 차단한다. | consistency 단위·DOCX 통합 테스트 |

### 4.6 DOCX와 artifact

| ID | 통제 | 검증 근거 |
|---|---|---|
| SEC-026 | DOCX는 검증된 draft model에서만 생성하며 export 중 model 호출을 하지 않는다. | exporter 단위 테스트 |
| SEC-027 | 구조 이미지는 검증된 사용자 입력 구조에서 로컬 생성하고 DOCX package 내부에 임베드한다. | ZIP relationship/media 검사 |
| SEC-028 | DOCX에 외부 image, hyperlink 또는 remote relationship을 만들지 않는다. | OPC relationship 검사 |
| SEC-029 | DOCX 생성·구조 임베딩·package 검증 실패 시 artifact를 완료 상태로 기록하지 않는다. | 실패 통합 테스트 |
| SEC-030 | UI와 DOCX 첫 부분에 법률 검토 전 초안 경고를 표시한다. | UI·DOCX 텍스트 검사 |
| SEC-031 | mock이 만들 수 있는 `model_suggested` 문구는 문서 연결·형식화 allowlist로 제한한다. 메커니즘, 정성적 성능, 인과관계, 법률 판단 등 실질 기술·법률 주장은 사용자 입력 또는 검증 source reference 없이는 차단한다. | assertion-level provenance·template allowlist regression 테스트 |
| SEC-032 | DOCX와 임시 artifact는 서버 생성 UUID 파일명, root `resolve()` containment, reparse-point 거부, 기존 대상을 덮어쓰지 않는 atomic hard-link publish와 안전한 `Content-Disposition`을 사용한다. 실패한 임시 파일은 성공 artifact로 노출하지 않는다. | path traversal·symlink/reparse·race/failure integration 테스트 |
| SEC-033 | UI와 DOCX는 `prior_art_status=not_searched`와 “외부 선행기술 조사 미수행·사용자 입력 기반” 고지를 항상 표시한다. | positive UI·DOCX 텍스트 테스트 |

## 5. Anti-fabrication 검증 규칙

| 규칙 ID | 차단 조건 | 처리 |
|---|---|---|
| AF-001 | 출력에 사용자 입력에 없는 특허번호 또는 공개번호 패턴이 존재 | `generation_blocked` |
| AF-002 | 출력에 source reference 없는 성능 수치·전압·효율·색좌표·수명·수율·분석값이 존재 | `generation_blocked` |
| AF-003 | 실제 수행 근거 없이 실시·측정·입증을 단정 | `generation_blocked` |
| AF-004 | 배경기술을 외부 검색 완료 또는 확인된 선행기술처럼 표현 | `generation_blocked` |
| AF-005 | claim dependency가 존재하지 않는 선행 청구항을 참조 | `generation_blocked` |
| AF-006 | claim 핵심 한정의 support graph가 동일 사건의 immutable 사용자 입력 또는 검증 source record까지 도달하지 않음 | `generation_blocked` |
| AF-007 | 구조가 사용자 제공 source와 연결되지 않거나 RDKit 검증 실패 | `generation_blocked` |
| AF-008 | 사용자 전략·발명 포인트와 산출물 metadata가 불일치 | `generation_blocked` |
| AF-009 | source reference 없는 메커니즘·정성 성능·인과관계·법률 판단 등 실질 주장이 존재 | `generation_blocked` |

검출기는 진실성과 특허 적합성을 완전히 보장하지 않는다. 자동 검증 후에도 `needs_review`와 전문 검토 경고를 유지한다.

## 6. 최소 로그와 감사 이벤트

허용 이벤트:

- `case_created`
- `case_updated`
- `generation_started`
- `generation_completed`
- `generation_blocked`
- `validation_completed`
- `artifact_exported`
- `artifact_failed`

허용 필드는 request ID, opaque case/run/artifact ID, event type, 결과 코드, timestamp, 소요시간이다. 사건 본문, SMILES, 프롬프트, provider 출력, 초안 본문, 원래 파일명, 비밀 또는 사용자 실제 성능값은 로그에 기록하지 않는다.

## 7. 법률·특허 경고 문구

UI와 DOCX에 다음 문구를 표시한다.

> 본 문서는 AI 기반 도구가 생성한 법률 검토 전 초안입니다. 특허 출원 또는 권리 판단에 사용하기 전에 변리사 등 관련 전문가의 기술·법률 검토가 필요합니다. 본 도구는 특허성, 등록 가능성, 침해 여부 또는 권리 유효성을 보장하지 않습니다.

## 8. 기밀성 한계

- SQLite와 생성 DOCX는 애플리케이션 수준으로 암호화되었다고 주장하지 않는다.
- 같은 Windows 계정으로 실행되는 다른 프로세스, 브라우저 확장, 악성코드와 동기화 소프트웨어는 MVP의 방어 경계 밖이다.
- 다운로드 이후 사용자의 Downloads 폴더, 백업과 동기화는 앱이 통제하지 못한다.
- 인증 없음은 loopback 단일 사용자에서만 허용되는 보안 모델이다.
- 실제 사건 사용 전 조직의 장치 보안, 파일 권한, 백업·보존 정책 검토가 필요하다.

## 9. 보안 검증

- mock 외 provider 설정의 시작 실패
- `PATENTPILOT_EXTERNAL_AI_ENABLED=true`, `PATENTPILOT_OUTBOUND_NETWORK_ENABLED=true` 또는 mock 외 provider 설정의 시작 실패
- backend test process의 loopback 외 DNS lookup·TCP connect/connect_ex·UDP sendto를 deny-and-fail하는 global guard 아래 core flow 완료
- production backend import graph에 외부 provider·search·HTTP client runtime adapter가 없음을 검사
- frontend 요청 destination이 same-origin 또는 승인된 loopback dev origin뿐인지 검사
- Host·Origin·CORS·보안 헤더 통합 테스트
- oversized·잘못된 enum·UUID·SMILES 입력 거부
- 사용자 입력에 없는 특허번호·수치·실험 단정 차단
- unsupported claim·invalid dependency 차단
- DB·DOCX·`.env`·로그의 Git 제외 검사
- DOCX media embedding과 외부 relationship 부재 검사
- DOCX output root containment, UUID filename, reparse-point 거부와 atomic finalize 검사
- 프런트 storage·console·bundle secret 검사
- dependency vulnerability scan 결과 기록

application-level outbound guard는 제품 코드의 우발적 외부 연결을 방지하지만 Windows 방화벽이나 OS 수준 process sandbox를 대체하지 않는다. 실제 사건 사용 전 조직의 장치·방화벽 정책을 별도로 확인해야 한다.

## 10. 승인 게이트

다음은 별도 사용자 승인 전 실행하지 않는다.

- mock 이외 provider 구현·등록 또는 outbound network 기능
- 실제 미공개 발명정보 외부 전송
- API 키, 유료 API 또는 유료 계정 사용
- LAN/non-loopback/cloud 배포
- 인증·권한·다중 사용자 기능
- 파일 업로드와 문서 parser
- 외부 선행기술 검색
- SQLite 암호화와 키 관리 방식 변경
- 파괴적 migration, DB reset, 자동 삭제
- 신규 production dependency 또는 major upgrade
- 원격 push, PR, 릴리스 또는 배포

## 11. 변경 이력

| 날짜 | 변경 | 작성자 |
|---|---|---|
| 2026-07-12 | 로컬 mock-only MVP 보안 설계 최초 작성 | Codex |
| 2026-07-13 | DNS·TCP·UDP outbound guard와 atomic no-overwrite artifact 계약 강화 | Codex |
