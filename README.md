# PatentPilot

OLED 소재 연구원이 입력한 발명정보와 사용자 제공 구조를 바탕으로 대한민국용 한국어 특허 명세서와 법률 문장화 전 청구항 근거 골격을 작성하는 로컬 웹 애플리케이션입니다.

> 본 서비스의 결과는 법률 검토 전 초안입니다. 특허 출원 또는 권리 판단에 사용하기 전에 변리사 등 관련 전문가의 기술·법률 검토가 필요합니다. 특허성, 등록 가능성, 침해 여부 또는 권리 유효성을 보장하지 않습니다.

## 현재 상태

- Orchestration phase: G9 — COMPLETE
- 구현 상태: 대한민국용 한국어 로컬 MVP와 M7 TASK-011~TASK-013 품질 개선 완료
- 대상 환경: Windows 로컬 개발 환경
- 외부 AI: 기본 비활성. 명시적으로 `[공개]` 또는 `[합성]`으로 표시한 입력에 한해 OpenAI 문장 보조 가능
- 외부 전송: 미공개 발명정보는 차단하며, OpenAI 모드는 별도 설정과 API 키가 필요
- 배포: 미수행, 별도 승인 필요

## 로컬 시작

필수 도구는 Python 3.12와 Node.js 24.14.1 이상입니다. PowerShell에서 저장소 루트를 연 뒤 다음 명령을 실행합니다. 기본 mock 모드에는 API 키가 필요하지 않습니다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1
```

브라우저에서 `http://127.0.0.1:5173/`을 엽니다. backend health와 공개 runtime 상태는 각각 다음 loopback URL에서 확인할 수 있습니다.

- `http://127.0.0.1:8000/api/v1/health`
- `http://127.0.0.1:8000/api/v1/runtime`

개발 서버는 `Ctrl+C`로 종료합니다. frontend와 backend는 loopback에만 바인딩됩니다. OpenAI 모드는 `PATENTPILOT_AI_PROVIDER=openai`, 외부 AI·outbound 플래그, `PATENTPILOT_EXTERNAL_API_KEY`를 모두 설정해야 하며 제목이 `[공개]` 또는 `[합성]`으로 시작하지 않으면 차단됩니다.

### 입력 작성 원칙

1. 기본정보에서 발명 유형과 기술분야를 먼저 선택하고, 발명 아이디어는 해결하려는 핵심 개념을 사실 범위 안에서 적습니다.
2. 문제·해결·특징에서 종래 문제와 대응 수단을 분리하고, 발명 특징은 한 줄에 하나씩 씁니다.
3. 신규 화합물·치환기 범위 발명은 유효한 대표 SMILES가 초안 생성에 필수이며 검증된 구조가 독립항 근거 골격의 한정으로 포함됩니다. 조성물·성능 개선에서 SMILES는 선택 입력이며, 입력하면 명세서와 DOCX 구조식에만 표시되고 `representative_smiles` 역할로는 청구항 근거 골격에 포함되지 않습니다. 모든 유형에서 입력한 SMILES가 유효하지 않으면 생성할 수 없습니다.
4. 합성정보에는 실제 수행 사실과 계획을 구분하고, 성능값에는 실제 측정한 수치·단위·시료·조건만 입력합니다. 기대 효과는 측정값으로 쓰지 않습니다.
5. 최종 검토에서 `생성 차단`과 `품질 위험`을 구분해 확인합니다. 부분 저장은 허용되지만, 생성 필수 입력이 모두 준비돼야 초안 생성이 가능합니다.

APG-003 선택지 1은 신규 v2 생성에 적용됩니다. TASK-012 이전 historical v1 run이 현재 명세서 support·anti-fabrication·구조 역할 정책을 만족하지 못하면, 시스템은 기존 로컬 파일을 삭제하거나 바꾸지 않지만 해당 초안의 재열람·재내보내기·download를 차단합니다. 이 경우 현재 입력으로 새 v2 generation을 만들어야 합니다.

사건을 바꾸기 전 미저장 입력, 아직 목록에 추가하지 않은 성능값, Ketcher에서 SMILES로 가져오지 않은 편집 내용이 있으면 화면이 명시적으로 중단하고 확인을 요구합니다.

### 로컬 production 실행

검증된 production build를 FastAPI와 같은 origin에서 실행하려면 다음 명령을 사용합니다.

```powershell
Set-Location .\frontend
npm.cmd run build
Set-Location ..
$env:PATENTPILOT_ENV='production'
$env:PATENTPILOT_PORT='8000'
.\.venv\Scripts\python.exe -m uvicorn patentpilot.main:create_app --factory --host 127.0.0.1 --port 8000
```

브라우저에서 `http://127.0.0.1:8000/`을 열고 종료할 때 `Ctrl+C`를 누릅니다. LAN·cloud 배포는 승인되지 않았습니다.

## 로컬 검증

다음 단일 명령은 Python format·lint·type·unit·coverage, dependency consistency, frontend format·lint·type·unit·coverage·production build와 실제 backend HTTP smoke를 순서대로 실행합니다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

