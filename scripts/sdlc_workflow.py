"""Dynamic Workflow script for modular multi-agent SDLC orchestration.

Compatible with Antigravity's `/run-workflow` (`run_workflow` tool).
Orchestrates the gated `BA -> PM -> Dev -> QA -> PM` pipeline sequentially
or fans out independent tickets in parallel dependency waves using isolated
`branch` Git worktrees, bounded QA-Dev retries, and structured JSON output.

Supported `Args` (passed as JSON object to `run_workflow`, read via `args`):
  - requirement (str): Feature/task prompt for `ba-analyst` when `tickets` is omitted.
  - mode (str): `"parallel"` (default; wave fan-out) or `"sequential"` (`pipeline`).
  - max_retries (int): Max QA -> Dev remediation retries per ticket (default: 2).
  - tickets (list[dict], optional): Pre-existing ticket descriptors to skip BA phase:
      `[{"id": "TICKET-001", "title": "...", "ticket_path": "...", "depends_on": []}]`
  - agent_type_mode (str): `"custom"` (default; uses `agents/<role>.md` names)
      or `"self"` (uses `"self"` while applying the role's active rules and skill).
  - dry_run (bool): When `True`, exercises workflow phases, topological wave planning,
      `parallel()` / `pipeline()` primitives, retry gates, and schema validation
      without launching live subagent turns.
"""

import json


# ---------------------------------------------------------------------------
# JSON Schemas enforcing `rules/handoff-contract.md`
# ---------------------------------------------------------------------------

VERIFICATION_CMD_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {"type": "string"},
        "exit_code": {"type": "integer"},
        "outcome": {"type": "string", "enum": ["pass", "fail", "not_run"]},
    },
    "required": ["command", "exit_code", "outcome"],
}

HANDOFF_SCHEMA = {
    "type": "object",
    "properties": {
        "ticket_id": {"type": "string"},
        "from_role": {
            "type": "string",
            "enum": ["ba-analyst", "pm-manager", "dev-engineer", "qa-verifier"],
        },
        "to_role": {
            "type": "string",
            "enum": ["pm-manager", "dev-engineer", "qa-verifier", "human"],
        },
        "status": {
            "type": "string",
            "enum": [
                "SPEC_READY",
                "IN_PROGRESS",
                "READY_FOR_QA",
                "APPROVED",
                "CHANGES_REQUESTED",
                "DONE",
                "BLOCKED_ESCALATE",
            ],
        },
        "summary": {"type": "string"},
        "modified_paths": {"type": "array", "items": {"type": "string"}},
        "verification_commands": {
            "type": "array",
            "items": VERIFICATION_CMD_SCHEMA,
        },
        "branch": {"type": "string"},
        "retry_count": {"type": "integer"},
        "failure_details": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "ticket_id",
        "from_role",
        "to_role",
        "status",
        "summary",
        "modified_paths",
        "verification_commands",
        "retry_count",
    ],
}

TICKET_DESCRIPTOR_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "title": {"type": "string"},
        "ticket_path": {"type": "string"},
        "depends_on": {"type": "array", "items": {"type": "string"}},
        "target_paths": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["id", "title", "ticket_path", "depends_on"],
}

BA_STAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "tickets": {"type": "array", "items": TICKET_DESCRIPTOR_SCHEMA},
        "handoff": HANDOFF_SCHEMA,
    },
    "required": ["tickets", "handoff"],
}

PM_BATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "board_updated": {"type": "boolean"},
        "handoffs": {"type": "array", "items": HANDOFF_SCHEMA},
    },
    "required": ["board_updated", "handoffs"],
}

ROLE_MODELS = {
    "ba-analyst": "pro",
    "pm-manager": "flash",
    "dev-engineer": "inherit",
    "qa-verifier": "pro",
}


# ---------------------------------------------------------------------------
# Topological Wave Planner & Contract Helpers
# ---------------------------------------------------------------------------

