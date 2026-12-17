"""Run ablation configs over generated tasks and write results.csv.

A live model is required. The command does not invent a fix rate: if the
provider call fails, that row is tagged ``llm_error``.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from benchmark.scoring import (  # noqa: E402
    Score,
    classify,
    evaluate,
    existing_tests_unchanged,
    materialize_task,
    opened_buggy_file,
    score_paths,
    write_results,
)
from bughunter.config import PRESET_NAMES, Settings  # noqa: E402
from bughunter.graph import run_bughunter  # noqa: E402
from bughunter.llm import LiveLLM  # noqa: E402
from bughunter.safety import ToolError  # noqa: E402
from bughunter.sandbox import make_runner  # noqa: E402
from bughunter.tools.patch_tools import apply_diff  # noqa: E402


def run_one(
    task_dir: Path,
    settings: Settings,
    llm,
    runner,
    project_root: Path,
    run_index: int,
) -> dict:
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="bughunter-bench-") as tmp:
        root = Path(tmp)
        origin = root / "origin"
        meta = materialize_task(task_dir, origin, project_root)
        issue = (task_dir / "issue.md").read_text()
        state = run_bughunter(origin, issue, settings, llm, runner, root / "out")
        scored = root / "scored"
        baseline = root / "baseline"
        materialize_task(task_dir, scored, project_root)
        materialize_task(task_dir, baseline, project_root)
        patch = state.get("current_patch") or ""
        if str(patch).strip():
            try:
                apply_diff(scored, patch)
            except ToolError:
                pass
        if state.get("repro_content") and state.get("repro_test"):
            dest = scored / state["repro_test"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(state["repro_content"])
        unchanged = existing_tests_unchanged(baseline, scored)
        visible, hidden = evaluate(
            scored,
            task_dir / "hidden_tests",
            runner,
            settings.sandbox_timeout_s,
        )
        edited = score_paths(patch, meta["file"]) if str(patch).strip() else False
        score = Score(
            success=bool(visible.ok and hidden.ok and unchanged),
            visible_ok=bool(visible.ok),
            hidden_ok=bool(hidden.ok),
            tests_modified=not unchanged,
            edited_buggy_file=edited,
            visible_output=visible.output,
            hidden_output=hidden.output,
        )
        tag = classify(state, score)
        return {
            "task_id": meta["id"],
            "config": _config_name(settings),
            "run": run_index,
            "success": score.success,
            "attempts": state["attempts"],
            "steps": state["tool_steps"],
            "tokens": state["tokens_used"],
            "time_s": round(time.time() - started, 3),
            "failure_tag": tag,
            "opened_buggy_file": opened_buggy_file(state, meta["file"]),
            "edited_buggy_file": edited,
        }


def run_configs(
    tasks_dir: Path,
    out_dir: Path,
    configs: list[str],
    runs: int,
    limit: int | None,
    sandbox: str,
) -> list[dict]:
    tasks = sorted(path for path in tasks_dir.glob("task_*") if path.is_dir())
    if limit is not None:
        tasks = tasks[:limit]
    if not tasks:
        raise SystemExit(f"no tasks in {tasks_dir}. Run benchmark/inject_bugs.py first.")
    llm = LiveLLM(Settings.from_env().model)
    rows: list[dict] = []
    for name in configs:
        settings = Settings.preset(name)
        settings.sandbox = sandbox
        runner = make_runner(settings)
        for task in tasks:
            for index in range(1, runs + 1):
                rows.append(run_one(task, settings, llm, runner, ROOT, index))
    write_results(rows, out_dir)
    return rows


def _config_name(settings: Settings) -> str:
    for name in PRESET_NAMES:
        probe = Settings.preset(name)
        if (
            probe.use_explorer == settings.use_explorer
            and probe.use_reproducer == settings.use_reproducer
            and probe.use_error_feedback == settings.use_error_feedback
        ):
            return name
    return "custom"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run Bug Hunter on benchmark tasks")
    parser.add_argument("--tasks", type=Path, default=ROOT / "benchmark" / "tasks")
    parser.add_argument("--out", type=Path, default=ROOT / "benchmark" / "results")
    parser.add_argument("--config", default="full", help="A preset name, or 'all'")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--sandbox", choices=["docker", "local"], default="docker")
    parser.add_argument(
        "--allow-local-sandbox",
        action="store_true",
        help="Required when --sandbox local, because tests then run on the host",
    )
    args = parser.parse_args(argv)
    if args.sandbox == "local" and not args.allow_local_sandbox:
        parser.error("Refusing the local sandbox without --allow-local-sandbox.")
    configs = list(PRESET_NAMES) if args.config == "all" else [args.config]
    if any(name not in PRESET_NAMES for name in configs):
        parser.error(f"config must be one of {', '.join(PRESET_NAMES)} or all")
    rows = run_configs(args.tasks, args.out, configs, args.runs, args.limit, args.sandbox)
    passed = sum(1 for row in rows if row["success"])
    print(f"wrote {len(rows)} rows to {args.out} ({passed} succeeded)")


if __name__ == "__main__":
    main()
