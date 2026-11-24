---
name: sdlc-init
description: >-
  Initialize or update a target repository's .agents/tickets/board.json,
  TEMPLATE.md, and Kanban state folders. Use when setting up the SDLC plugin in
  a new workspace, configuring test/lint/MCP settings, or invoking /sdlc-init.
---

# SDLC Workspace Board Initializer (`/sdlc-init`)

Each repository maintains its own `.agents/tickets/board.json` and ticket directories (`backlog/`, `in-progress/`, `qa/`, `done/`). Follow these steps to bootstrap or update a workspace idempotently without losing existing tickets.

## Steps

1. **Preview Stack Detection (`--dry-run`)**
   Run `scripts/init_board.py` (resolved relative to this `SKILL.md` directory) against the active workspace root:
   ```bash
   python3 <this-skill-dir>/scripts/init_board.py --workspace . --dry-run
   ```
   Inspect `detected_stack`, `project.commands`, and `unresolved_placeholders` in the JSON output.

2. **Resolve Ambiguities Without Guessing**
   - Do **not** invent test commands, production URLs, or MCP project keys.
   - If `unresolved_placeholders` lists `project.commands.*` and the repository has a custom build tool (e.g., `Makefile`, `justfile`, Bazel), check those files with `view_file` or ask the user which test/lint commands to record.
   - For optional MCP issue syncing (`--mcp-server` and `--mcp-project-key`):
     - Use the bare server name (e.g., `github` or `atlassian-mcp-server`) if configured in `~/.gemini/config/mcp_config.json`.
     - Use `<plugin-name>_<server-name>` (e.g., `sdlc-kit_github`) if the MCP server is bundled inside the plugin's own `mcp_config.json`.

3. **Materialize `.agents/tickets/`**
   Execute the initializer (pass `--force` only when intentionally replacing previously configured commands; existing `columns` and `tickets` are always preserved):
   ```bash
   python3 <this-skill-dir>/scripts/init_board.py \
     --workspace . \
     [--project-name "<name>"] \
     [--test-cmd "<cmd>"] \
     [--lint-cmd "<cmd>"] \
     [--typecheck-cmd "<cmd>"] \
     [--mcp-server "<server>" --mcp-project-key "<owner/repo-or-key>"]
   ```

4. **Verify**
   Confirm `.agents/tickets/board.json` parses cleanly and state directories exist:
   ```bash
   python3 -m json.tool .agents/tickets/board.json > /dev/null && ls -la .agents/tickets
   ```
