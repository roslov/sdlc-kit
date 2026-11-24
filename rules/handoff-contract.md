---
trigger: always_on
description: "Required inter-agent handoff payload contract (ticket ID, summary, modified paths, verification commands, status, retry count, and failure details)."
---

# Subagent Handoff Contract

Every handoff between `ba-analyst`, `pm-manager`, `dev-engineer`, `qa-verifier`, and any parent orchestrator (`/run-workflow`, `/swarm`, or `invoke_subagent`) must return a structured payload containing all required fields below.

## 1. Required Output Fields

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `ticket_id` | `string` | Yes | Canonical ticket identifier (e.g., `TICKET-001`). |
| `from_role` | `string` | Yes | Emitting role: `ba-analyst`, `pm-manager`, `dev-engineer`, or `qa-verifier`. |
| `to_role` | `string` | Yes | Target role: `pm-manager`, `dev-engineer`, `qa-verifier`, or `human`. |
| `status` | `string` | Yes | One of: `SPEC_READY`, `IN_PROGRESS`, `READY_FOR_QA`, `APPROVED`, `CHANGES_REQUESTED`, `DONE`, `BLOCKED_ESCALATE`. |
| `summary` | `string` | Yes | Concise 1–4 sentence summary of completed work, state transition, or audit verdict. |
| `modified_paths` | `string[]` | Yes | Repository-relative paths created, edited, or moved (`[]` for read-only `qa-verifier`). |
| `verification_commands` | `object[]` | Yes | Commands executed (or prescribed by BA/PM): `[{"command": "...", "exit_code": 0, "outcome": "pass\|fail\|not_run"}]`. |
| `branch` | `string` | No | Isolated Git branch / worktree ref used by `dev-engineer` (e.g., `ticket/TICKET-001-auth-spec` or `""`). |
| `retry_count` | `integer` | Yes | Current QA remediation attempt (`0` on initial pass; increments on each `CHANGES_REQUESTED`). |
| `failure_details` | `string[]` | No | Actionable failed acceptance criteria, failing test names, or blocking questions (`[]` when passing). |

## 2. Canonical JSON Payload

Dynamic workflows (`scripts/sdlc_workflow.py`) validate handoffs against this JSON shape, and subagents/swarm workers must emit a fenced `json` block matching it at the end of their final response:

```json
{
  "ticket_id": "TICKET-001",
  "from_role": "dev-engineer",
  "to_role": "qa-verifier",
  "status": "READY_FOR_QA",
  "summary": "Implemented schema validator and unit tests in isolated worktree branch.",
  "modified_paths": [
    "src/validator.py",
    "tests/test_validator.py"
  ],
  "verification_commands": [
    {
      "command": "{{PROJECT_TEST_CMD}}",
      "exit_code": 0,
      "outcome": "pass"
    }
  ],
  "branch": "ticket/TICKET-001-schema-validator",
  "retry_count": 0,
  "failure_details": []
}
```

## 3. Handoff Validation Rules

1. **Reject Incomplete Handoffs**: `pm-manager` and `qa-verifier` must reject any `READY_FOR_QA` handoff missing `modified_paths` or a passing `verification_commands` entry (unless project test commands are still unconfigured placeholders, which must be explicitly noted).
2. **Immutable Audit Trail**: When `pm-manager` transitions a ticket directory (`backlog/` -> `in-progress/` -> `qa/` -> `done/`), append a brief entry to the ticket's `## Handoff Log` recording timestamp, `from_role -> to_role`, `status`, and `retry_count`.
3. **Actionable QA Rejections**: Any `CHANGES_REQUESTED` payload from `qa-verifier` must populate `failure_details` with exact file/line references or command stderr excerpts so `dev-engineer` can remediate deterministically.
