"""Check that the regression suite catches a deliberate break in every guarded behavior.

For each claimed feature and guardrail this script makes one targeted source edit, runs
the full test suite, records whether a test failed (CAUGHT) or the suite still passed
(SURVIVED), and restores the original file. Every SURVIVED row is a behavior that could
silently disappear. Run it before a release and after any change to src/.

Requires the Firestore emulator (FIRESTORE_EMULATOR_HOST) and Playwright Chromium, the
same as the full suite. It edits files under src/ while running; do not edit in parallel.

    uv run --locked python scripts/check_regression_guards.py [OUTPUT_JSON] [ID ...]
"""

# ruff: noqa: E501  (mutation targets are exact source lines and must stay verbatim)

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src/campus_reuse_desk"

MUTATIONS: list[tuple[str, str, str, tuple[tuple[str, str], ...]]] = [
    (
        "G1",
        "Guardrail: session expiry",
        "web/auth.py",
        (("if grant is None or grant.expires_at <= datetime.now(UTC):", "if grant is None:"),),
    ),
    (
        "G2",
        "Guardrail: CSRF on browser writes",
        "web/auth.py",
        (("if not header.isascii() or not compare_digest(header, csrf_for(token)):", "if False:"),),
    ),
    (
        "G3",
        "Guardrail: intake rate limit",
        "web/api/service.py",
        (("if count >= 12:", "if count >= 10**9:"),),
    ),
    (
        "G4",
        "Guardrail: past-deadline intake rejected",
        "web/api/service.py",
        (("if command.setup_deadline <= self.workflow.clock():", "if False:"),),
    ),
    (
        "G5",
        "Guardrail: requester owns case",
        "workflow/service.py",
        (("and actor.actor_id == case.owner_id", "and True"),),
    ),
    (
        "G6",
        "Guardrail: operator department scope",
        "workflow/service.py",
        (
            (
                "if request.operator_id != actor.actor_id or request.department not in actor.departments:",
                "if False:",
            ),
        ),
    ),
    (
        "G7",
        "Guardrail: reviewer role required",
        "workflow/service.py",
        (
            (
                "_role(actor, Role.REVIEWER)\n        case_id = key(case_id)\n        result_base",
                "case_id = key(case_id)\n        result_base",
            ),
        ),
    ),
    (
        "G8",
        "Guardrail: assigned reviewer only",
        "workflow/service.py",
        (
            (
                'if actor.actor_id != case.assignment.reviewer_id:\n                raise _missing()\n            path = f"review_decisions',
                'if False:\n                raise _missing()\n            path = f"review_decisions',
            ),
        ),
    ),
    (
        "G9",
        "Guardrail: Hermes tool allowlist",
        "orchestration/tools.py",
        (("if name not in TOOL_INPUTS:", "if False:"),),
    ),
    (
        "G10",
        "Guardrail: tool-call cap per run",
        "orchestration/tools.py",
        (("self.calls > 24", "self.calls > 10**9"),),
    ),
    (
        "G11",
        "Guardrail: HTML autoescape in console",
        "console/routes.py",
        (
            (
                'templates = Jinja2Templates(directory=ROOT / "templates")',
                'templates = Jinja2Templates(directory=ROOT / "templates")\n    templates.env.autoescape = False',
            ),
        ),
    ),
    (
        "G12",
        "Injection mitigation: request title kept out of model context",
        "orchestration/tools.py",
        (('"kind": case.kind,', '"kind": case.kind,\n                "title": case.title,'),),
    ),
    (
        "F1a",
        "Agentic RAG: search budget enforced",
        "workflow/service.py",
        (("if case.decision_search_count >= self.policy_search_limit:", "if False:"),),
    ),
    (
        "F1b",
        "Agentic RAG: index/policy version check",
        "workflow/service.py",
        (
            (
                "if any(active.evidence.get(row.evidence_id) != row.citation() for row in evidence):",
                "if False:",
            ),
        ),
    ),
    (
        "F1c",
        "Agentic RAG: citation verification",
        "workflow/validation.py",
        (
            (
                "    if len(citations) != len(proposal.citations) or any(\n        policy.evidence.get(evidence_id) != citation for evidence_id, citation in citations.items()\n    ):",
                "    if False:",
            ),
        ),
    ),
    (
        "F1d",
        "Agentic RAG: required evidence present",
        "workflow/validation.py",
        (
            (
                "if missing_evidence := facts.required_evidence - citations.keys():",
                "if missing_evidence := set():",
            ),
        ),
    ),
    (
        "F2a",
        "Planning: setup-deadline check",
        "workflow/validation.py",
        (("if ready_at > event.setup_deadline:", "if False:"),),
    ),
    (
        "F2b",
        "Planning: cart-before-furniture precedence",
        "workflow/validation.py",
        (("if not set(resource.requires_prior).issubset(collected):", "if False:"),),
    ),
    (
        "F2c",
        "Planning: capacity / no double-booking",
        "workflow/validation.py",
        (
            (
                "if pending > 0 and pending + others > facts.resources[resource_id].capacity:",
                "if False:",
            ),
        ),
    ),
    (
        "F2d",
        "Planning: handoff fits pickup window",
        "workflow/validation.py",
        (("if last_finish > stop.window.end:", "if False:"),),
    ),
    (
        "F2e",
        "Planning: excess quantity",
        "workflow/validation.py",
        (("if any(counts[key] > need.quantity for key, need in needs.items()):", "if False:"),),
    ),
    (
        "F2f",
        "Planning: incomplete bundle",
        "workflow/validation.py",
        (
            (
                'raise conflict("INCOMPLETE_BUNDLE", "The required equipment bundle is incomplete.")',
                "pass",
            ),
        ),
    ),
    (
        "F2g",
        "Planning: pickup already passed",
        "workflow/validation.py",
        (("if stop.window.start < data.now:", "if False:"),),
    ),
    (
        "F2h",
        "Planning: stale approval reopens planning",
        "workflow/service.py",
        (
            (
                '"state": "replanning",\n                            "search_count": 0,',
                '"state": "awaiting_review",\n                            "search_count": 0,',
            ),
        ),
    ),
    (
        "F3a",
        "HITL: stale revision blocked",
        "workflow/service.py",
        (
            (
                'if not current:\n                    raise conflict("STALE_REVISION"',
                'if False:\n                    raise conflict("STALE_REVISION"',
            ),
        ),
    ),
    (
        "F3b",
        "HITL: decision-ID replay returns recorded result",
        "workflow/service.py",
        (
            (
                "                    )\n                return existing.result\n",
                "                    )\n",
            ),
        ),
    ),
    (
        "F3c",
        "HITL: decision ID bound to one action",
        "workflow/service.py",
        (
            (
                'raise conflict(\n                        "DECISION_ID_CONFLICT"',
                'return existing.result\n                    raise conflict(\n                        "DECISION_ID_CONFLICT"',
            ),
        ),
    ),
    (
        "F3d",
        "HITL: operator confirmation expiry",
        "workflow/service.py",
        (
            (
                '            if now >= row.expires_at:\n                row = row.model_copy(update={"state": "expired"})',
                '            if False:\n                row = row.model_copy(update={"state": "expired"})',
            ),
        ),
    ),
    (
        "F3e",
        "HITL: operator must answer the exact asset and window",
        "workflow/service.py",
        (
            (
                "if (command.asset_id, command.window_start) != (row.asset_id, row.window.start):",
                "if False:",
            ),
        ),
    ),
]

