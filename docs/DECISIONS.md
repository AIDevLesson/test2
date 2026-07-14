# PatentPilot 제품 및 구현 결정 원장

- 문서 상태: Active
- 최초 작성일: 2026-07-12
- 최종 수정일: 2026-07-14
- 적용 범위: 대한민국용 로컬 MVP
- 근거: 사용자 P2 승인 및 후속 실행 승인, `AGENTS.md`, `PRD.md` v0.5, `docs/ORCHESTRATOR.md`

## 1. 기록 규칙

- `Accepted`: 사용자가 직접 승인했거나 상위 실행 계약에서 확정된 결정
- `Provisional`: 가역적이며 제품 동작, 기밀성, 비용 또는 법률적 지위를 실질적으로 바꾸지 않는 임시 결정
- Accepted 결정은 삭제하거나 덮어쓰지 않는다. 변경 시 새 ID를 만들고 `Supersedes` 관계를 기록한다.
- 이 문서는 `PRD.md`를 복제하지 않으며, PRD 요구사항에 대한 MVP 적용 범위와 승인된 구현 결정을 기록한다.
- 최신 사용자 승인은 명시된 범위에서 PRD의 기존 문구보다 우선한다.

## 2. 승인된 결정

| ID | 상태 | 결정 | 관련 요구사항 | 근거 및 비고 |
|---|---|---|---|---|
| DEC-001 | Accepted | 초기 MVP의 대상 관할은 대한민국으로 제한한다. 미국 관할은 후속 승인 전까지 제외한다. | FR-004, FR-301, AC-007, U-013, U-014 | 사용자 P2 승인. PRD의 KR·US 장기 범위를 MVP에 한해 축소한다. |
| DEC-002 | Accepted | 사용자 화면과 명세서 출력 언어는 한국어로 한다. 분자명과 표준 약어 등은 필요한 경우 영어를 허용한다. | FR-602, NFR-005, AC-015 | 사용자 P2 승인 및 PRD와 일치한다. |
| DEC-003 | Accepted | MVP 명세서 본문은 발명의 명칭, 기술분야, 배경기술, 해결과제, 해결수단, 효과, 실시예 초안으로 구성한다. | FR-301, FR-302, FR-603, U-015 | 사용자 P2 승인. 별도 실험예·비교예 자동작성은 후속 범위다. |
| DEC-004 | Accepted | 청구항 초안을 MVP에 포함한다. 독립항·종속항 관계와 명세서 지원을 검증하며, 입력 근거를 넘어 권리범위를 확장하지 않는다. | FR-303~FR-306, SC-002, SC-003, AC-007 | 사용자 P2 승인 및 `AGENTS.md` 특허 안전 규칙 적용. |
| DEC-005 | Accepted | 발명정보 입력은 단계별 입력 폼으로 제공한다. 발명 사실, 대표구조 또는 SMILES, 합성정보와 선택적 실제 성능값을 구조화해 입력받는다. | FR-001~FR-008, FR-505, NFR-006 | 사용자 P2 승인과 PRD의 입력 요구를 함께 적용한다. |
| DEC-006 | Accepted | 파일 업로드는 MVP에서 제외한다. 업로드 UI, API, 파서 및 첨부자료 색인은 구현하지 않는다. | FR-009, AC-022, U-018 | 사용자 P2 승인. 확장 지점만 문서로 남길 수 있다. |
| DEC-007 | Accepted | 초기 생성 경로는 mock AI만 사용한다. 모델 호출은 provider adapter 뒤에 격리하고, 사내 또는 별도 승인된 모델은 후속 승인을 받은 뒤 연동한다. | EX-012, AC-017, `AGENTS.md` §9 | 사용자 P2 승인. 필수 테스트는 API 키 없이 통과해야 한다. |
| DEC-008 | Accepted | 실제 미공개 발명정보를 외부 AI, 검색, 저장, 분석 또는 텔레메트리 서비스로 전송하지 않는다. 외부 호출은 기본 차단한다. | FR-203, FR-706, NFR-009, EX-016, AC-020, AC-021 | 사용자 P2 승인. 테스트에는 합성 데이터만 사용한다. |
| DEC-009 | Accepted | 사건 데이터와 산출물은 로컬 개발 환경에만 저장한다. MVP는 원격 DB, 클라우드 저장, 자동 백업 또는 텔레메트리를 사용하지 않는다. | NFR-009~NFR-011, U-026, U-027 | 사용자 P2 승인. 구체 보존·삭제 정책은 비차단 후속 결정이다. |
| DEC-010 | Accepted | 로그인, 사용자 계정, 인증 및 권한 관리는 MVP에서 제외한다. | PRD §3.3, §8.2 | 사용자 P2 승인. 서버는 `127.0.0.1`에만 바인딩한다. |
| DEC-011 | Accepted | FastAPI가 빌드된 SPA를 localhost에서 제공하는 로컬 MVP를 먼저 완성한다. 배포는 별도 승인 전까지 수행하지 않는다. | NFR-011, `AGENTS.md` §6 | 사용자 P2 승인. |
| DEC-012 | Accepted | 핵심 기술 스택은 Python 3.12, FastAPI/Pydantic, React·TypeScript·Vite, Ketcher, SQLite·SQLAlchemy·Alembic, RDKit, python-docx, mock/provider adapter로 한다. | U-037~U-039 | 사용자 P2에서 추천 1순위 승인. |
| DEC-013 | Accepted | 승인된 초기 production dependency는 `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `alembic`, `openai`, `httpx`, `rdkit`, `Pillow`, `python-docx`, `defusedxml`, `react`, `react-dom`, `ketcher-core`, `ketcher-react`로 제한한다. | `AGENTS.md` §6, U-037, U-038 | 정확 버전은 호환성·라이선스·취약점 확인 후 lock한다. 이 목록은 사용 허용 상한이며 모두 즉시 사용할 의무는 없다. |
| DEC-014 | Accepted | 모든 생성 결과를 법률·특허 전문가 검토 전 초안으로 명확하게 표시한다. 특허성, 등록 가능성, 침해 또는 법률 결과를 보장하지 않는다. | U-036, FR-703, NFR-003 | 사용자 P2 승인 및 `AGENTS.md` 특허 안전 규칙. |
| DEC-015 | Accepted | 특허번호, 논문, 성능 수치, 실험 결과, 수율, 분석값 및 OLED 물성을 임의 생성하지 않는다. 누락·불확실 정보는 지정 상태로 표시하거나 생성을 차단한다. | FR-204, FR-404, FR-504, NFR-001, SC-004, SC-005 | 사용자 P2 승인 및 `AGENTS.md` §8. |
| DEC-016 | Accepted | `source_grounded`, `user_confirmed`, `model_suggested`, `missing_input`, `needs_review`, `user_confirmation_required`, `generation_blocked` 상태를 사용해 입력과 생성문의 근거를 추적한다. | FR-303, FR-408, NFR-012 | `AGENTS.md` §8의 구속력 있는 안전 계약. |
| DEC-017 | Accepted | Word 산출은 로컬 `.docx`로 생성하며 승인된 MVP 섹션, 청구항 초안, 사용자 제공 구조식을 포함한다. 파일 생성 또는 구조 임베딩 실패 시 완성본으로 표시하지 않는다. | FR-601~FR-605, NFR-004, EX-015 | PRD의 Word 요구, 승인된 `python-docx`·RDKit·Pillow, 사용자 승인 섹션을 함께 적용한다. |
| DEC-018 | Accepted | 앱 내부의 별도 승인 버튼이나 수동 승인 워크플로는 두지 않되, 전문 검토 필요 표시는 UI와 DOCX에 유지한다. | FR-701, AC-018, DEC-014 | 인앱 승인과 출원 전 전문 검토는 서로 다른 개념이다. |
| DEC-019 | Accepted | 실제 성능값은 사용자가 입력한 경우에만 실시예 초안과 효과에 반영한다. 값이 없거나 비교 조건이 불충분하면 수치 또는 우월성 결론을 생성하지 않는다. | FR-006, FR-007, FR-504~FR-508, SC-004, SC-011 | PRD와 사용자 비조작 지시를 함께 적용한다. |
| DEC-020 | Accepted | 사용자 제공 SMILES는 RDKit으로 파싱·정규화·2D 렌더링하고 결과를 DOCX에 임베드한다. 파싱 성공은 합성 가능성, 안정성, OLED 성능 또는 법률적 청구범위를 보장하지 않는다. | FR-001, FR-402, FR-406~FR-408, AC-014 | 화학 검증의 현실적 경계를 명시한다. |
| DEC-021 | Accepted | `openai` 패키지 승인 또는 설치는 외부 API 호출, API 키 사용, 유료 API 사용, 미공개 데이터 전송을 승인한 것으로 해석하지 않는다. | DEC-007, DEC-008, DEC-013 | 실제 provider 활성화는 별도 승인 게이트다. |
| DEC-029 | Accepted | OpenAI는 서버 측 문장 보조 어댑터로 사용하되 `[공개]` 또는 `[합성]`으로 명시된 입력만 전송한다. 청구항·명세서 결과는 기존 근거·anti-fabrication 검증을 통과해야 하며, 실제 미공개 발명정보는 전송하지 않는다. | 사용자 2026-07-14 결정 | API key는 `.env`에만 두고 기본값은 mock으로 유지한다. |
| DEC-022 | Accepted | 검색 provider SDK, 인증, 업로드, Redis, PostgreSQL, 텔레메트리 및 그 밖의 production dependency는 승인되지 않았다. | `AGENTS.md` §6 | 추가가 필요하면 영향·대안·비용·데이터 위험·롤백을 포함해 승인을 요청한다. |
| DEC-023 | Accepted | 로컬 Ketcher용 production dependency로 `ketcher-standalone`을 추가 승인한다. 외부 Remote Indigo service는 사용하지 않는다. | DEC-008, DEC-012, DEC-013, APG-001 | 사용자 2026-07-12 승인. 기존 승인 목록에 추가되는 후속 결정이다. |
| DEC-024 | Accepted | case는 부분 저장을 허용한다. draft generation에는 `invention_type`, `technical_field`, `invention_idea`, `problem`, `solution`, 최소 1개 `inventive_feature`가 필요하다. 신규 화합물·치환기 발명은 유효 SMILES가 필수이고, 다른 유형도 입력한 SMILES가 invalid이면 차단한다. claim은 immutable input support가 없으면 차단하며, DOCX는 필수 block·support·적용 구조와 Critical/High 0건일 때만 export한다. 선택 정보 누락은 `[입력 필요]`로 표시할 수 있다. | U-002, U-003, APG-002 | 사용자 2026-07-12 승인. |
| DEC-025 | Accepted | 단계별 입력 폼은 각 입력의 목적, 초안 생성 필수성, 작성 방법, 안전한 예시와 금지 입력을 명료한 한국어로 표시한다. 생성 전 검토에서는 backend blocker와 비차단 초안 품질 위험을 분리해 field별 수정 위치를 제시하고, adversarial UX 검토로 데이터 유실·조건부 필수성·기밀성·수치 오인을 점검한다. | FR-001~FR-008, FR-101, FR-102, FR-105, NFR-005~NFR-007, DEC-024 | 사용자 2026-07-14의 red-team 개선 및 입력란 명료화 요청. 기존 schema, 보안과 anti-fabrication 정책은 유지한다. |
| DEC-026 | Accepted | mock 명세서는 versioned neutral formatting fragment와 JSON decoding 후 정규화하지 않은 Unicode code-point exact user clause만 조합한다. 해결수단 절은 아이디어·해결수단·특징·제공 구조를 source별로 구분하고, 기대 효과·실제 측정값·실제 수행 절차를 서로 구분한다. 청구항 산출은 발명 유형별 `법률 문장화 전 근거 골격`으로 표시하며 출원용 청구항 문장으로 표현하지 않는다. 모든 실질 한정은 exact current input support와 명세서 support를 가져야 한다. | DEC-004, DEC-014~DEC-016, DEC-019, DEC-024, DEC-025 | 승인된 M7 품질 범위 안의 표현·근거 추적·오인 방지 결정이다. HTTP raw byte 동일성을 뜻하지 않는다. 선택 SMILES의 유형별 claim 배치는 APG-003 승인 대상이며 이 결정에 포함하지 않는다. |
| DEC-027 | Accepted | `new_compound`·`substituent_scope`의 검증된 `/representative_smiles` source는 독립항 근거 골격에 정확히 1회 한정으로 포함한다. `composition`·`performance_improvement`에서는 exact 선택 구조와 current source를 비청구항 명세서에, 구조 이미지를 DOCX에 포함하되 `/representative_smiles` role/reference는 claim limitation, claim·claim-block provenance와 claim assertion에 0건이어야 한다. 동일 문자열의 `/solution` 등 별도 source path는 독립적으로 claim support가 될 수 있다. | FR-102, FR-303~FR-305, FR-402, FR-408, DEC-024, DEC-026, APG-003 | 사용자 2026-07-14 APG-003 선택지 1 승인. 대표 예시 구조를 조성물·성능 개선 발명의 필수 구성으로 임의 추정하지 않는다. |
| DEC-028 | Accepted | generation run은 provider kind/version, draft template version, claim template version과 output schema version의 exact manifest를 불변 저장한다. 기존 row는 v1으로 비파괴 backfill하고 DB·repository의 모든 신규 run은 v2만 생성한다. Registry는 manifest뿐 아니라 provider·claim·exporter의 선언 profile까지 exact 일치시킨다. GET·export·download는 저장 manifest로만 재구성하며 unknown·mixed tuple은 fallback 없이 차단한다. v1은 historical 형식을 바꾸지 않되 명세서 support, anti-fabrication과 DEC-027 등 현재 terminal safety를 통과해야 한다. 불일치 legacy run과 기존 artifact는 삭제·재작성하지 않지만 접근·재수출과 상태 변경을 차단한다. | NFR-002, NFR-007, NFR-012, DEC-007, DEC-016, DEC-027, IT-DB-004, IT-GEN-001, IT-DOCX-009 | TASK-012 이전 run의 의미가 현재 template으로 조용히 바뀌는 문제를 막는 기술·안전 결정이다. 과거 안전정책 위반 결과의 재열람·재수출은 승인하지 않는다. |

## 3. MVP 범위

### 3.1 포함

- 대한민국용 한국어 로컬 웹 애플리케이션
- 대표구조 또는 SMILES와 발명 사실을 받는 단계별 입력 폼
- Ketcher 입력과 RDKit을 이용한 사용자 제공 구조의 캡처·파싱·정규화·2D 렌더링
- mock provider 기반 구조화 생성 파이프라인
- 발명의 명칭, 기술분야, 배경기술, 해결과제, 해결수단, 효과, 실시예 초안
- 명세서 근거가 확인되는 보수적 청구항 초안
- 실제 사용자 입력 성능값의 재생성 반영
- 누락 입력, 근거 상태, 검토 필요 상태 및 생성 차단 표시
- 입력되지 않은 수치·실험·문헌·특허번호의 비생성
- 사건과 생성 이력의 로컬 SQLite 저장
- 사용자 제공 구조가 임베드된 로컬 `.docx` 출력
- 문서 섹션·청구항·구조 번호의 일관성 검증
- UI와 DOCX의 법률·특허 전문가 검토 전 초안 표시
- API 키 없이 실행되는 mock AI 테스트 경로

### 3.2 제외 또는 후속 승인

- 미국 관할 및 전체 영문 명세서
- 파일 업로드, 첨부자료 파싱 및 사내자료 자동 색인
- 실제 외부 AI, 외부 특허·논문 검색 및 검색 provider 연동
- 실제 미공개 발명정보의 외부 전송
- 로그인, 권한, 조직, 협업 및 다중 사용자 기능
- 원격 DB, Redis, PostgreSQL, 클라우드 저장 및 텔레메트리
- 배포, 추가 원격 push, PR, 태그, 릴리스 및 특허청 제출
- 유료 API 또는 실제 비밀정보 사용
- 근거 없는 신규 화합물 생성·열거 및 Markush 자동 판정
- 입력되지 않은 합성 경로, 실험예, 비교예 또는 성능값 생성
- 별도 비교예 섹션과 검증되지 않은 성능 우월성 결론
- 자동 선행기술 조사와 등록 가능성 결론
- Word 내 ChemDraw 호환 직접 편집과 CDX/CDXML round-trip
- post-MVP 기능을 위한 미승인 production dependency

## 4. PRD 충돌 및 적용 범위 조정

| ID | PRD 기존 내용 | MVP 적용 결정 | 효력 |
|---|---|---|---|
| SUP-001 | 대한민국·미국을 모두 우선 관할로 기술 | DEC-001에 따라 MVP는 대한민국만 지원 | FR-004, FR-301, AC-007은 KR 범위로 축소. US는 삭제가 아니라 연기 |
| SUP-002 | Word에 명세서, 청구항, 실험예, 비교예와 구조식 전체를 기술 | DEC-003, DEC-004, DEC-017의 승인 섹션·청구항·사용자 구조만 MVP 콘텐츠로 사용 | FR-302, FR-503, FR-603의 더 넓은 부분은 후속 범위 |
| SUP-003 | GPT API 제공 가능 및 외부 DB 조사 가능 | DEC-007~DEC-009에 따라 mock-only, 외부 호출 차단 | FR-201~FR-206은 실제 조사 기능을 후속으로 연기하고 배경기술은 사용자 입력만 사용 |
| SUP-004 | 기존 명세서나 보유자료의 추후 첨부 확장 | DEC-006에 따라 MVP 업로드 제외 | FR-009와 AC-022는 backlog |
| SUP-005 | 별도 승인 단계 없이 완성본 생성 | DEC-014와 DEC-018에 따라 인앱 승인 단계는 없지만 결과는 항상 전문가 검토 전 초안 | 법적으로 완성된 최종본으로 표시하지 않음 |
| SUP-006 | 대표구조에서 실시예 구조를 자동 생성 | DEC-015와 DEC-020에 따라 사용자 제공 구조만 처리 | FR-401, FR-403의 자동 생성·열거 범위는 후속 |
| SUP-007 | 실제 데이터가 없을 때 실험예·비교예 작성 가능성을 열어 둠 | DEC-015와 DEC-019에 따라 실제 사용자 입력 없이 수치·결과·비교 결론을 만들지 않음 | 실시예는 구조·합성 사실에 근거한 초안과 누락 표시만 허용 |
| SUP-008 | 기술 스택, 모델, MVP 범위가 U-037~U-040에서 미결정 | DEC-001~DEC-022로 해당 MVP 결정을 완료 | PRD의 미결정 표시는 역사적으로 유지하되 구현은 승인 결정을 따름 |
| SUP-009 | 최상위 성공 기준이 별도 수정이 필요 없는 완성 명세서 | DEC-014, DEC-015에 따라 안전하고 검토 가능한 초안을 성공 기준으로 적용 | 법률적 무수정 완성 또는 등록 가능성을 MVP 완료 조건으로 주장하지 않음 |

## 5. 임시 결정

| ID | 상태 | 임시 결정 | 변경 조건 |
|---|---|---|---|
| PDEC-001 | Provisional | 제품의 작업명은 저장소명과 동일한 `PatentPilot`을 사용한다. | 정식 제품명이 승인되면 새 결정으로 supersede |
| PDEC-002 | Provisional | 인증 없는 localhost 앱은 한 명의 로컬 사용자만 사용한다고 가정한다. | 인증, LAN 또는 다중 사용자 범위를 승인할 때 변경 |
| PDEC-003 | Provisional | 실제 선행기술 조사는 실행하지 않고 검색 미실행 상태를 명시한다. | 승인된 검색원·전송 정책·비용 한도가 결정될 때 변경 |
| PDEC-004 | Provisional | 승인된 dependency의 정확 버전은 Python 3.12 및 Node 호환성, 라이선스와 알려진 취약점 검토를 통과한 조합으로 고정한다. | 검토 실패나 호환 불가 시 승인 요청 |
| PDEC-005 | Provisional | Ketcher/RDKit은 사용자 제공 구조 입력과 검증에만 사용하고 모델 기반 신규 구조 열거에는 사용하지 않는다. | 생성 개수·선택 기준·claim coverage 정책이 승인될 때 변경 |
| PDEC-006 | Provisional | 개발 시 Vite와 FastAPI를 분리 실행하고, 로컬 production 검증에서는 FastAPI가 빌드된 SPA를 제공한다. | 단일 프로세스 빌드가 검증되지 않으면 같은 아키텍처 안에서 조정 |

## 6. 미해결 비차단 항목

| ID | 항목 | 현재 처리 | 비차단 이유 |
|---|---|---|---|
| OQ-001 | 정식 제품명 | `PatentPilot`을 작업명으로 사용 | 기능·보안·법률 동작에 영향 없음 |
| OQ-002 | 로컬 사건 데이터 보존기간, 자동삭제, 백업 | 외부 저장·백업은 금지하고 민감 로그를 남기지 않음. 자동 삭제는 구현하지 않음 | 합성 데이터로 로컬 MVP 검증 가능 |
| OQ-003 | 지원 브라우저와 Word 버전 | 개발 환경에서 실제 검증한 조합만 README에 기록 | 배포 전 지원 매트릭스를 확정할 수 있음 |
| OQ-004 | 기본 청구항 개수와 분기 수 | 고정 개수를 약속하지 않고 입력 근거로 지원되는 최소 초안만 생성 | 근거 없는 범위 확대를 방지하는 보수적 처리 가능 |
| OQ-005 | 실시예 구조 자동 생성 개수와 선택 기준 | 자동 열거를 MVP에서 제외 | 사용자 입력 구조 기반 흐름은 구현 가능 |
| OQ-006 | 실제 선행기술 데이터베이스와 검색 provider | 검색 미실행을 명시하고 배경기술은 사용자 입력으로만 구성 | 실제 외부 검색은 승인 대상 |
| OQ-007 | 사내 또는 승인 모델의 종류와 역할별 배치 | provider adapter만 구현 | mock AI로 필수 개발·시험 완료 가능 |
| OQ-008 | 파일 업로드 형식과 자료 색인 범위 | 구현하지 않음 | MVP 명시 제외 |
| OQ-009 | ChemDraw 호환 원본 및 Word 내 직접 편집 | 일반 `.docx` 표시만 대상으로 함 | MVP에서 round-trip을 요구하지 않음 |

## 7. 승인 게이트 및 이력

### APG-001 — `ketcher-standalone` production dependency

- 상태: Accepted — 2026-07-12, DEC-023
- 필요: 승인 stack의 Ketcher `Editor`는 `structServiceProvider`가 필수다. 외부 Indigo service 없이 실행하는 공식 경로는 `ketcher-standalone`의 `StandaloneStructServiceProvider`다.
- 근거: [Ketcher 공식 repository의 Editor·Service Providers 문서](https://github.com/epam/ketcher), [npm package 문서](https://www.npmjs.com/package/ketcher-standalone)
- 영향: production dependency와 client-side WASM bundle이 추가된다. 실제 version은 기존 Ketcher package와 같은 호환 조합으로 lock하고 license·취약점·production build를 검증한다.
- 비용·데이터 위험: 별도 유료 API 비용은 없고 구조 처리는 브라우저 안에서 수행되도록 설계한다. 공급망·bundle 크기 위험은 증가하지만 remote structure service로 데이터를 보내지 않는다.
- 대안 1: Ketcher를 MVP에서 제외하고 SMILES text만 사용한다. 승인된 핵심 stack·UX 범위 변경이다.
- 대안 2: 자체 local structure service를 구현한다. 범위와 유지보수 비용이 크고 핵심 아키텍처 변경이므로 추천하지 않는다.
- 금지 대안: 외부 Remote Indigo service는 no-egress·외부 전송 금지와 충돌한다.
- rollback: dependency와 Ketcher adapter를 제거하고 승인된 SMILES fallback으로 되돌린다. 사건 schema와 backend RDKit 경계는 유지한다.
- 결과: `ketcher-standalone` 추가 승인.

### APG-002 — 최소 입력과 단계별 차단 matrix

- 상태: Accepted — 2026-07-12, DEC-024
- 필요: U-002·U-003은 case 저장, draft generation, claim generation, structure validation과 DOCX export의 차단 기준을 요구한다.
- 추천 기본값:
  1. case 저장: 빈 단계가 있어도 draft case 저장·재개 허용
  2. draft generation: `invention_type`, `technical_field`, `invention_idea`, `problem`, `solution`, 최소 1개 `inventive_feature` 필수
  3. structure: `new_compound` 또는 `substituent_scope`이면 유효 SMILES 필수. `composition` 또는 `performance_improvement`는 선택이지만 제공된 SMILES가 invalid이면 차단
  4. claim generation: `solution`과 최소 1개 feature의 immutable input support가 없으면 `generation_blocked`
  5. DOCX export: 필수 draft block, support graph, applicable structure와 Critical/High 0건 필요. background, synthesis, expected effect, performance는 비어 있으면 `[입력 필요]`로 표시 가능
- 영향: 안전하지 않은 claim·구조 export를 막으면서 partial case 저장과 단계형 UX를 유지한다.
- 대안 1: 모든 사건에 SMILES와 합성경로를 필수로 한다. 안전하지만 조성물·성능개선 발명과 PRD의 data-late 흐름을 과도하게 제한한다.
- 대안 2: 발명 아이디어만으로 generation을 허용한다. 누락 support와 과도한 template 추론 위험 때문에 추천하지 않는다.
- 비용·데이터 위험: 외부 비용·전송 영향 없음. 입력 항목이 늘어나는 UX 비용이 있다.
- rollback: validation policy와 form required marker를 이전 schema version으로 되돌리고 저장된 input snapshot은 보존한다.
- 결과: 위 type-conditioned matrix 승인.

### APG-003 — 조성물·성능 개선 발명의 선택 SMILES 청구항 배치

- 상태: Accepted — 2026-07-14, 선택지 1, DEC-027
- 필요: DEC-024는 `composition`·`performance_improvement`의 SMILES를 선택 입력으로 승인했지만, 입력된 대표 SMILES를 독립항의 필수 한정으로 사용할지는 정하지 않았다.
- 영향: 독립항에 포함하면 권리범위가 해당 구조로 좁아질 수 있고, 제외하면 기존 mock 동작보다 넓은 청구항이 될 수 있다. 이는 사용자 의도와 특허 초안 정확성에 실질 영향을 준다.
- 승인 전 임시 처리 이력: 사건 저장과 로컬 구조 검증만 허용하고, `composition`·`performance_improvement` 사건에 SMILES가 입력되면 통합 generation과 DOCX export를 `generation_blocked`로 처리했다. DEC-027 적용 후 이 임시 차단은 종료한다.
- 선택지 1 (추천): `new_compound`·`substituent_scope`에서만 대표 SMILES를 독립항 한정으로 사용한다. `composition`·`performance_improvement`의 선택 SMILES는 명세서의 제공 구조로만 표시하고, claim에는 별도 역할 입력·승인 전까지 넣지 않는다.
- 선택지 2: 네 유형 모두 입력된 대표 SMILES를 독립항 한정으로 사용한다.
- 선택지 3: `composition`·`performance_improvement`의 선택 SMILES를 종속항 한정으로만 사용한다. 이 선택은 종속항 생성 규칙과 역할 입력 정책을 함께 승인해야 한다.
- 추천 이유: DEC-024의 조건부 필수 입력 matrix와 가장 일관되고, 대표 예시 구조를 조성물·성능 개선 발명의 필수 구성으로 임의 추정해 독립항을 좁히는 위험을 줄인다.
- 비용·데이터 위험: 외부 비용·전송 영향은 없다. 선택지 3은 schema·UX와 claim validation 변경을 추가로 요구할 수 있다.
- rollback: 승인된 claim placement rule과 회귀 테스트만 이전 버전으로 되돌리고 입력 snapshot과 명세서 본문은 보존한다.
- 결과: 사용자 승인에 따라 선택지 1을 DEC-027로 확정한다. 선택 구조는 계속 로컬 검증하고 exact current source를 비청구항 명세서에, 구조 이미지를 DOCX에 포함한다. 조성물·성능 개선의 `/representative_smiles` role/reference만 claim scope에서 제외하며 동일 문자열의 다른 source path는 별도 근거로 허용한다.

## 8. 계속 적용되는 승인 게이트

다음은 별도 사용자 승인 전 실행하지 않는다.

- 승인되지 않은 production dependency 추가
- 핵심 아키텍처 변경 또는 대규모 리팩터링
- 실제 외부 AI·검색 provider 활성화
- 실제 비밀정보 또는 유료 API 사용
- 실제 미공개 발명정보의 외부 전송
- 인증·권한 또는 파일 업로드 추가
- 파괴적 migration, DB reset 또는 데이터 삭제
- 원격 push, PR, 태그, 릴리스 및 배포

## 9. 변경 이력

| 날짜 | 변경 | 작성자 |
|---|---|---|
| 2026-07-12 | P2 승인과 실행 계약을 기준으로 최초 작성 | Codex |
| 2026-07-14 | DEC-025·DEC-026과 APG-003 승인 대기 정책 및 실제 통합 generation 차단 계약 추가 | Codex |
| 2026-07-14 | APG-003 선택지 1 승인과 source-path 기반 claim 배치 정책을 DEC-027로 기록 | Codex |
| 2026-07-14 | generation exact manifest, v1 backfill·v2 신규 생성과 unsafe legacy fail-closed를 DEC-028로 기록 | Codex |
