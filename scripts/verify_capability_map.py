"""Verify the README capability map against a committed source tree."""

import argparse
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_LINK = re.compile(r"\[[^\]]+\]\(([^)#]+)#L([0-9]+)-L([0-9]+)\)")
EVIDENCE_LINK = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")
MAP_HEADING = "## Capability-to-Code Map"
REQUIRED_CATEGORIES = {
    "Advanced Feature 1",
    "Advanced Feature 2",
    "Advanced Feature 3",
    "Guardrail 1",
    "Adversarial Evals",
    "Evaluation Harness",
    "Deployment / Persistence",
}


def verify(readme: str, source_ref: str) -> tuple[int, int]:
    """Check mapped files, line ranges, symbols, and tracked evidence paths."""
    files = set(
        subprocess.check_output(
            ["git", "ls-tree", "-r", "--name-only", source_ref], cwd=ROOT, encoding="utf-8"
        ).splitlines()
    )
    _, found, section = readme.partition(MAP_HEADING)
    if not found:
        raise ValueError("The README has no Capability-to-Code Map.")
    categories = set()
    source_count = 0
    for row in section.split("\n## ", 1)[0].splitlines():
        if not row.startswith("| ") or row.startswith(("| Category |", "| --- |")):
            continue
        category, _, source, key, notes = (cell.strip() for cell in row[1:-1].split("|"))
        if category in categories:
            raise ValueError(f"Duplicate map category: {category}")
        categories.add(category)
        references = SOURCE_LINK.findall(source)
        symbols = re.findall(r"`([^`]+)`", key)
        if not references or len(references) != len(symbols):
            raise ValueError(f"Each source range needs a named symbol in {category}.")
        for (path, start, end), symbol in zip(references, symbols, strict=True):
            if path not in files:
                raise ValueError(f"Source missing from {source_ref}: {path}")
            lines = subprocess.check_output(
                ["git", "show", f"{source_ref}:{path}"], cwd=ROOT, encoding="utf-8"
            ).splitlines()
            first, last = int(start), int(end)
            if not 1 <= first <= last <= len(lines):
                raise ValueError(f"Line range is outside {path}: {first}–{last}")
            name = symbol.rsplit(".", 1)[-1]
            excerpt = "\n".join(lines[first - 1 : last])
            if not re.search(rf"\b{re.escape(name)}\b", excerpt):
                raise ValueError(f"{symbol} is missing from {path}:{first}–{last}.")
            source_count += 1
        evidence = EVIDENCE_LINK.findall(notes)
        if not evidence or any(path not in files for path in evidence):
            raise ValueError(f"Missing tracked evidence in {category}: {evidence}")
    if missing := REQUIRED_CATEGORIES - categories:
        raise ValueError(f"Missing map categories: {', '.join(sorted(missing))}")
    return len(categories), source_count


def main() -> None:
    """Validate the working README using HEAD unless another source ref is given."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-ref", default="HEAD")
    args = parser.parse_args()
    rows, ranges = verify((ROOT / "README.md").read_text(encoding="utf-8"), args.source_ref)
    print(f"Verified {rows} map rows and {ranges} source ranges against {args.source_ref}.")


if __name__ == "__main__":
    main()
