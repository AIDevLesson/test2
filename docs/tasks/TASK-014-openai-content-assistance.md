# TASK-014 — OpenAI 청구항·명세서 문장 보조

- Status: Done
- Scope: 서버 측 OpenAI Responses API 어댑터, 공개·합성 입력 게이트, 기존 근거/anti-fabrication 검증 유지
- Excluded: 선행기술 검색, 파일 업로드, 미공개 발명정보 외부 전송, 원격 push/deploy

## 구현

- `PATENTPILOT_AI_PROVIDER=openai`와 두 outbound 플래그 및 API 키가 모두 있어야 활성화
- 제목이 `[공개]`, `[합성]`, `[PUBLIC]`, `[SYNTHETIC]` 중 하나로 시작하는 입력만 OpenAI로 전송
- 서버에서만 Responses API를 호출하고 키·payload·응답을 로그에 남기지 않음
- 모델이 근거 앵커를 제거하거나 허용되지 않은 기술·수치·법률 내용을 추가하면 생성 실패
- 청구항은 기존 보수적 근거 생성·지원 검증을 유지

## 검증

- Ruff, strict mypy 통과
- backend 전체: 834 passed, 1 skipped
- 실제 OpenAI 호출과 실제 사건 데이터 전송은 수행하지 않음
