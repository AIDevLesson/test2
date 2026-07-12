# PatentPilot

특허 명세서 자동 작성 Agent

## Codex AI PM Orchestrator Starter

PRD 하나를 제품 요구사항의 원본으로 사용하고, Codex가 계획·문서·구현·검증·리뷰·로컬 커밋을 단계적으로 수행하도록 하는 스타터입니다.

## 핵심 파일

- `AGENTS.md`: 항상 적용되는 저장소 규칙과 안전·품질 기준
- `docs/ORCHESTRATOR.md`: 단계 순서, 상태 전이, 승인 게이트, 재개 절차
- `CODEX_START.md`: Plan mode 및 Goal mode에서 입력할 프롬프트
- `.codex/config.toml`: 프로젝트별 Codex 설정
- `PRD.md`: 사용자가 프로젝트별로 추가하는 제품 요구사항 원본

## 시작

1. 이 폴더를 새 프로젝트에 복사합니다.
2. 루트에 `PRD.md`를 작성합니다.
3. Codex에서 폴더를 엽니다.
4. `CODEX_START.md`의 Plan mode 프롬프트를 실행합니다.
5. 계획을 승인합니다.
6. 같은 대화에서 Goal mode 프롬프트를 실행합니다.

원격 push, PR 생성, 배포, 파괴적 작업, 비밀정보 사용은 자동 실행되지 않습니다.
