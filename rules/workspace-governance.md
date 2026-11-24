---
trigger: always_on
description: "Workspace governance, scope discipline, configuration placeholder safety, and coding/testing invariants for all SDLC agents."
---

# Workspace Governance & Coding Standards

## 1. Environment & Configuration Safety

- **Never Invent Production Secrets or Endpoints**: Do not fabricate production domains, API URLs, OAuth/authentication flows, cloud project IDs, or credentials. Keep unconfigured values as explicit `{{PLACEHOLDER}}` tokens and surface blocking decisions to the human user.
- **Preserve Existing Work**: Inspect target files and `git status` before editing. Never revert, overwrite, or delete unrelated changes.
- **Tool Allowlist Discipline**: Subagents in `agents/*.md` must declare only valid Antigravity tool names (`view_file`, `write_to_file`, `replace_file_content`, `grep_search`, `find_by_name`, `run_command`).

## 2. Role & Write Boundaries

- **`ba-analyst`**: May create or edit files **only** under `.agents/tickets/`. Zero application source or test edits; zero shell execution (`commandExecutionPolicy: off`).
- **`pm-manager`**: May create, edit, or relocate files **only** under `.agents/tickets/` (and invoke optional configured MCP tracker tools). Never edits application source code.
- **`dev-engineer`**: Edits application source and test files strictly within the active ticket's declared scope inside an isolated Git worktree (`branch` mode). Does not move tickets to `done/`.
- **`qa-verifier`**: Read-only over repository files; runs test suites, typecheckers, and linters in `sandbox` mode. Never edits source files or fixes defects directly.

## 3. Coding & Verification Standards

- **Atomic Ticket Scope**: Every code change must trace to an acceptance criterion in `.agents/tickets/<state>/<TICKET-ID>.md`. Out-of-scope improvements belong in a follow-up backlog ticket.
- **Required Verification Placeholders** (configure in `.agents/tickets/board.json` once application stack is initialized):
  - Test suite: `{{PROJECT_TEST_CMD}}`
  - Linter / formatter check: `{{PROJECT_LINT_CMD}}`
  - Typechecker / static analysis: `{{PROJECT_TYPECHECK_CMD}}`
- **Deterministic Tests**: Unit tests added by `dev-engineer` must run offline inside the terminal sandbox without external network calls or live third-party services.
