# SDLC Team Kit (`sdlc-kit`)

Modular multi-agent Software Development Life Cycle (`BA -> PM -> Dev -> QA -> PM`) plugin for **Google Antigravity CLI (`agy`)** and the Antigravity App.

## Plugin Layout

| Component | Path | Purpose |
| :--- | :--- | :--- |
| **Manifest** | `plugin.json` | Plugin metadata, starter prompts, and icon configuration (`assets/logo.svg`). |
| **Subagents** | `agents/*.md` | Role-isolated subagents (`ba-analyst`, `pm-manager`, `dev-engineer`, `qa-verifier`) with explicit tool allowlists and sandbox policies. |
| **Rules** | `rules/*.md` | Always-on governance (`orchestration-protocol.md`, `handoff-contract.md`, `workspace-governance.md`). |
| **Skills** | `skills/*/SKILL.md` | Slash/on-demand runbooks (`sdlc-init`, `spec-authoring`, `ticket-lifecycle`, `worktree-implementation`, `qa-verification`). |
| **Board Templates** | `skills/sdlc-init/resources/` | Starter `board.template.json` and `TEMPLATE.md` materialized into each target repo's `.agents/tickets/` by `init_board.py`. |
| **Workflow Script** | `scripts/sdlc_workflow.py` | Deterministic `/run-workflow` Python orchestrator supporting sequential pipelines and parallel dependency-wave fan-out. |

---

## Validate & Install

```bash
# Validate plugin manifest, agents, rules, skills, and scripts strictly
agy plugin validate --strict .

# Install into ~/.gemini/config/plugins/sdlc-kit
agy plugin install .

# Verify installation
agy plugin list
```

---

## Step 1: Initialize `.agents/tickets/board.json` in a Target Repo

Because the installed plugin is shared across all projects while ticket state and test commands are repository-specific, initialize `.agents/tickets/board.json` inside each target project by running:

```prompt
/sdlc-init
```

`skills/sdlc-init/scripts/init_board.py`:
- Auto-detects `test`, `lint`, and `typecheck` commands from `package.json`, `pyproject.toml`, `go.mod`, or `Cargo.toml` without inventing endpoints or URLs.
- Creates `<target-repo>/.agents/tickets/{backlog,in-progress,qa,done}/.gitkeep`, `TEMPLATE.md`, and `board.json`.
- Preserves existing tickets and Kanban columns on subsequent runs.
- **Automatic Fallback**: If `/sdlc-init` was not run beforehand, `pm-manager` automatically runs `init_board.py` during triage, and `ba-analyst` falls back to `skills/sdlc-init/resources/TEMPLATE.md`.

### Placeholders in `<target-repo>/.agents/tickets/board.json`

| Placeholder | Purpose |
| :--- | :--- |
| `{{PROJECT_NAME}}` | Repository/service name (auto-filled from manifest or directory name by `/sdlc-init`). |
| `{{PROJECT_TEST_CMD}}` | Automated unit/integration test command (e.g., `pytest`, `npm test`, `go test ./...`). |
| `{{PROJECT_LINT_CMD}}` | Linter/formatter check command (e.g., `ruff check .`, `npm run lint`). |
| `{{PROJECT_TYPECHECK_CMD}}` | Static typecheck command (e.g., `mypy .`, `npx tsc --noEmit`). |
| `{{MCP_TRACKER_SERVER}}` | Optional MCP server name: bare name (`github`, `atlassian-mcp-server`) for `~/.gemini/config/mcp_config.json`, or `sdlc-kit_<server>` if bundled in this plugin's `mcp_config.json`. |
| `{{MCP_TRACKER_PROJECT_KEY}}` | Target GitHub `owner/repo` or Jira project key when `mcp_tracker.enabled` is `true`. |

---

## Step 2: Run Orchestration Modes