`setup.ps1`와 `check.ps1`은 현재 Windows PowerShell 환경에서 검증했습니다. `setup.ps1`은 고정된 `requirements.lock`과 `frontend/package-lock.json`만 사용하며 실제 `.env`를 만들거나 비밀을 요청하지 않습니다.

## MVP 범위

### 포함

- 대한민국 관할, 한국어 UI와 한국어 DOCX
- 단계별 발명정보 입력 폼
- Ketcher와 SMILES fallback을 통한 사용자 구조 입력
- RDKit 기반 사용자 SMILES parsing·normalization·2D rendering
- 로컬 SQLite 사건 저장과 재개
- 결정론적 mock provider 기반 초안 생성 및 선택적 OpenAI 문장 보조
- 발명의 명칭, 기술분야, 배경기술, 해결과제, 해결수단, 효과, 실시예 초안
- 명세서 지원 reference가 있는 법률 문장화 전 청구항 근거 골격(출원용 청구항 문장 아님)
- 사용자 제공 실제 성능값의 재생성 반영
- provenance, 누락 입력, 검토 필요와 generation blocker 표시
- 사용자 구조가 내부 임베드된 `.docx`

### 제외

- 미국 관할과 전체 영문 명세서
- 파일 업로드와 사내자료 색인
- 외부 선행기술 검색 및 미공개 발명정보 전송
- 신규 화합물 자동 생성·열거와 Markush 법률 판정
- 로그인, 권한, 조직·협업 기능
- 자동 제출, 원격 저장, cloud/LAN 배포와 telemetry
- 입력되지 않은 특허번호, 논문, 합성·실험 결과와 OLED 성능값 생성

## 안전 원칙

- 실제 미공개 발명정보를 외부 AI·검색·저장 서비스로 보내지 않습니다.
- 모든 사건 데이터는 기본적으로 기밀로 취급합니다.
- API 키 없이 mock 모드로 필수 흐름과 테스트를 수행합니다. OpenAI 호출은 서버에서만 수행되며 출력은 기존 근거·anti-fabrication 검증을 다시 통과해야 합니다.
- 입력에 없는 수치·특허·실험 사실과 청구항 범위를 생성하지 않습니다.
- 청구항 산출은 출원용 법률 문장이 아니라 입력과 명세서 지원관계를 정리한 근거 골격입니다.
- 누락·불확실 정보는 `missing_input`, `needs_review` 또는 `generation_blocked`로 표시합니다.
- RDKit parsing 성공을 합성 가능성, OLED 성능 또는 특허 지원으로 해석하지 않습니다.
- 검증을 통과하지 못한 초안은 DOCX 완성본으로 제공하지 않습니다.
- UI와 DOCX에는 `외부 선행기술 조사 미수행·사용자 입력 기반` 상태를 항상 표시합니다. 배경기술 절은 사용자가 입력한 내용만 정리합니다.
- 애플리케이션은 loopback 외 연결을 차단하지만 Windows 방화벽이나 OS 수준 process sandbox를 대체하지 않습니다.

## 승인된 기술 스택

- Backend: Python 3.12, FastAPI, Pydantic
- Frontend: React, TypeScript, Vite, Ketcher
- Persistence: SQLite, SQLAlchemy, Alembic
- Chemistry: RDKit, Pillow
- Document: python-docx, defusedxml
- AI boundary: provider adapter + deterministic mock 또는 명시적 공개·합성 입력용 OpenAI 보조

로컬 production 검증에서는 FastAPI가 빌드된 SPA와 API를 `127.0.0.1`의 단일 origin으로 제공합니다.

## 문서

- [제품 요구사항](PRD.md)
- [운영 계약](AGENTS.md)
- [Orchestrator](docs/ORCHESTRATOR.md)
- [승인 결정](docs/DECISIONS.md)
- [보안 설계](docs/SECURITY.md)
- [아키텍처](docs/ARCHITECTURE.md)
- [테스트 계획](docs/TEST_PLAN.md)
- [구현 계획](docs/IMPLEMENTATION_PLAN.md)
- [진행 상태](docs/PROGRESS.md)
- [비차단 미결정 사항](docs/OPEN_QUESTIONS.md)

## 개발 운영

- 한 번에 하나의 `docs/tasks/TASK-###-*.md`만 `In Progress`로 둡니다.
- 각 TASK는 구현, 검증, 리뷰, Critical/High 수정과 하나의 로컬 Conventional Commit으로 완료합니다.
- 승인 게이트가 없으면 다음 준비된 TASK로 자동 진행합니다.
- 별도 승인 없이 remote push, PR, tag, release 또는 deploy를 수행하지 않습니다.

## 기밀성 한계

MVP의 SQLite와 생성 DOCX는 애플리케이션 수준 암호화를 보장하지 않습니다. 동일 Windows 계정의 다른 프로세스, 브라우저 확장, 악성코드와 OneDrive 같은 자동 동기화 도구는 앱의 방어 경계 밖입니다. 실제 사건을 사용하기 전에 앱이 표시하는 절대 저장 경로를 확인하고, 해당 경로의 동기화 여부, 조직의 장치 보안, 파일 권한, 백업·보존 정책을 검토해야 합니다.
