---
name: spec-authoring
description: >-
  Use this skill when acting as ba-analyst to inspect repository docs and code,
  identify requirement ambiguities, and author atomic, dependency-ordered ticket
  specifications in .agents/tickets/backlog/ using .agents/tickets/TEMPLATE.md.
---

# Spec Authoring Skill (`ba-analyst`)

Follow this runbook to convert feature requests, bug reports, or architectural goals into verifiable SDLC tickets without touching application code.

## Steps

1. **Load Governance & Board State**
   - Read `.agents/tickets/TEMPLATE.md` and `.agents/tickets/board.json` in the active workspace.
   - **Plugin Fallback (Uninitialized Repo)**: If `.agents/tickets/TEMPLATE.md` or `.agents/tickets/board.json` does not exist yet (because `/sdlc-init` has not been run), read `resources/TEMPLATE.md` and `resources/board.template.json` from the `sdlc-init` skill directory instead, write `.agents/tickets/TEMPLATE.md` via `write_to_file`, and note in your handoff summary that `pm-manager` should run `sdlc-init/scripts/init_board.py` during triage.
   - List existing tickets across `.agents/tickets/{backlog,in-progress,qa,done}/` with `find_by_name` to determine the next sequential `TICKET-NNN` identifier.

2. **Grounded Discovery (Read-Only)**
   - Read `README.md`, `AGENTS.md`, and files under `docs/` if present.
   - Use `grep_search`, `find_by_name`, and `view_file` to locate existing modules, interfaces, and test conventions impacted by the request.
   - Check for conflicting requirements or missing external contracts (domains, endpoints, auth behavior). Never invent them.

3. **Decompose for Conflict-Free Parallelism**
   - Split broad goals into small, cohesive tickets where each ticket owns a distinct set of files (`Expected Touched Paths`).
   - Whenever two tickets must modify the same file or build upon a new interface, add the upstream ticket ID to `depends_on: ["TICKET-NNN"]` so `pm-manager` and `scripts/sdlc_workflow.py` schedule them in sequential waves rather than colliding worktrees.

4. **Write Ticket Files**
   - Create `.agents/tickets/backlog/TICKET-NNN.md` via `write_to_file` strictly matching `.agents/tickets/TEMPLATE.md`.
   - Express every Acceptance Criterion (`AC-1`, `AC-2`, ...) in testable `Given / When / Then` form.
   - Reference project verification commands from `.agents/tickets/board.json` (`{{PROJECT_TEST_CMD}}`, `{{PROJECT_LINT_CMD}}`).

5. **Validation & Handoff**
   - Re-read each created ticket with `view_file` to verify YAML frontmatter (`id`, `title`, `status: backlog`, `depends_on`, `retry_count: 0`, `max_retries: 2`).
   - Confirm zero files outside `.agents/tickets/` were written.
   - Emit the `handoff-contract.md` JSON block (`from_role: "ba-analyst"`, `to_role: "pm-manager"`, `status: "SPEC_READY"` or `"BLOCKED_ESCALATE"`).
