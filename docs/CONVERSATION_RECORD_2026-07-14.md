# PatentPilot 대화 기록 및 현재 운영 기준

- 기록일: 2026-07-14
- 목적: 현재까지의 제품 결정, 구현·Git 상태, 실행 방법, 소규모 베타와 서비스 전환 방향을 한 곳에서 다시 확인한다.
- 주의: 이 문서는 대화의 원문 전체가 아니라 실행에 필요한 결정 요약이다. API 키, 실제 발명정보, 로컬 사건 데이터, 생성 DOCX는 기록하지 않는다.

## 1. 제품의 현재 위치

PatentPilot은 OLED 소재 연구자가 입력한 발명 정보와 사용자 제공 구조를 바탕으로 대한민국용 한국어 특허 명세서 초안, 청구항 근거 골격, 구조식 포함 DOCX를 만드는 로컬 웹 애플리케이션이다.

현재는 로컬 MVP와 post-MVP 품질 개선이 완료된 상태다. 결과물은 항상 `법률 검토 전 초안`이며 특허성, 등록 가능성, 침해 또는 권리 유효성을 보장하지 않는다.

## 2. 승인된 MVP 기준

| 항목 | 현재 기준 |
|---|---|
| 대상 관할 | 대한민국 |
| 화면·문서 언어 | 한국어 |
| 입력 방식 | 단계별 폼, 대표 구조 또는 SMILES, 발명 정보, 합성 정보, 선택 성능값 |
| 산출물 | 발명의 명칭, 기술분야, 배경기술, 해결과제, 해결수단, 효과, 실시예 초안, 청구항 근거 골격, 구조식 포함 DOCX |
| 구조 처리 | Ketcher 또는 SMILES 입력, RDKit 로컬 검증·2D 렌더링 |
| 저장 | 각 PC의 로컬 SQLite·DOCX |
| 기본 AI | mock provider |
| 외부 AI | `[공개]`·`[합성]`으로 명시한 입력에 한해 선택적 OpenAI 문장 보조 |
| 미공개 발명정보 | 외부 AI·검색·저장·분석 서비스 전송 금지 |
| 로그인·조직 기능 | 현재 제외 |
| 배포 | 현재 제외, localhost 전용 |

## 3. 안전 원칙

- 특허번호, 논문, 실험 수치, 수율, 분석값, OLED 성능, 합성 결과, 법률 판단을 근거 없이 만들지 않는다.
- 사용자 제공 구조 외의 신규 실시예 구조를 자동 생성·열거하지 않는다.
- 청구항은 출원용 완성 법률 문장이 아니라, 입력과 명세서의 지원 관계를 정리한 보수적 근거 골격이다.
- 누락·불확실 정보는 `[입력 필요]`, `needs_review`, `user_confirmation_required`, `generation_blocked` 등으로 표시한다.
- 구조 파싱 성공은 합성 가능성, OLED 성능, 특허성 또는 권리범위를 보장하지 않는다.
- 외부 선행기술 조사는 수행하지 않았음을 UI와 DOCX에 표시한다.

## 4. 로컬 실행 방법

프로젝트 폴더:

```text
C:\Users\kimss\Documents\특허 명세서 작성 자동화 Agent
```

최초 1회 환경 준비:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

일반 개발 실행:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1
```

브라우저 주소:

```text
http://127.0.0.1:5173/
```

종료는 실행 중인 PowerShell에서 `Ctrl+C`를 누른다.

## 5. OpenAI 문장 보조

OpenAI 모드는 선택 기능이며 기본값은 `mock`이다. API 키 값을 채팅, Git, 코드, 스크린샷, 이슈에 넣지 않는다.

로컬 `.env`에 아래 세 설정과 로컬 키가 모두 있어야 활성화된다.

```env
PATENTPILOT_AI_PROVIDER=openai
PATENTPILOT_EXTERNAL_AI_ENABLED=true
PATENTPILOT_OUTBOUND_NETWORK_ENABLED=true
PATENTPILOT_EXTERNAL_API_KEY=로컬_비밀값
```

OpenAI 전송은 제목이 `[공개]`, `[합성]`, `[PUBLIC]`, `[SYNTHETIC]` 중 하나로 시작하는 입력만 허용한다. 단, 제목 표시는 데이터의 공개성을 자동 판정하지 않으므로 모든 입력란이 공개 또는 합성 자료인지 사용자가 확인해야 한다.

OpenAI 결과는 기존의 근거·수치·청구항 지원·anti-fabrication 검증을 다시 통과해야 하며, 통과하지 못하면 생성이 중단된다.

## 6. GitHub 상태와 사용 방법

- GitHub 저장소: `Hyeongmin-lab/PatentPilot`
- 기본 브랜치: `main`
- GitHub Desktop으로 로컬 저장소를 추가해 관리할 수 있다.
- 파일을 수정해도 자동 업로드되지 않는다. 변경 확인 → commit → push가 필요하다.
- 새 기능은 `feature/<기능명>` 브랜치에서 작업하고, commit → Publish branch → Pull Request → main 병합 흐름을 권장한다.
- 안전한 되돌리기는 과거 commit을 지우는 reset보다 `Revert changes in commit`으로 새 되돌림 commit을 만드는 방식이 권장된다.
- `.env`, DB, DOCX, 실제 발명정보, 생성 산출물은 GitHub에 올리지 않는다.

## 7. 다른 장소·기기에서 사용

현재 앱은 localhost 전용이므로 갤럭시 탭이나 다른 PC의 브라우저에서 직접 접속하는 방식은 지원하지 않는다.

### 개인 사용

1. 다른 PC에 GitHub 저장소를 Clone한다.
2. 해당 PC에서 `setup.ps1`, `dev.ps1`을 실행한다.
3. 각 PC는 별도 SQLite·DOCX 데이터를 가진다. GitHub는 코드만 동기화한다.

### 갤럭시 탭 사용

작업용 Windows PC에서 앱을 실행한 뒤, 갤럭시 탭의 원격 데스크톱 앱으로 해당 PC에 접속하는 방식을 권장한다. 데이터와 DOCX는 작업용 PC에만 남는다. 인터넷에 RDP 포트를 직접 개방하지 않고, 사내 VPN 또는 승인된 개인 VPN을 통해 접속한다.

## 8. 2~3인 소규모 베타 계획

세부 절차는 [SMALL_GROUP_BETA_GUIDE.md](SMALL_GROUP_BETA_GUIDE.md)에 기록한다.

핵심 방식은 다음과 같다.

```text
비공개 GitHub 저장소
  └─ 코드와 설치 안내만 공유

