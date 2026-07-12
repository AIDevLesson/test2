# PatentPilot

OLED 소재 연구원이 입력한 발명정보와 사용자 제공 구조를 바탕으로 대한민국용 한국어 특허 명세서 및 청구항 초안을 작성하는 로컬 웹 애플리케이션입니다.

> 본 서비스의 결과는 법률 검토 전 초안입니다. 특허 출원 또는 권리 판단에 사용하기 전에 변리사 등 관련 전문가의 기술·법률 검토가 필요합니다. 특허성, 등록 가능성, 침해 여부 또는 권리 유효성을 보장하지 않습니다.

## 현재 상태

- Orchestration phase: G0 — DOCUMENT
- 구현 상태: 문서화 진행 중, 애플리케이션 미초기화
- 대상 환경: Windows 로컬 개발 환경
- 외부 AI: 사용하지 않음, mock provider only
- 외부 전송: 금지
- 배포: 미수행, 별도 승인 필요

실제 설치·실행 명령은 G1 scaffold에서 생성하고 PowerShell에서 검증한 뒤 이 문서에 기록합니다.

## MVP 범위

### 포함

- 대한민국 관할, 한국어 UI와 한국어 DOCX
- 단계별 발명정보 입력 폼
- Ketcher와 SMILES fallback을 통한 사용자 구조 입력
- RDKit 기반 사용자 SMILES parsing·normalization·2D rendering
- 로컬 SQLite 사건 저장과 재개
- 결정론적 mock provider 기반 초안 생성
- 발명의 명칭, 기술분야, 배경기술, 해결과제, 해결수단, 효과, 실시예 초안
- 명세서 지원 reference가 있는 보수적 청구항 초안
- 사용자 제공 실제 성능값의 재생성 반영
- provenance, 누락 입력, 검토 필요와 generation blocker 표시
- 사용자 구조가 내부 임베드된 `.docx`

### 제외

- 미국 관할과 전체 영문 명세서
- 파일 업로드와 사내자료 색인
- 실제 외부 AI와 외부 선행기술 검색
- 신규 화합물 자동 생성·열거와 Markush 법률 판정
- 로그인, 권한, 조직·협업 기능
- 자동 제출, 원격 저장, cloud/LAN 배포와 telemetry
- 입력되지 않은 특허번호, 논문, 합성·실험 결과와 OLED 성능값 생성

## 안전 원칙

- 실제 미공개 발명정보를 외부 AI·검색·저장 서비스로 보내지 않습니다.
- 모든 사건 데이터는 기본적으로 기밀로 취급합니다.
- API 키 없이 mock 모드로 필수 흐름과 테스트를 수행합니다.
- 입력에 없는 수치·특허·실험 사실과 청구항 범위를 생성하지 않습니다.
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
- AI boundary: `ModelProvider` adapter + deterministic mock provider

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
