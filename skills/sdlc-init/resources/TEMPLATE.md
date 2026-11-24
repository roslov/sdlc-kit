---
id: TICKET-000
title: "{{SHORT_DESCRIPTIVE_TITLE}}"
status: backlog
priority: P2
depends_on: []
assigned_to: unassigned
branch: ""
retry_count: 0
max_retries: 2
external_ref: "{{MCP_ISSUE_KEY_OPTIONAL}}"
created_at: "YYYY-MM-DDTHH:MM:SSZ"
updated_at: "YYYY-MM-DDTHH:MM:SSZ"
---

# [TICKET-000] {{SHORT_DESCRIPTIVE_TITLE}}

## 1. Context & Problem Statement
Describe the user or technical requirement, citing relevant repository files or documentation inspected by `ba-analyst`.

## 2. Scope
### In Scope
- Concrete deliverable 1 (target module/path)
- Concrete deliverable 2 (unit/integration tests)

### Out of Scope
- Explicit non-goals to prevent scope creep

## 3. Acceptance Criteria
- [ ] **AC-1**: Given `<precondition>`, when `<action>`, then `<observable outcome>`.
- [ ] **AC-2**: Unit tests cover both happy path and edge/error cases.
- [ ] **AC-3**: Verification commands pass cleanly in sandbox mode.

## 4. Target Paths & Verification Commands
- **Expected Touched Paths**:
  - `{{PATH_1}}`
- **Verification Commands**:
  - `{{PROJECT_TEST_CMD}}`
  - `{{PROJECT_LINT_CMD}}`

## 5. Open Questions / Blockers
- None (if blocking decisions exist, set status to `BLOCKED_ESCALATE` and ask the user before moving to `in-progress`).

## 6. Handoff Log
| Timestamp (UTC) | Transition | Status | Retry | Summary |
| :--- | :--- | :--- | :--- | :--- |
| YYYY-MM-DDTHH:MM:SSZ | `ba-analyst -> pm-manager` | `SPEC_READY` | 0 | Initial ticket specification created in `backlog/`. |
