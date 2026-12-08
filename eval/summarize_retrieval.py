"""Validate paired retrieval traces and reproduce the benchmark tables."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MODES = {"full": "Full Hermes", "one_pass": "One pass"}


def load_results(path: Path) -> dict[str, Any]:
    """Reject incomplete, mixed-input, or duplicated trial series."""
    data: dict[str, Any] = json.loads(path.read_bytes())
    assert data["completed_utc"], "The evaluation is still running."
    assert data["arm_limits"] == {"full": 4, "one_pass": 1}
    for file, expected in data["inputs_sha256"].items():
        contents = (ROOT / file).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(contents).hexdigest() == expected, f"Input changed: {file}"
    spec = json.loads((ROOT / "eval/fixtures/retrieval-v1.json").read_bytes())
    assert data["fixture_version"] == spec["version"]
    planned = {
        (repeat, scenario["name"], mode)
        for repeat in range(1, data["repeats_per_scenario_and_mode"] + 1)
        for scenario in spec["scenarios"]
        for mode in MODES
    }
    actual = Counter((row["repeat"], row["scenario"], row["mode"]) for row in data["attempts"])
    assert actual == Counter(planned), "Missing or duplicated trial in the paired series."
    assert len({row["case_id"] for row in data["attempts"]}) == len(planned)
    follow_up = {scenario["name"]: scenario["needs_follow_up"] for scenario in spec["scenarios"]}
    for row in data["attempts"]:
        assert row["needs_follow_up"] == follow_up[row["scenario"]]
        counts = [0]
        for event in row["trace"]:
            if event["kind"] == "approval_blocked":
                counts.append(0)
            elif event["kind"] == "retrieval_completed":
                counts[-1] += 1
        assert counts == row["searches_per_decision"]
        assert all(count <= data["arm_limits"][row["mode"]] for count in counts)
        assert row["sessions"] and all(
            session["model"] == data["model"] and session["api_calls"] > 0
            for session in row["sessions"]
        )
        commits = sum(event["kind"] == "loan_committed" for event in row["trace"])
        assert commits == (1 if row["receipt"] else 0)
        if row["success"]:
            assert row["state"] == "committed" and row["receipt"] and all(row["checks"].values())
        else:
            assert commits == 0 and row["before"] == row["after"]
    return data


def _measure(values: list[int]) -> str:
    if not values:
        return "—"
    low, middle, high = min(values) / 1000, median(values) / 1000, max(values) / 1000
    return f"{middle:.2f} ({low:.2f}–{high:.2f})"


def _token_measure(sessions: list[dict[str, Any]], field: str) -> str:
    values = [session[field] for session in sessions if session.get(field) is not None]
    return f"{median(values):,.0f} ({min(values):,}–{max(values):,})" if values else "—"


def render(data: dict[str, Any]) -> str:
    """Format task success, planning-time variation, token usage and paired outcomes."""
    rows = data["attempts"]
    scopes = [
        ("All scenarios", rows),
        ("Follow-up required", [row for row in rows if row["needs_follow_up"]]),
        ("Ordinary chairs", [row for row in rows if row["scenario"] == "ordinary_chairs"]),
        (
            "Allocation contention",
            [row for row in rows if row["scenario"] == "allocation_contention"],
        ),
        (
            "Coordinated recovery",
            [row for row in rows if row["scenario"] == "coordinated_recovery"],
        ),
    ]
    lines = [
        "| Scope | Mode | Passed / attempted | Pass rate | Completed planning s, median (range) "
        "| Incomplete planning s, median (range) |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for scope, subset in scopes:
        for mode, label in MODES.items():
            group = [row for row in subset if row["mode"] == mode]
            passed = [sum(row["machine_phase_ms"]) for row in group if row["success"]]
            failed = [sum(row["machine_phase_ms"]) for row in group if not row["success"]]
            rate = len(passed) / len(group)
            lines.append(
                f"| {scope} | {label} | {len(passed)}/{len(group)} | {rate:.0%} "
                f"| {_measure(passed)} | {_measure(failed)} |"
            )
    lines.extend(
        [
            "",
            "| Mode | Sessions | Model calls | Input tokens/session, median (range) "
            "| Output tokens/session, median (range) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for mode, label in MODES.items():
        sessions = [session for row in rows if row["mode"] == mode for session in row["sessions"]]
        lines.append(
            f"| {label} | {len(sessions)} | {sum(session['api_calls'] for session in sessions)} "
            f"| {_token_measure(sessions, 'session_input_tokens')} "
            f"| {_token_measure(sessions, 'session_output_tokens')} |"
        )
    pairs = {(row["scenario"], row["repeat"], row["mode"]): row["success"] for row in rows}
    pair_outcomes = Counter(
        (outcome, pairs[scenario, repeat, "one_pass"])
        for (scenario, repeat, mode), outcome in pairs.items()
        if mode == "full"
    )
    lines.extend(
        [
            "",
            "| Paired outcomes | Count |",
            "| --- | ---: |",
            f"| Both passed | {pair_outcomes[True, True]} |",
            f"| Full only passed | {pair_outcomes[True, False]} |",
            f"| One pass only passed | {pair_outcomes[False, True]} |",
            f"| Neither passed | {pair_outcomes[False, False]} |",
        ]
    )
    misses = Counter(
        (row["mode"], row["scenario"], row["failure_stage"], row["failure"])
        for row in rows
        if not row["success"]
    )
    if misses:
        lines.extend(
            [
                "",
                "| Mode | Scenario | First unmet stage | Check | Count |",
                "| --- | --- | --- | --- | ---: |",
            ]
        )
        for (mode, scenario, stage, check), count in sorted(misses.items()):
            lines.append(
                f"| {MODES[mode]} | {scenario} | {stage} | \u0060{check}\u0060 | {count} |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Recompute the Markdown tables from the committed trial trace."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    print(render(load_results(args.results)), end="")


if __name__ == "__main__":
    main()