테스터별 로컬 PC
  ├─ 독립 실행
  ├─ 로컬 SQLite·DOCX
  ├─ 기본 mock 모드
  └─ 공개·합성 입력에 한한 선택적 개인 OpenAI 키
```

베타 목표:

- 입력, 구조 검증, 저장·재개, 초안, DOCX 흐름의 사용성 확인
- 안전 차단·경고가 이해 가능한지 확인
- 데이터 유실·기밀 노출·타 사용자 데이터 노출이 없는지 확인
- 설치·업데이트·피드백 절차가 반복 가능한지 확인

실제 미공개 발명정보를 외부 AI에 전송하지 않는다. 버그 보고에는 실제 구조, 발명 본문, 실측값, API 키를 넣지 않고 합성 재현 자료만 사용한다.

## 9. 서비스 전환 방향

장기 목표가 다른 연구자·연구소·기업에 제공하는 서비스라면, 현재 로컬 MVP 다음에는 아래 순서가 적절하다.

1. 개인 로컬 사용으로 흐름·안정성 확인
2. 2~3인 분산 로컬 베타
3. 지정 조직 대상 인증 기반 폐쇄형 파일럿
4. 상용 SaaS 또는 고객사 전용 환경

폐쇄형 파일럿 전에는 다음을 별도로 설계·승인한다.

- 개인·조직 workspace, 역할·권한, MFA
- 조직 간 데이터 분리
- HTTPS, 서버 DB·DOCX 저장소 암호화, 키 관리
- 백업·복구·보존·삭제 정책
- 감사 로그와 기밀 본문 비기록 원칙
- 외부 AI 허용 데이터 분류, 비용, 계약, 사고 대응
- SaaS와 고객사 전용 환경 중 초기 제공 방식

현재 localhost·무로그인·로컬 SQLite 구조를 그대로 공용 LAN이나 클라우드에 노출하면 안 된다.

## 10. PRD 기반 AI PM 오케스트레이터 Starter

PRD를 기반으로 새 프로젝트를 계획·승인·문서화·구현·검증·커밋까지 운영하는 재사용 Skill과 starter를 별도로 만들었다.

```text
C:\Users\kimss\Documents\Ground_map\prd-pm-orchestrator
```

구성:

- `SKILL.md`: PRD PM Orchestrator 실행 규칙
- `assets/project-starter/AGENTS.md`: 저장소 운영 계약
- `assets/project-starter/PRD.md.template`: 새 프로젝트 PRD 템플릿
- `assets/project-starter/docs/ORCHESTRATOR.md`: P0~P2, G0~G9 상태 전이
- `assets/project-starter/CODEX_START.md`: 시작·승인·재개 방법
- `assets/project-starter/PROMPTS.md`: Plan mode, Goal mode, 승인, 재개 프롬프트

새 프로젝트에서는 starter를 복사하고 PRD를 작성한 뒤 Plan mode 프롬프트로 읽기 전용 승인 단계를 시작한다. 승인 이후에만 Goal mode로 구현을 진행한다.

## 11. 현재 미해결·후속 항목

- 정식 제품명
- 실제 사건 데이터의 보존·삭제·백업 정책
- 지원 Word·브라우저 매트릭스
- 미국 관할·영문 출력
- 파일 업로드와 사내자료 색인
- 신규 구조 자동 생성·Markush 검증
- ChemDraw 호환 입출력
- 로그인, 권한, 조직·협업
- LAN·클라우드 배포와 다중 사용자 서비스
- 승인된 외부 AI·선행기술 검색 제공자와 전송 정책

## 12. 다음 행동 기준

- 개인 검증: 로컬 mock 모드로 실제 작업 흐름을 확인한다.
- OpenAI 검증: 공개·합성 자료만, 명시적 승인과 로컬 키로 제한한다.
- 소규모 베타: 비공개 GitHub 코드 공유 + 테스터별 독립 로컬 실행을 사용한다.
- 서비스화: 베타 종료 기준을 충족한 뒤 인증·조직·데이터 보호를 별도 프로젝트 범위로 승인한다.
- 원격 push, PR, release, deploy, 실제 API 비용 사용, 미공개 데이터 외부 전송은 각각 별도 승인 대상이다.
