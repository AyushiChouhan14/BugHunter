"""Count failure tags from results.json.

The categories are the ones worth saying out loud: wrong file, the patch did
not apply, the suite regressed, the hidden test failed, or the run ran out
of budget. ``repro_failed`` is extra, for runs that never produced a test
that failed on the unpatched code.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def count_tags(rows: list[dict]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for row in rows:
        if row.get("success"):
            counts["success"] += 1
        else:
            counts[str(row.get("failure_tag") or "unknown")] += 1
    return dict(counts)


def render_markdown(counts: dict[str, int]) -> str:
    total = sum(counts.values()) or 1
    lines = ["| Tag | Count | Share |", "| --- | --- | --- |"]
    for tag, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        share = round(100 * count / total)
        lines.append(f"| {tag} | {count} | {share}% |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Summarize benchmark failure tags")
    parser.add_argument(
        "results",
        type=Path,
        nargs="?",
        default=ROOT / "benchmark" / "results" / "results.json",
    )
    args = parser.parse_args(argv)
    if not args.results.is_file():
        raise SystemExit(f"no results at {args.results}. Run benchmark/run_benchmark.py first.")
    counts = count_tags(json.loads(args.results.read_text()))
    print(render_markdown(counts), end="")


if __name__ == "__main__":
    main()
