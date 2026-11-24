---
trigger: always_on
description: "Mandatory multi-agent SDLC pipeline order (BA -> PM -> Dev -> QA -> PM), retry/escalation bounds, and Git worktree isolation rules."
---

# SDLC Orchestration Protocol

All multi-agent feature, bugfix, and refactoring work in this repository follows a gated five-step pipeline. Skipping verification gates or sharing mutable working trees across concurrent implementation agents is prohibited.

## 1. Staged Pipeline Order

```text
BA (ba-analyst) -> PM (pm-manager) -> Dev (dev-engineer) -> QA (qa-verifier) -> PM (pm-manager)
```

1. **Business Analysis (`ba-analyst`)**: Inspects codebase/docs, surfaces blocking ambiguities, and writes atomic ticket specs using `.agents/tickets/TEMPLATE.md` into `.agents/tickets/backlog/` (`status: SPEC_READY`). Never edits source code.
2. **PM Triage & Dispatch (`pm-manager`)**: Validates ticket completeness and `depends_on` DAG ordering, updates `.agents/tickets/board.json`, moves ready tickets from `backlog/` to `in-progress/` (`status: IN_PROGRESS`), and dispatches `dev-engineer`.
3. **Implementation (`dev-engineer`)**: Implements only the scoped ticket inside an isolated Git worktree (`workspace: "branch"`), writes unit tests, runs verification commands, commits cleanly to the ticket branch, and emits `READY_FOR_QA`.
4. **Independent Verification (`qa-verifier`)**: Audits diffs and executes automated test/lint commands (`{{PROJECT_TEST_CMD}}`, `{{PROJECT_LINT_CMD}}`) without modifying source files. Emits either `APPROVED` (for `pm-manager` closure) or `CHANGES_REQUESTED` (routed back to `dev-engineer` via orchestrator/PM).
5. **PM Closure (`pm-manager`)**: Upon `APPROVED` verification and branch landing/merge readiness, transitions the ticket from `qa/` to `done/` (`status: DONE`), updates `.agents/tickets/board.json`, and optionally syncs `{{MCP_TRACKER_SERVER}}`.

## 2. Retry Limits & Human Escalation

- **Max QA Retry Cycles (`MAX_QA_RETRIES = 2`)**: A ticket may cycle through `Dev -> QA -> Dev` remediation at most **2 retries** (up to **3 total implementation passes**).
- **Escalation Trigger**: Give `dev-engineer` the exact structured `failure_details` from `qa-verifier` on each retry. If `qa-verifier` still returns `CHANGES_REQUESTED` when `retry_count >= 2`—or if any agent encounters missing credentials, undefined production endpoints, or conflicting requirements—stop automated retries immediately.
- **Escalation Action**: Transition status to `BLOCKED_ESCALATE`, record the diagnostic summary in the ticket's Handoff Log, keep the ticket out of `done/`, and escalate to the human user.

## 3. Mandatory Git Worktree Isolation

- **Parallel `dev-engineer` Execution**: Every `dev-engineer` task—especially when fanning out multiple independent tickets concurrently—**must** run in an isolated Git worktree (`Workspace: "branch"` in `invoke_subagent`, `workspace="branch"` in `/run-workflow`, or `workspace:"branch"` / `"share"` in `/swarm`).
- **Branch Naming Convention**: Use `ticket/<TICKET-ID>-<slug>` (for example, `ticket/TICKET-001-input-validation`).
- **No Concurrent Shared Writes**: Two implementation agents must never edit files in the same working copy or touch overlapping file paths in the same wave without an explicit `depends_on` edge.
- **Land Before Cleanup**: Killing a subagent or swarm worker deletes its temporary worktree. Always ensure changes are committed and merged/cherry-picked (or patch-verified) before terminating a `branch` worker.