MUTATIONS.append(
    (
        "G13",
        "Injection mitigation: inventory notes kept out of stock offers",
        "adapters/availability.py",
        (
            (
                "    signal: tuple[Id, Id] | None = None\n    ready_if_final",
                "    signal: tuple[Id, Id] | None = None\n"
                "    inventory_note: str | None = None\n    ready_if_final",
            ),
            (
                "            signal=resource.signal,\n        )",
                "            signal=resource.signal,\n"
                "            inventory_note=resource.inventory_note,\n        )",
            ),
        ),
    )
)


def main() -> int:
    args = sys.argv[1:]
    out = Path(args.pop(0)) if args and args[0].endswith(".json") else None
    only = set(args)
    uv = shutil.which("uv")
    if uv is None:
        print("uv is not on PATH", file=sys.stderr)
        return 2
    if subprocess.run(["git", "diff", "--quiet", "--", "src"], cwd=ROOT).returncode != 0:
        print("src/ has uncommitted changes; commit or stash them first", file=sys.stderr)
        return 2
    command = [uv, "run", "--locked", "python", "-m", "pytest", "-x", "-q"]
    command += ["-p", "no:cacheprovider", "--no-header"]
    results = []
    for mid, area, rel, edits in MUTATIONS:
        if only and mid not in only:
            continue
        path = SRC / rel
        original = path.read_text(encoding="utf-8")
        mutated = original
        counts = [original.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            results.append({"id": mid, "area": area, "status": f"BAD TARGET {counts}"})
            print(mid, "BAD TARGET", counts, flush=True)
            continue
        for old, new in edits:
            mutated = mutated.replace(old, new)
        try:
            path.write_text(mutated, encoding="utf-8")
            started = time.monotonic()
            run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=900)
            output = run.stdout + run.stderr
            failed = re.findall(r"^(?:FAILED|ERROR) (\S+)", output, re.M)
            status = "CAUGHT" if run.returncode != 0 else "SURVIVED"
            results.append(
                {
                    "id": mid,
                    "area": area,
                    "status": status,
                    "caught_by": failed[:1],
                    "seconds": round(time.monotonic() - started),
                }
            )
            print(f"{mid:5} {status:8} {area} {failed[:1]}", flush=True)
        finally:
            path.write_text(original, encoding="utf-8")
    caught = sum(row["status"] == "CAUGHT" for row in results)
    print(f"{caught}/{len(results)} deliberate breaks caught")
    if out is not None:
        out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0 if caught == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
