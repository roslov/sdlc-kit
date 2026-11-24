---
name: worktree-implementation
description: >-
  Use this skill when acting as dev-engineer to implement a single scoped ticket
  inside an isolated Git worktree (branch workspace mode), write unit tests,
  execute sandbox verification commands, and package a READY_FOR_QA handoff.
---

# Worktree Implementation Skill (`dev-engineer`)

Follow this procedure to implement scoped tickets safely without cross-agent file collisions.

## Steps

1. **Verify Worktree & Branch Isolation**
   - Run `git status --short --branch && git worktree list` via `run_command`.
   - Ensure you are working on a dedicated ticket branch (`ticket/<TICKET-ID>-<short-slug>`) rather than committing directly onto shared `main`:
     `git checkout -B ticket/<TICKET-ID>-<short-slug>`

2. **Review Ticket & Prior QA Feedback**
   - Read `.agents/tickets/in-progress/<TICKET-ID>.md` (or the ticket path supplied in your brief) and `.agents/tickets/board.json`.
   - If `retry_count > 0`, read every item in `failure_details` from `qa-verifier` before editing files.
   - Confirm no unresolved `Open Questions / Blockers` require inventing production domains, endpoints, or auth behavior; if blocked, stop and emit `BLOCKED_ESCALATE`.

3. **Implement Scoped Changes & Unit Tests**
   - Inspect target modules and existing test suites using `view_file` and `grep_search`.
   - Apply minimal, idiomatic edits strictly within ticket scope using `write_to_file` and `replace_file_content`.
   - Add or update offline-runnable unit tests covering every Acceptance Criterion (`AC-1..AC-N`) plus error/edge cases.

4. **Execute Verification Suite**
   - Run the commands configured in `.agents/tickets/board.json` (`project.commands.test`, `project.commands.lint`, `project.commands.typecheck`) and any ticket-specific test commands via `run_command`.
   - Record the exact command string, integer exit code, and `pass` / `fail` outcome for each check. Fix any failing test or lint error before proceeding.

5. **Commit Cleanly & Emit Handoff**
   - Inspect `git status --short` and `git diff --name-only` to verify no stray temporary files or out-of-scope edits exist.
   - Stage and commit ticket changes locally on `ticket/<TICKET-ID>-<short-slug>` (never `git push` unless explicitly instructed by the user).
   - Emit the `handoff-contract.md` JSON block (`from_role: "dev-engineer"`, `to_role: "qa-verifier"`, `status: "READY_FOR_QA"`).