| Mode | Command | Best For | Workspace Isolation | Verification |
| :--- | :--- | :--- | :--- | :--- |
| **Dynamic Workflow** | `/run-workflow` | Deterministic `BA -> PM -> Dev -> QA -> PM` pipelines and parallel ticket waves with JSON Schema handoffs | `workspace="branch"` per `dev-engineer` | Scripted `qa-verifier` loop (`max_retries: 2`) |
| **Swarm** | `/swarm` | Interactive parallel execution across disjoint modules where workers coordinate live via `@mentions` | `workspace:"share"` or `"branch"` for authors; `inherit` for verifier | Dedicated `@qa-verifier` worker on the board |
| **Teamwork** | `/teamwork` | Long-horizon, multi-milestone initiatives (hours/days, migrations, full-system builds; paid plans) | Dedicated `~/teamwork_projects/{PROJECT_NAME}` with exclusive file ownership | `Critic`, `Challenger`, `Auditor`, and `Success Auditor` milestone gates |

### 1. Deterministic Staged Pipelines (`/run-workflow`)

Use `scripts/sdlc_workflow.py` (located at `~/.gemini/config/plugins/sdlc-kit/scripts/sdlc_workflow.py` once installed) to run topological `depends_on` waves, isolated `branch` worktrees per `dev-engineer`, up to `2` automated `QA -> Dev` retries, and structured JSON reporting:

```prompt
/run-workflow Run ~/.gemini/config/plugins/sdlc-kit/scripts/sdlc_workflow.py in parallel mode (max_retries=2) for: "<describe multi-part feature>"
```

Sequential mode (`mode: "sequential"`) or dry-run validation (`dry_run: true`):

```prompt
/run-workflow Run ~/.gemini/config/plugins/sdlc-kit/scripts/sdlc_workflow.py with Args {"mode": "sequential", "requirement": "<describe bugfix or feature>"}
```

> **CLI Monitoring**: Press `Ctrl+O` to expand the workflow phase tree, `/tasks` (`Ctrl+T`) to open agent conversations, `Alt+J` to jump to pending approvals, or `Ctrl+K` for fast-path approval. Pass `"agent_type_mode": "self"` in `Args` if a CLI version restricts workflow `type_name` lookup to `mainAgent: true` agents.

### 2. Parallel Shared-Board Execution (`/swarm`)

Use `/swarm` when tasks split across independent modules and workers coordinate on a live shared board:

```prompt
/swarm Coordinate our SDLC roles on the board for "<feature goal>":
1. Spawn `ba` (inherit workspace and session/Orchestrator model) to write non-overlapping ticket specs in `.agents/tickets/backlog/` and `@mention` `pm` with `[done]`.
2. Spawn `pm` (inherit workspace and session/Orchestrator model) to initialize/update `.agents/tickets/board.json`, move ready tickets to `in-progress/`, and dispatch independent slices.
3. Spawn one `dev-<slice>` worker per independent ticket using `workspace:"branch"` (or `"share"`), assigning exclusive file ownership and requiring commits on `ticket/<TICKET-ID>` before posting `@qa-verifier [done]` with its handoff JSON.
4. Spawn `qa-verifier` (inherit workspace and session/Orchestrator model, read-only over source) to audit diffs and run tests for every `#seq` handoff, posting `@dev-<slice>` on `CHANGES_REQUESTED` (max 2 retries) or `@pm` on `APPROVED` so `pm` closes the ticket in `done/` and notifies `@coordinator [done]`.
```

- **`@mention` discipline**: Wake only the single next peer (`@qa-verifier check #6`); reference posts by `#seq`; merge verified branches before `swarm{action:"kill"}`; view live via `/swarm board` (`Alt+S`).

### 3. Long-Horizon Multi-Milestone Work (`/teamwork`)

Use `/teamwork` (paid plans) for multi-milestone migrations or greenfield subsystems:

```prompt
/teamwork Build <system/migration goal> across phased milestones, following workspace-governance rules and requiring full unit/integration test verification at every milestone gate.
```

Starts with a Phase 1 scoping interview, executes in `~/teamwork_projects/{PROJECT_NAME}` with exclusive file ownership, and enforces `Critic`, `Challenger`, `Auditor`, and `Success Auditor` gates at each milestone.
