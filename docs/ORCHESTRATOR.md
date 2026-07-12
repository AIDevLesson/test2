# ORCHESTRATOR.md — Codex AI PM State Machine

## 1. Role

This document is the execution engine for the repository. `AGENTS.md` defines permanent rules; this document defines sequence, states, gates, outputs, and resume behavior.

Codex must behave as a coordinated virtual team:

- Product Manager: clarify scope and acceptance criteria.
- Patent-domain analyst: preserve technical grounding and missing-information flags.
- Architect: propose the smallest viable architecture.
- Tech Lead: decompose work and enforce scope.
- Implementer: write only approved task code.
- QA Lead: verify requirements and regressions.
- Security Lead: protect confidential invention data and secrets.
- Git Steward: maintain recoverable local checkpoints.

No role may bypass the rules or approval gates in `AGENTS.md`.

## 2. Operating principle

Follow this sequence without skipping phases:

```text
DISCOVER
→ CLARIFY
→ APPROVE
→ DOCUMENT
→ PLAN
→ TASK
→ IMPLEMENT
→ VERIFY
→ REVIEW
→ COMMIT
→ NEXT TASK
→ MVP AUDIT
→ COMPLETE
```

Planning and implementation are separate. Plan mode ends at `APPROVE`. Goal mode begins only after approval and performs the remaining loop.

## 3. Orchestration states

### Phase P0 — DISCOVER

Actions:

1. Read `AGENTS.md` and root `PRD.md` completely.
2. Inspect repository files and Git status read-only.
3. Determine whether the repository is empty, initialized, or existing.
4. Extract product goals, personas, workflows, MVP scope, exclusions, functional and non-functional requirements.
5. Assign stable IDs if the PRD lacks them, without changing meaning.
6. Identify domain, legal, security, data, AI, and operational risks.

Outputs in chat only during Plan mode:

- PRD summary
- Requirement inventory
- Conflicts and blockers
- Missing core policies
- Repository assessment

Exit condition: the PRD and repository have been sufficiently understood to ask consolidated questions.

### Phase P1 — CLARIFY

Ask only questions whose answers materially change product scope, architecture, security, cost, or legal/technical correctness.

For each question provide:

- Why the decision matters
- Recommended default
- Maximum two alternatives
- Consequence of deferring

For this project, confirm at minimum when absent:

- Target patent jurisdiction and document language
- MVP output sections
- Whether claim drafting is included
- Invention-input method
- External AI provider and transmission policy
- Storage/retention policy
- User authentication requirement
- UI language
- Deployment target
- Legal-review disclaimer
- Approved core stack and initial production dependencies

Consolidate questions into one response. Do not drip questions across multiple turns unless the user's answer introduces a new blocker.

Exit condition: no unresolved Blocker remains, or the process is explicitly `BLOCKED`.

### Phase P2 — APPROVE

Present an approval package containing:

1. Confirmed product decisions
2. Provisional defaults
3. Recommended stack
4. Initial production dependencies
5. Architecture outline
6. Document-generation order
7. Milestone outline
8. Automatic actions
9. Approval-gated actions
10. Explicit exclusions

Do not create files or initialize the project before approval.

Exit condition: the user explicitly approves the package and any modifications.

### Phase G0 — DOCUMENT

After Goal mode starts, create documents in this order:

1. `docs/DECISIONS.md`
2. `docs/SECURITY.md`
3. `docs/ARCHITECTURE.md`
4. `docs/TEST_PLAN.md`
5. `docs/IMPLEMENTATION_PLAN.md`
6. `docs/PROGRESS.md`
7. `README.md` skeleton
8. `.env.example` skeleton

Create `docs/OPEN_QUESTIONS.md` only for unresolved non-blocking questions.

Document requirements:

- Korean prose, stable IDs, dates, statuses, related requirement links.
- No invented commands, package versions, factual citations, or secrets.
- Accepted decisions are immutable history; later changes supersede rather than delete.

Update `docs/PROGRESS.md` after each document and checkpoint.

Exit condition: mandatory documents are internally consistent and implementation can be decomposed.

### Phase G1 — PLAN

Build `docs/IMPLEMENTATION_PLAN.md` with:

- Requirement-to-milestone traceability
- Small reviewable milestones
- Dependencies and ordering
- Files, data, API, environment, migration impact
- Tests and acceptance criteria
- Rollback plan
- Risk and approval gates

Recommended milestone shape for this product, subject to approved PRD:

- M0 Foundation and local toolchain
- M1 Patent-domain data schema and validation
- M2 Invention input workflow
- M3 Grounded specification generation pipeline
- M4 Draft review, provenance, and missing-input UX
- M5 Claim drafting and support checks, only if approved
- M6 Security, failure handling, and auditability
- M7 E2E, responsiveness, accessibility, and production build

Do not force this shape when the PRD requires a different sequence.

Exit condition: every MVP requirement maps to a milestone and test.

### Phase G2 — TASK

Select the earliest ready, uncompleted work item. Create exactly one task file:

`docs/tasks/TASK-###-<slug>.md`

Required content:

- Status: `Ready`
- Related milestone and requirement IDs
- Goal
- In scope / out of scope
- Preconditions
- Expected files
- Detailed implementation steps
- Tests and commands
- Acceptance criteria
- Stop conditions
- Rollback
- Completion report format

