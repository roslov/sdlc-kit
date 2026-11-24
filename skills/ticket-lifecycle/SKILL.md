---
name: ticket-lifecycle
description: >-
  Use this skill when acting as pm-manager to validate ticket dependencies,
  move tickets across .agents/tickets/{backlog,in-progress,qa,done}/, update
  .agents/tickets/board.json, enforce retry limits, and sync optional MCP trackers.
---

# Ticket Lifecycle Skill (`pm-manager`)

Follow this procedure to maintain deterministic state across `.agents/tickets/` and coordinate handoffs between `ba-analyst`, `dev-engineer`, and `qa-verifier`.

## State Transition Matrix

| Current Folder | Event / Incoming Handoff | Condition | Target Folder | Outgoing `to_role` |
| :--- | :--- | :--- | :--- | :--- |
| `backlog/` | `SPEC_READY` | All `depends_on` in `done/`, no blockers | `in-progress/` | `dev-engineer` |
| `in-progress/` | `READY_FOR_QA` | `modified_paths` & `branch` present | `qa/` | `qa-verifier` |
| `qa/` | `CHANGES_REQUESTED` | `retry_count < max_retries` (default `2`) | `in-progress/` | `dev-engineer` |
| `qa/` | `CHANGES_REQUESTED` | `retry_count >= max_retries` | `in-progress/` | `human` (`BLOCKED_ESCALATE`) |
| `qa/` | `APPROVED` | All ACs verified by `qa-verifier` | `done/` | `human` / orchestrator (`DONE`) |

## Steps

1. **Inspect Current Board (and Auto-Bootstrap if Missing)**
   - Check whether `.agents/tickets/board.json` exists in the active workspace. If missing (for example, first run via an installed plugin), execute `python3 <sdlc-init-skill-dir>/scripts/init_board.py --workspace .` via `run_command` to scaffold `.agents/tickets/` idempotently before proceeding.
   - Read `.agents/tickets/board.json` and scan `.agents/tickets/{backlog,in-progress,qa,done}/` using `find_by_name`.
   - Verify no ticket violates `depends_on` ordering before moving it into `in-progress/`.

2. **Apply Ticket Transition**
   - Update YAML frontmatter (`status`, `assigned_to`, `branch`, `retry_count`, `updated_at`) and append a row to `## 6. Handoff Log` using `replace_file_content`.
   - Relocate the ticket Markdown file to its new state directory via `run_command`:
     `mv .agents/tickets/<old_state>/<TICKET-ID>.md .agents/tickets/<new_state>/<TICKET-ID>.md`

3. **Synchronize `board.json`**
   - Update `columns` (`backlog`, `in-progress`, `qa`, `done` arrays) and `tickets[<TICKET-ID>]` metadata in `.agents/tickets/board.json` via `write_to_file` or `replace_file_content`.
   - Validate JSON syntax via `run_command`:
     `python3 -m json.tool .agents/tickets/board.json > /dev/null`

4. **Optional MCP Issue Tracker Sync**
   - Read `project.mcp_tracker` in `.agents/tickets/board.json`.
   - Only if `"enabled": true` and `"server_name"` is replaced with a live configured MCP server (such as `github` or `atlassian-mcp-server`), mirror status updates to `external_ref`. Otherwise skip external calls cleanly.

5. **Validation & Handoff**
   - Confirm the ticket file exists in exactly one state folder (`find .agents/tickets -name "<TICKET-ID>.md"`).
   - Emit the `handoff-contract.md` JSON payload.
