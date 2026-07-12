# PatentPilot Project Progress

- Orchestration phase: G0 — DOCUMENT COMPLETE / APPROVAL GATE
- Current milestone: Documentation Bootstrap
- Active task: None
- Task status: Not started
- Current branch: `main`
- Last local commit: G0 documentation checkpoint — this file's containing commit
- Goal baseline commit: `046c94c28824e8c8bc15dbdf16378664261eb8bc`
- Last updated: 2026-07-12

## Completed requirements

- P0 DISCOVER, P1 CLARIFY, P2 APPROVE 완료
- 사용자 승인 결정과 MVP 범위를 `docs/DECISIONS.md`에 기록
- PRD stable ID 167개 분류 완료
  - Included: 87
  - Partial: 45
  - Deferred: 35
  - Missing/duplicate classification: 0
- G0 필수 문서 순서 1~8 완료
  1. `docs/DECISIONS.md`
  2. `docs/SECURITY.md`
  3. `docs/ARCHITECTURE.md`
  4. `docs/TEST_PLAN.md`
  5. `docs/IMPLEMENTATION_PLAN.md`
  6. `docs/PROGRESS.md`
  7. `README.md`
  8. `.env.example`
- 비차단 질문이 있어 `docs/OPEN_QUESTIONS.md` 생성

## Completed tasks

- 아직 구현 TASK 없음. G2에서 TASK-001을 생성한다.

## Pending tasks

### G0 DOCUMENT

- [x] `README.md` MVP skeleton 갱신
- [x] `.env.example` skeleton 생성
- [x] 비차단 질문이 존재하므로 `docs/OPEN_QUESTIONS.md` 생성
- [x] G0 문서 내부 일관성·링크·secret·diff review
- [x] G0 local checkpoint commit — 이 파일을 포함하는 commit

### Planned implementation

- [ ] TASK-001 scaffold
- [ ] TASK-002 domain-contracts
- [ ] TASK-003 local-persistence-api
- [ ] TASK-004 structure-validation
- [ ] TASK-005 invention-wizard
- [ ] TASK-006 grounded-mock-draft
- [ ] TASK-007 claim-support
- [ ] TASK-008 docx-export
- [ ] TASK-009 security-hardening
- [ ] TASK-010 mvp-e2e-audit

## Approval gates

- Pending:
  - APG-001: `ketcher-standalone` production dependency 추가
  - APG-002: 최소 입력과 generation/claim/structure/export 차단 matrix
- 계속 적용:
  - 승인되지 않은 production dependency 또는 major upgrade
  - 핵심 아키텍처 변경과 대규모 refactor
  - destructive migration, DB reset 또는 data deletion
  - 실제 발명정보 외부 전송
  - 실제 secret 또는 paid API
  - 인증·권한, 파일 업로드 또는 LAN/cloud 배포
  - remote push, PR, tag, release 또는 deploy

## Blockers

- G1/TASK-002 이후 구현 진입은 APG-001과 APG-002 사용자 결정 전까지 차단된다.
- G0 문서 review·검증·local checkpoint는 계속 수행할 수 있다.

## Last verification

- 2026-07-12 — G0 final audit
  - required files: all present
  - forbidden docs: absent
  - local Markdown links: all exist
  - decision references: 22 defined / 22 referenced / missing 0
  - PRD classification: 167 union / missing 0 / overlap 0
  - active test matrix: 132 union / missing 0 / extra 0
  - credential-shaped secret: 0
  - `git diff --check`: pass
  - independent re-review: new Critical 0, new High 0
- 2026-07-12 — SQLite artifact ignore hardening
  - `.db`, `.sqlite`, `.sqlite3`의 `-wal`, `-shm` 보조 파일 제외 확인
- 2026-07-12 — active requirement-to-test traceability
  - Included: 87
  - Partial: 45
  - active union: 132
  - test matrix: 132
  - missing: 0
  - extra: 0
- 2026-07-12 — G0 open questions checkpoint
  - unresolved 항목 9개를 모두 non-blocking으로 확인
  - Blocker 승격 조건과 후속 재검토 시점 기록
- 2026-07-12 — G0 environment checkpoint
  - `.env.example`에 mock provider, loopback, local SQLite·artifact 경로만 기록
  - secret placeholder, 외부 provider URL과 실제 key 없음
- 2026-07-12 — G0 README checkpoint
  - 제품 목적, MVP 포함·제외, 법률 경고, 보안 한계와 문서 링크 기록
  - 검증되지 않은 설치·실행 명령은 아직 기록하지 않음
- 2026-07-12 — repository startup audit
  - branch: `main`
  - worktree at goal start: clean
  - baseline HEAD: `046c94c28824e8c8bc15dbdf16378664261eb8bc`
  - mandatory G0 docs before work: absent except `docs/ORCHESTRATOR.md`
- 2026-07-12 — requirement classification audit
  - PRD unique IDs: 167
  - classified union: 167
  - missing: 0
  - extra: 0
  - overlap: 0

## Review findings

- Resolved: `FR-702`가 Included와 Partial에 중복된 초기 분류를 발견했다.
  - Resolution: 비교예·자동 구조 범위가 연기되므로 Partial로 분류했다.
  - Resolution was later refined with FR-507/AC-013 partial scope.
- Resolved: `FR-507`, `AC-013`이 비교예 전체 반영까지 포함하는 것으로 과대 분류됐다.
  - Resolution: 효과·실시예 초안 반영만 Partial로 분류했다.
  - Final counts: Included 87, Partial 45, Deferred 35.
- Resolved: active 132개 중 58개 요구사항의 직접 test mapping 누락.
  - Resolution: `docs/TEST_PLAN.md` §7.1 matrix와 자동 set audit 추가.
- Resolved: claim support가 model-suggested block에서 끝날 수 있는 공백.
  - Resolution: immutable input/source까지 도달하는 support graph와 cycle·dangling·wrong-case 차단 계약 추가.
- Resolved: 비수치 기술 주장, 선행기술 미실행 고지, 구조-to-claim link, no-egress, DOCX path 계약 공백.
  - Resolution: SECURITY, ARCHITECTURE, TEST_PLAN에 assertion provenance, positive notice, network guard와 artifact path tests 추가.
- Pending High: APG-001, APG-002 사용자 결정.
- Open Critical: 0
- Open High: 2

## Backlog

- 정식 제품명 승인
- 로컬 사건 보존기간·삭제·백업 정책
- 지원 Microsoft Word·브라우저 matrix
- 미국 관할·영문 명세서
- 승인된 외부 AI·선행기술 provider와 전송 정책
- 파일 업로드와 사내자료 색인
- 신규 구조 자동 생성·Markush 검증
- ChemDraw round-trip
- 로그인, 권한, 다중 사용자, LAN/cloud 배포

## Remote operation baseline

- 이 Goal 시작 전에 저장소 연동 작업으로 `046c94c`가 `origin/main`에 존재했다.
- 이 Goal의 G0 시작 이후 remote push, PR, tag, release 또는 deploy를 수행하지 않았다.
- 이후에도 별도 승인 없이 remote operation을 수행하지 않는다.

## Next automatic action

1. APG-001과 APG-002 사용자 결정을 요청한다.
2. 승인 전에는 project initialization, package install 또는 구현을 시작하지 않는다.
3. 승인 후 G1 PLAN exit를 재검증하고 TASK-001 scaffold를 시작한다.