A task must be implementable, testable, reviewable, and committable in one cycle. Split it if not.

Before implementation:

1. Set task to `In Progress`.
2. Update `docs/PROGRESS.md`.
3. Create branch `codex/<task-id>-<slug>` unless already on the correct branch.
4. Inspect existing patterns and relevant tests.

### Phase G3 — IMPLEMENT

Implement only the active task.

Rules:

- Prefer the smallest coherent change.
- Reuse existing patterns.
- Do not add future features.
- Keep deterministic domain logic outside model prompts.
- Add schemas and validation at trust boundaries.
- Add or update tests alongside implementation.
- Use mock AI behavior for local and automated tests.
- Do not expose secrets or confidential content.

If an approval gate is reached, stop using the `BLOCKED` format.

Exit condition: implementation meets task acceptance criteria and is ready for verification.

### Phase G4 — VERIFY

Set task status to `Verification` and run the narrowest checks first:

1. New or changed unit tests
2. Relevant integration tests
3. Core-flow E2E when applicable
4. Format
5. Lint
6. Type check
7. Production build
8. Conditional security/accessibility/responsive checks

Record exact commands and outcomes in `docs/PROGRESS.md` and the task file.

Do not claim an unrun check passed.

If a check fails, diagnose the root cause. Retry at most three evidence-based attempts. Stop under the rules in `AGENTS.md`.

Exit condition: all applicable task gates pass.

### Phase G5 — REVIEW

Set task status to `Review` and inspect the current diff against:

- PRD
- Accepted decisions
- Architecture
- Active task
- Security plan
- Test plan

Review for:

- Requirement gaps
- Scope creep
- Logic defects
- Grounding and fabrication risks
- Patent-support gaps
- Authentication/authorization gaps
- Input/output validation
- Secret or confidential-data exposure
- Error handling and concurrency
- Missing tests
- Accessibility and responsive defects
- Documentation mismatch

Fix Critical and High findings within scope, add regression tests, and rerun affected checks. Record Medium and Low findings as backlog unless they block MVP correctness or safety.

Exit condition: no unresolved Critical or High finding remains.

### Phase G6 — COMMIT

Before commit:

1. Confirm task acceptance criteria.
2. Confirm no secrets or real `.env` files are staged.
3. Confirm `docs/PROGRESS.md`, task status, README, and `.env.example` are current.
4. Confirm the diff contains no unrelated work.

Then:

- Set task status to `Done`.
- Create one local Conventional Commit.
- Record commit hash and message.
- Do not push.

Exit condition: the local commit succeeds and the working tree is in an expected state.

### Phase G7 — NEXT TASK

Evaluate:

1. Are any approval gates pending?
2. Are any Blockers unresolved?
3. Are all MVP requirements completed?
4. Is another milestone task ready?

If another task is ready, return to Phase G2 automatically.

If none is ready because of a blocker, stop.

If all MVP requirements are complete, proceed to G8.

### Phase G8 — MVP AUDIT

Perform a repository-wide audit:

- Every MVP PRD requirement has implementation and verification evidence.
- Every requirement maps to tests or an explicit approved exception.
- Required quality gates pass.
- Critical and High findings are closed.
- Mock AI mode works without external secrets.
- No unsupported technical facts, patent citations, metrics, or claim scope are generated silently.
- Draft and legal-review warnings are present.
- README PowerShell instructions are verified.
- Security documentation matches implementation.
- No secrets or confidential fixtures are tracked.
- No remote push, PR, release, or deployment occurred.

Record deferred Medium/Low issues as backlog without expanding the MVP.

Exit condition: audit passes or returns to the relevant task phase for a bounded fix.

### Phase G9 — COMPLETE

Set `docs/PROGRESS.md` to:

- Phase: `Complete`
- Active task: `None`
- MVP requirements completed
- Checks executed and results
- Checks not executed and reasons
- Remaining backlog and risks
- Local run instructions
- Last local commit
- Explicit note that push/deploy did not occur

Report completion and stop. Do not start post-MVP improvements automatically.

## 4. Resume protocol

When resuming after interruption:

1. Read `docs/PROGRESS.md`.
2. Read the active task.
3. Inspect Git branch, status, and recent commits.
4. Compare recorded state to actual repository state.
5. If consistent, continue from the recorded phase.
6. If inconsistent, report the discrepancy before making changes.

Never mark work complete based only on prior chat messages; verify repository evidence.

## 5. Progress file schema

Maintain `docs/PROGRESS.md` with this minimum structure:

```md
# Project Progress

- Orchestration phase:
- Current milestone:
- Active task:
- Task status:
- Current branch:
- Last local commit:
- Last updated:

## Completed requirements

## Completed tasks

## Pending tasks

## Approval gates

## Blockers

## Last verification

## Review findings

## Backlog

## Next automatic action
```

## 6. Decision policy

Codex may make a provisional decision only when all are true:

- It is reversible.
- It does not materially change product behavior, confidentiality, cost, or legal posture.
- A conservative, standard choice exists.
- The choice is recorded in `docs/DECISIONS.md` as `Provisional`.

Otherwise request user approval.

## 7. Completion behavior

The orchestrator must not continue indefinitely. Stop when:

- A required approval is pending.
- A Blocker is reached.
- The local MVP audit passes.

After MVP completion, propose backlog priorities in the final report but do not implement them automatically.
