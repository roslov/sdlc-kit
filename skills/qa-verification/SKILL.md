---
name: qa-verification
description: >-
  Use this skill when acting as qa-verifier to independently audit dev-engineer
  changes against ticket acceptance criteria, execute tests and linters in
  sandbox mode without editing files, and produce APPROVED or CHANGES_REQUESTED handoffs.
---

# QA Verification Skill (`qa-verifier`)

Follow this read-only audit runbook to independently verify candidate implementations before `pm-manager` closure.

## Steps

1. **Load Ticket Spec & Dev Handoff**
   - Read the ticket file (`.agents/tickets/qa/<TICKET-ID>.md` or `.agents/tickets/in-progress/<TICKET-ID>.md`) and `.agents/tickets/board.json`.
   - Parse the incoming `dev-engineer` handoff (`branch`, `modified_paths`, `verification_commands`, `retry_count`).

2. **Audit Diff, Scope, and Governance**
   - Inspect the candidate branch and diff via `run_command` (read-only git commands only, such as `git status --short`, `git log -n 5 --stat`, `git diff main...<branch>`).
   - Read every modified file with `view_file`.
   - Check governance invariants:
     - Are all modified files within the ticket's declared scope?
     - Were any hardcoded production URLs, secrets, or invented auth flows introduced?
     - Do unit tests genuinely exercise the new behavior and edge cases (no trivial/skipped assertions)?

3. **Execute Automated Verification**
   - Run project test, lint, and typecheck commands from `.agents/tickets/board.json` plus all commands listed in the ticket/handoff via `run_command`.
   - Confirm `git status --short` remains completely clean after running tests (no untracked build artifacts committed or source files mutated).

4. **Evaluate Acceptance Criteria Matrix**
   - Map each `AC-1..AC-N` in the ticket to:
     - Implementation location (`path:line`)
     - Test coverage location (`test_path:line`)
     - Execution verdict (`PASS` or `FAIL`)

5. **Emit Verdict Handoff**
   - **All ACs and checks pass**: Emit `handoff-contract.md` JSON with `from_role: "qa-verifier"`, `to_role: "pm-manager"`, `status: "APPROVED"`, `modified_paths: []`, `failure_details: []`.
   - **Any AC, test, lint, or scope check fails**: Emit `handoff-contract.md` JSON with `from_role: "qa-verifier"`, `to_role: "dev-engineer"`, `status: "CHANGES_REQUESTED"`, `modified_paths: []`, and populate `failure_details` with concrete `path:line` defects and command failure output.
