#!/usr/bin/env python3
"""Idempotent initializer for `<workspace>/.agents/tickets/board.json`.

Used by the `/sdlc-init` skill (and `pm-manager` preflight) when running the
SDLC multi-agent kit across repositories as an Antigravity plugin.
"""

import argparse
import json
import os
from pathlib import Path
import shutil


PLACEHOLDERS = {
    "name": "{{PROJECT_NAME}}",
    "test": "{{PROJECT_TEST_CMD}}",
    "lint": "{{PROJECT_LINT_CMD}}",
    "typecheck": "{{PROJECT_TYPECHECK_CMD}}",
    "mcp_server": "{{MCP_TRACKER_SERVER}}",
    "mcp_key": "{{MCP_TRACKER_PROJECT_KEY}}",
}


def is_placeholder(value):
    return (
        not value
        or (isinstance(value, str) and value.strip().startswith("{{") and value.strip().endswith("}}"))
    )


def detect_node_commands(ws: Path):
    pkg_file = ws / "package.json"
    if not pkg_file.is_file():
        return None
    try:
        pkg = json.loads(pkg_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    if (ws / "pnpm-lock.yaml").is_file():
        run_prefix, test_cmd_default = "pnpm", "pnpm test"
    elif (ws / "yarn.lock").is_file():
        run_prefix, test_cmd_default = "yarn", "yarn test"
    elif (ws / "bun.lockb").is_file() or (ws / "bun.lock").is_file():
        run_prefix, test_cmd_default = "bun run", "bun test"
    else:
        run_prefix, test_cmd_default = "npm run", "npm test"

    cmds = {}
    raw_test = scripts.get("test", "")
    if raw_test and "no test specified" not in raw_test.lower():
        cmds["test"] = test_cmd_default
    if "lint" in scripts:
        cmds["lint"] = f"{run_prefix} lint"
    if "typecheck" in scripts:
        cmds["typecheck"] = f"{run_prefix} typecheck"
    elif "check-types" in scripts:
        cmds["typecheck"] = f"{run_prefix} check-types"
    elif (ws / "tsconfig.json").is_file():
        cmds["typecheck"] = "npx tsc --noEmit"

    return {
        "stack": "node",
        "project_name": pkg.get("name") if isinstance(pkg.get("name"), str) else None,
        "commands": cmds,
    }


def detect_python_commands(ws: Path):
    pyproject = ws / "pyproject.toml"
    has_py = any(
        (ws / marker).exists()
        for marker in ("pyproject.toml", "pytest.ini", "setup.cfg", "requirements.txt")
    )
    if not has_py:
        return None

    py_text = pyproject.read_text(encoding="utf-8") if pyproject.is_file() else ""
    cmds = {}
    if (ws / "pytest.ini").is_file() or "pytest" in py_text or (ws / "tests").is_dir():
        cmds["test"] = "pytest"
    if (ws / "ruff.toml").is_file() or (ws / ".ruff.toml").is_file() or "[tool.ruff" in py_text:
        cmds["lint"] = "ruff check ."
    elif (ws / ".flake8").is_file():
        cmds["lint"] = "flake8"
    if (ws / "mypy.ini").is_file() or "[tool.mypy" in py_text:
        cmds["typecheck"] = "mypy ."
    elif (ws / "pyrightconfig.json").is_file() or "[tool.pyright" in py_text:
        cmds["typecheck"] = "pyright"

    return {"stack": "python", "project_name": None, "commands": cmds}


def detect_go_commands(ws: Path):
    if not (ws / "go.mod").is_file():
        return None
    has_golangci = (ws / ".golangci.yml").is_file() or (ws / ".golangci.yaml").is_file()
    return {
        "stack": "go",
        "project_name": None,
        "commands": {
            "test": "go test ./...",
            "lint": "golangci-lint run" if has_golangci else "test -z \"$(gofmt -l .)\"",
            "typecheck": "go vet ./...",
        },
    }


def detect_rust_commands(ws: Path):
    if not (ws / "Cargo.toml").is_file():
        return None
    return {
        "stack": "rust",
        "project_name": None,
        "commands": {
            "test": "cargo test",
            "lint": "cargo clippy -- -D warnings",
            "typecheck": "cargo check",
        },
    }


def detect_workspace_defaults(ws: Path):
    for detector in (
        detect_node_commands,
        detect_python_commands,
        detect_go_commands,
        detect_rust_commands,
    ):
        found = detector(ws)
        if found is not None:
            return found
    return {"stack": "unconfigured", "project_name": None, "commands": {}}


def build_board(existing, template, ws: Path, args, detected):
    board = json.loads(json.dumps(existing if existing is not None else template))
    project = board.setdefault("project", {})
    commands = project.setdefault("commands", {})
    mcp = project.setdefault("mcp_tracker", {})

    inferred_name = args.project_name or detected.get("project_name") or ws.name
    if args.force or is_placeholder(project.get("name")):
        if inferred_name:
            project["name"] = inferred_name

    for key, cli_val in (
        ("test", args.test_cmd),
        ("lint", args.lint_cmd),
        ("typecheck", args.typecheck_cmd),
    ):
        candidate = cli_val or detected["commands"].get(key)
        if cli_val is not None:
            commands[key] = cli_val
        elif candidate and (args.force or is_placeholder(commands.get(key))):
            commands[key] = candidate
        else:
            commands.setdefault(key, PLACEHOLDERS[key])

    if args.disable_mcp:
        mcp["enabled"] = False
    if args.mcp_server is not None:
        mcp["server_name"] = args.mcp_server
        if not args.disable_mcp and not is_placeholder(args.mcp_server):
            mcp["enabled"] = True
    else:
        mcp.setdefault("server_name", PLACEHOLDERS["mcp_server"])

    if args.mcp_project_key is not None:
        mcp["project_key"] = args.mcp_project_key
    else:
        mcp.setdefault("project_key", PLACEHOLDERS["mcp_key"])

    mcp.setdefault("enabled", False)

    # Always preserve existing Kanban columns and ticket records
    cols = board.setdefault("columns", {})
    for col in ("backlog", "in-progress", "qa", "done"):
        cols.setdefault(col, [])
    board.setdefault("tickets", {})
    return board


def collect_unresolved(board):
    unresolved = []
    proj = board.get("project", {})
    if is_placeholder(proj.get("name")):
        unresolved.append("project.name")
    for k in ("test", "lint", "typecheck"):
        if is_placeholder(proj.get("commands", {}).get(k)):
            unresolved.append(f"project.commands.{k}")
    mcp = proj.get("mcp_tracker", {})
    if mcp.get("enabled"):
        if is_placeholder(mcp.get("server_name")):
            unresolved.append("project.mcp_tracker.server_name")
        if is_placeholder(mcp.get("project_key")):
            unresolved.append("project.mcp_tracker.project_key")
    return unresolved


def main():
    parser = argparse.ArgumentParser(
        description="Initialize or update <workspace>/.agents/tickets/board.json idempotently."
    )
    parser.add_argument("--workspace", default=os.getcwd(), help="Target repository root")
    parser.add_argument("--project-name", default=None, help="Project name override")
    parser.add_argument("--test-cmd", default=None, help="Test suite command override")
    parser.add_argument("--lint-cmd", default=None, help="Lint command override")
    parser.add_argument("--typecheck-cmd", default=None, help="Typecheck command override")
    parser.add_argument("--mcp-server", default=None, help="MCP tracker server name")
    parser.add_argument("--mcp-project-key", default=None, help="MCP tracker project/repo key")
    parser.add_argument("--disable-mcp", action="store_true", help="Disable MCP tracker sync")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite non-placeholder project settings (always preserves tickets/columns)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    args = parser.parse_args()

    ws = Path(args.workspace).resolve()
    skill_root = Path(__file__).resolve().parent.parent
    board_tpl_path = skill_root / "resources" / "board.template.json"
    ticket_tpl_src = skill_root / "resources" / "TEMPLATE.md"

    template = json.loads(board_tpl_path.read_text(encoding="utf-8"))
    tickets_dir = ws / ".agents" / "tickets"
    board_path = tickets_dir / "board.json"
    ticket_tpl_dst = tickets_dir / "TEMPLATE.md"

    existing = None
    if board_path.is_file():
        existing = json.loads(board_path.read_text(encoding="utf-8"))

    detected = detect_workspace_defaults(ws)
    merged_board = build_board(existing, template, ws, args, detected)
    unresolved = collect_unresolved(merged_board)

    created_paths = []
    if not args.dry_run:
        for state in ("backlog", "in-progress", "qa", "done"):
            state_dir = tickets_dir / state
            state_dir.mkdir(parents=True, exist_ok=True)
            gitkeep = state_dir / ".gitkeep"
            if not gitkeep.exists():
                gitkeep.write_text("", encoding="utf-8")
                created_paths.append(str(gitkeep.relative_to(ws)))

        if args.force or not ticket_tpl_dst.is_file():
            shutil.copyfile(ticket_tpl_src, ticket_tpl_dst)
            created_paths.append(str(ticket_tpl_dst.relative_to(ws)))

        tmp_board = board_path.with_suffix(".json.tmp")
        tmp_board.write_text(json.dumps(merged_board, indent=2) + "\n", encoding="utf-8")
        tmp_board.replace(board_path)
        if existing is None:
            created_paths.append(str(board_path.relative_to(ws)))

    summary = {
        "status": "dry_run" if args.dry_run else "initialized",
        "workspace": str(ws),
        "board_path": str(board_path),
        "preserved_existing_board": existing is not None,
        "detected_stack": detected["stack"],
        "project": merged_board["project"],
        "unresolved_placeholders": unresolved,
        "created_paths": created_paths,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