def compute_dependency_waves(tickets):
    """Partition tickets into conflict-free topological waves based on `depends_on`."""
    by_id = {t["id"]: t for t in tickets}
    remaining = set(by_id.keys())
    completed = set()
    waves = []

    for ticket_id, t in by_id.items():
        unknown = [dep for dep in t.get("depends_on", []) if dep not in by_id]
        if unknown:
            raise ValueError(
                f"Ticket {ticket_id} depends on unknown ticket(s): {unknown}"
            )

    while remaining:
        ready = sorted(
            tid
            for tid in remaining
            if all(dep in completed for dep in by_id[tid].get("depends_on", []))
        )
        if not ready:
            cycle_nodes = sorted(remaining)
            raise ValueError(
                f"Cyclic ticket dependency detected among: {cycle_nodes}"
            )
        waves.append([by_id[tid] for tid in ready])
        completed.update(ready)
        remaining.difference_update(ready)

    return waves


def validate_handoff_payload(payload):
    """Verify required fields of `rules/handoff-contract.md`."""
    required = HANDOFF_SCHEMA["required"]
    missing = [key for key in required if key not in payload]
    if missing:
        raise ValueError(f"Handoff payload missing required keys: {missing}")
    return payload


def resolve_type_name(role_name, agent_type_mode):
    if agent_type_mode == "self":
        return "self"
    return role_name


async def invoke_sdlc_role(
    role_name,
    card_title,
    prompt_body,
    schema,
    workspace_mode,
    agent_type_mode,
    dry_run=False,
    dry_run_stub=None,
):
    """Run a single SDLC stage turn via Antigravity's `agent()` primitive (or dry-run stub)."""
    if dry_run:
        log(
            f"[DRY-RUN] {card_title} | role={role_name} "
            f"model={ROLE_MODELS[role_name]} workspace={workspace_mode}"
        )
        return dry_run_stub

    full_prompt = (
        f"{card_title}\n\n"
        f"Act in your `{role_name}` SDLC role and strictly follow the active "
        f"`orchestration-protocol`, `handoff-contract`, and `workspace-governance` rules "
        f"along with your role skill (`spec-authoring`, `ticket-lifecycle`, "
        f"`worktree-implementation`, `qa-verification`, or `sdlc-init`).\n\n"
        f"{prompt_body}"
    )
    return await agent(
        prompt=full_prompt,
        schema=schema,
        role=card_title,
        type_name=resolve_type_name(role_name, agent_type_mode),
        workspace=workspace_mode,
        model=ROLE_MODELS[role_name],
    )


# ---------------------------------------------------------------------------
# Core Pipeline: BA -> PM -> Dev (worktree) -> QA (retry-bounded) -> PM
# ---------------------------------------------------------------------------

async def run_sdlc_workflow(cfg):
    mode = cfg.get("mode", "parallel")
    if mode not in ("parallel", "sequential"):
        raise ValueError(f"Invalid mode '{mode}'; expected 'parallel' or 'sequential'.")

    max_retries = int(cfg.get("max_retries", 2))
    agent_type_mode = cfg.get("agent_type_mode", "custom")
    dry_run = bool(cfg.get("dry_run", False))
    requirement = cfg.get(
        "requirement",
        "Dry-run infrastructure verification request" if dry_run else "",
    )
    preset_tickets = cfg.get("tickets")

    if not dry_run and not preset_tickets and not requirement.strip():
        raise ValueError(
            "Provide either `Args.requirement` (string) or `Args.tickets` (list)."
        )

    report = {
        "dry_run": dry_run,
        "mode": mode,
        "max_retries": max_retries,
        "requirement": requirement,
        "ba_stage": None,
        "waves": [],
        "ticket_results": [],
        "pm_closure": None,
        "escalations": [],
        "summary": {},
    }

    # -----------------------------------------------------------------------
    # Stage 1: Business Analysis (BA)
    # -----------------------------------------------------------------------
    phase("1. Business Analysis (BA)")
    if preset_tickets:
        tickets = preset_tickets
        log(f"Skipping BA authoring; using {len(tickets)} pre-supplied ticket(s).")
        report["ba_stage"] = {"skipped": True, "ticket_count": len(tickets)}
    else:
        dry_ba_stub = {
            "tickets": [
                {
                    "id": "TICKET-001",
                    "title": "Define core domain types",
                    "ticket_path": ".agents/tickets/backlog/TICKET-001.md",
                    "depends_on": [],
                    "target_paths": ["src/types.py", "tests/test_types.py"],
                },
                {
                    "id": "TICKET-002",
                    "title": "Add configuration loader",
                    "ticket_path": ".agents/tickets/backlog/TICKET-002.md",
                    "depends_on": [],
                    "target_paths": ["src/config.py", "tests/test_config.py"],
                },
                {
                    "id": "TICKET-003",
                    "title": "Wire service bootstrap",
                    "ticket_path": ".agents/tickets/backlog/TICKET-003.md",
                    "depends_on": ["TICKET-001", "TICKET-002"],
                    "target_paths": ["src/bootstrap.py", "tests/test_bootstrap.py"],
                },
            ],
            "handoff": {
                "ticket_id": "BATCH-SPEC",
                "from_role": "ba-analyst",
                "to_role": "pm-manager",
                "status": "SPEC_READY",
                "summary": "Dry-run: authored 3 dependency-ordered specs (2 parallel + 1 dependent).",
                "modified_paths": [
                    ".agents/tickets/backlog/TICKET-001.md",
                    ".agents/tickets/backlog/TICKET-002.md",
                    ".agents/tickets/backlog/TICKET-003.md",
                ],
                "verification_commands": [
                    {
                        "command": "{{PROJECT_TEST_CMD}}",
                        "exit_code": 0,
                        "outcome": "not_run",
                    }
                ],
                "branch": "",
                "retry_count": 0,
                "failure_details": [],
            },
        }
        ba_out = await invoke_sdlc_role(
            role_name="ba-analyst",
            card_title="BA: Clarify requirements & write ticket specs",
            prompt_body=(
                f"Requirement:\n{requirement}\n\n"
                "Inspect the repository and `.agents/tickets/TEMPLATE.md`, create atomic "
                "ticket files in `.agents/tickets/backlog/`, and return structured JSON "
                "listing all created tickets and your `SPEC_READY` (or `BLOCKED_ESCALATE`) handoff."
            ),
            schema=BA_STAGE_SCHEMA,
            workspace_mode="inherit",
            agent_type_mode=agent_type_mode,
            dry_run=dry_run,
            dry_run_stub=dry_ba_stub,
        )
        validate_handoff_payload(ba_out["handoff"])
        report["ba_stage"] = ba_out
        tickets = ba_out["tickets"]
        log(
            f"BA completed with status={ba_out['handoff']['status']} "
            f"({len(tickets)} ticket(s))."
        )

        if ba_out["handoff"]["status"] == "BLOCKED_ESCALATE":
            report["escalations"].append(ba_out["handoff"])
            report["summary"] = {
                "total_tickets": len(tickets),
                "done": 0,
                "escalated": 1,
                "skipped": len(tickets),
            }
            return report

    # -----------------------------------------------------------------------
    # Stage 2: PM Triage & Topological Wave Scheduling
    # -----------------------------------------------------------------------
    phase("2. PM Triage & Scheduling")
    waves = compute_dependency_waves(tickets)
    report["waves"] = [[t["id"] for t in wave] for wave in waves]
    log(
        f"Computed {len(waves)} dependency wave(s) in '{mode}' mode: "
        f"{report['waves']}"
    )

    dry_pm_triage_stub = {
        "board_updated": True,
        "handoffs": [
            {
                "ticket_id": t["id"],
                "from_role": "pm-manager",
                "to_role": "dev-engineer",
                "status": "IN_PROGRESS",
                "summary": f"Dry-run: validated {t['id']} and scheduled for implementation.",
                "modified_paths": [
                    f".agents/tickets/in-progress/{t['id']}.md",
                    ".agents/tickets/board.json",
                ],
                "verification_commands": [],
                "branch": f"ticket/{t['id'].lower()}",
                "retry_count": 0,
                "failure_details": [],
            }
            for t in tickets
        ],
    }
    pm_triage = await invoke_sdlc_role(
        role_name="pm-manager",
        card_title="PM: Validate dependencies & initialize ticket board",
        prompt_body=(
            f"Tickets to register and schedule:\n{json.dumps(tickets, indent=2)}\n\n"
            f"Computed dependency waves: {json.dumps(report['waves'])}\n"
            "Validate ticket frontmatter, register all tickets in `.agents/tickets/board.json`, "
            "move Wave 1 ready tickets from `backlog/` to `in-progress/`, and return `IN_PROGRESS` handoffs."
        ),
        schema=PM_BATCH_SCHEMA,
        workspace_mode="inherit",
        agent_type_mode=agent_type_mode,
        dry_run=dry_run,
        dry_run_stub=dry_pm_triage_stub,
    )
    for h in pm_triage["handoffs"]:
        validate_handoff_payload(h)

    # -----------------------------------------------------------------------
    # Stage 3: Dev (isolated worktree) -> QA (independent verifier + retries)
    # -----------------------------------------------------------------------
    phase("3. Development & QA Verification")
    approved_ids = set()

    async def execute_ticket_dev_qa(ticket):
        tid = ticket["id"]
        title = ticket["title"]
        ticket_branch = f"ticket/{tid.lower()}"
        history = []
        prior_failures = []

        for attempt in range(max_retries + 1):
            # 3a. Dev Engineer in mandatory isolated Git worktree (`workspace="branch"`)
            dry_dev_stub = {
                "ticket_id": tid,
                "from_role": "dev-engineer",
                "to_role": "qa-verifier",
                "status": "READY_FOR_QA",
                "summary": f"Dry-run: implemented {tid} ({title}) in isolated branch worktree.",
                "modified_paths": ticket.get("target_paths", [f"src/{tid.lower()}.py"]),
                "verification_commands": [
                    {
                        "command": "{{PROJECT_TEST_CMD}}",
                        "exit_code": 0,
                        "outcome": "pass",
                    }
                ],
                "branch": ticket_branch,
                "retry_count": attempt,
                "failure_details": [],
            }
            remediation_note = (
                f"\nPrior QA failure_details to fix (retry {attempt}/{max_retries}):\n"
                f"{json.dumps(prior_failures, indent=2)}\n"
                if prior_failures
                else ""
            )
            dev_handoff = await invoke_sdlc_role(
                role_name="dev-engineer",
                card_title=f"Dev [{tid}] (attempt {attempt + 1}/{max_retries + 1})",
                prompt_body=(
                    f"Implement ticket `{tid}` ({title}) at `{ticket['ticket_path']}`.\n"
                    f"Use isolated Git branch `{ticket_branch}`, write unit tests, commit cleanly, "
                    f"and return a `READY_FOR_QA` handoff payload.{remediation_note}"
                ),
                schema=HANDOFF_SCHEMA,
                workspace_mode="branch",
                agent_type_mode=agent_type_mode,
                dry_run=dry_run,
                dry_run_stub=dry_dev_stub,
            )
            validate_handoff_payload(dev_handoff)
            history.append(dev_handoff)

            if dev_handoff["status"] == "BLOCKED_ESCALATE":
                log(f"[{tid}] Dev reported blocker; escalating to human.")
                return {
                    "ticket_id": tid,
                    "final_status": "BLOCKED_ESCALATE",
                    "attempts": attempt + 1,
                    "branch": dev_handoff.get("branch", ticket_branch),
                    "handoffs": history,
                }

            # 3b. Independent QA Verifier (`model="pro"`, read-only audit)
            dry_qa_stub = {
                "ticket_id": tid,
                "from_role": "qa-verifier",
                "to_role": "pm-manager",
                "status": "APPROVED",
                "summary": f"Dry-run: verified acceptance criteria and tests for {tid}.",
                "modified_paths": [],
                "verification_commands": [
                    {
                        "command": "{{PROJECT_TEST_CMD}}",
                        "exit_code": 0,
                        "outcome": "pass",
                    },
                    {
                        "command": "{{PROJECT_LINT_CMD}}",
                        "exit_code": 0,
                        "outcome": "pass",
                    },
                ],
                "branch": dev_handoff.get("branch", ticket_branch),
                "retry_count": attempt,
                "failure_details": [],
            }
            qa_handoff = await invoke_sdlc_role(
                role_name="qa-verifier",
                card_title=f"QA [{tid}] (attempt {attempt + 1}/{max_retries + 1})",
                prompt_body=(
                    f"Independently verify ticket `{tid}` (`{ticket['ticket_path']}`).\n"
                    f"Incoming dev-engineer handoff:\n{json.dumps(dev_handoff, indent=2)}\n\n"
                    "Audit every acceptance criterion, inspect the candidate branch diff without "
                    "modifying files, run test/lint verification commands, and return either "
                    "`APPROVED` (to `pm-manager`) or `CHANGES_REQUESTED` (to `dev-engineer`)."
                ),
                schema=HANDOFF_SCHEMA,
                workspace_mode="inherit",
                agent_type_mode=agent_type_mode,
                dry_run=dry_run,
                dry_run_stub=dry_qa_stub,
            )
            validate_handoff_payload(qa_handoff)
            history.append(qa_handoff)

            if qa_handoff["status"] == "APPROVED":
                log(f"[{tid}] QA APPROVED on attempt {attempt + 1}.")
                return {
                    "ticket_id": tid,
                    "final_status": "APPROVED",
                    "attempts": attempt + 1,
                    "branch": dev_handoff.get("branch", ticket_branch),
                    "handoffs": history,
                }

            prior_failures = qa_handoff.get("failure_details") or [qa_handoff["summary"]]
            log(
                f"[{tid}] QA returned {qa_handoff['status']} "
                f"(attempt {attempt + 1}/{max_retries + 1})."
            )

        log(f"[{tid}] Exhausted max_retries={max_retries}; escalating to human.")
        return {
            "ticket_id": tid,
            "final_status": "BLOCKED_ESCALATE",
            "attempts": max_retries + 1,
            "branch": ticket_branch,
            "handoffs": history,
        }

    if mode == "sequential":
        ordered_tickets = [t for wave in waves for t in wave]

        async def run_sequential_item(ticket):
            unmet = [
                dep for dep in ticket.get("depends_on", []) if dep not in approved_ids
            ]
            if unmet:
                log(f"[{ticket['id']}] Skipping because upstream dependency failed: {unmet}")
                return {
                    "ticket_id": ticket["id"],
                    "final_status": "SKIPPED_DEPENDENCY_FAILED",
                    "attempts": 0,
                    "branch": "",
                    "handoffs": [],
                }
            res = await execute_ticket_dev_qa(ticket)
            if res["final_status"] == "APPROVED":
                approved_ids.add(ticket["id"])
            return res

        seq_results = await pipeline(ordered_tickets, run_sequential_item)
        report["ticket_results"].extend(seq_results)
    else:
        for wave_index, wave_tickets in enumerate(waves, start=1):
            runnable = []
            for t in wave_tickets:
                unmet = [
                    dep for dep in t.get("depends_on", []) if dep not in approved_ids
                ]
                if unmet:
                    log(
                        f"Wave {wave_index}: skipping {t['id']} due to failed upstream {unmet}"
                    )
                    report["ticket_results"].append(
                        {
                            "ticket_id": t["id"],
                            "final_status": "SKIPPED_DEPENDENCY_FAILED",
                            "attempts": 0,
                            "branch": "",
                            "handoffs": [],
                        }
                    )
                else:
                    runnable.append(t)

            if not runnable:
                continue

            log(
                f"Wave {wave_index}: fanning out {len(runnable)} independent ticket(s) "
                f"in parallel worktrees: {[t['id'] for t in runnable]}"
            )
            wave_results = await parallel(runnable, execute_ticket_dev_qa)
            for res in wave_results:
                report["ticket_results"].append(res)
                if res["final_status"] == "APPROVED":
                    approved_ids.add(res["ticket_id"])

    # -----------------------------------------------------------------------
    # Stage 4: PM Closure & Final Board Sync
    # -----------------------------------------------------------------------
    phase("4. PM Closure & Summary")
    dry_pm_close_stub = {
        "board_updated": True,
        "handoffs": [
            {
                "ticket_id": r["ticket_id"],
                "from_role": "pm-manager",
                "to_role": "human",
                "status": "DONE" if r["final_status"] == "APPROVED" else "BLOCKED_ESCALATE",
                "summary": (
                    f"Dry-run: closed {r['ticket_id']} in done/."
                    if r["final_status"] == "APPROVED"
                    else f"Dry-run: escalated {r['ticket_id']} for human review."
                ),
                "modified_paths": [
                    f".agents/tickets/done/{r['ticket_id']}.md"
                    if r["final_status"] == "APPROVED"
                    else f".agents/tickets/in-progress/{r['ticket_id']}.md",
                    ".agents/tickets/board.json",
                ],
                "verification_commands": [],
                "branch": r.get("branch", ""),
                "retry_count": max(0, r.get("attempts", 1) - 1),
                "failure_details": [],
            }
            for r in report["ticket_results"]
        ],
    }
    pm_closure = await invoke_sdlc_role(
        role_name="pm-manager",
        card_title="PM: Close approved tickets & sync board.json",
        prompt_body=(
            "Finalize ticket states on `.agents/tickets/` based on QA outcomes:\n"
            f"{json.dumps(report['ticket_results'], indent=2)}\n\n"
            "Move `APPROVED` tickets to `.agents/tickets/done/` (`status: DONE`), keep "
            "`BLOCKED_ESCALATE` tickets in `in-progress/` with escalation notes in "
            "`## 6. Handoff Log`, update `.agents/tickets/board.json`, and return final handoffs."
        ),
        schema=PM_BATCH_SCHEMA,
        workspace_mode="inherit",
        agent_type_mode=agent_type_mode,
        dry_run=dry_run,
        dry_run_stub=dry_pm_close_stub,
    )
    for h in pm_closure["handoffs"]:
        validate_handoff_payload(h)
        if h["status"] == "BLOCKED_ESCALATE":
            report["escalations"].append(h)

    report["pm_closure"] = pm_closure
    report["summary"] = {
        "total_tickets": len(tickets),
        "done": sum(1 for r in report["ticket_results"] if r["final_status"] == "APPROVED"),
        "escalated": sum(
            1 for r in report["ticket_results"] if r["final_status"] == "BLOCKED_ESCALATE"
        ),
        "skipped": sum(
            1
            for r in report["ticket_results"]
            if r["final_status"] == "SKIPPED_DEPENDENCY_FAILED"
        ),
    }
    log(f"SDLC workflow finished: {json.dumps(report['summary'])}")
    return report


_workflow_args = globals().get("args") or {}
_final_report = await run_sdlc_workflow(_workflow_args)
print(json.dumps(_final_report, indent=2))
