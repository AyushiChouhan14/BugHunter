"""Score a patched repo against visible tests and held-out tests.

Success is strict: the hidden test passes, the visible suite passes, and
files that existed under tests/ are byte-for-byte unchanged. A new
reproducing test is allowed. Editing an old one is not.
"""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from benchmark.inject_bugs import hash_tree
from bughunter.sandbox.results import TestResult, TestRunner
from bughunter.sandbox.workspace import copy_repo
from bughunter.tools.patch_tools import parse_diff_paths


@dataclass
class Score:
    success: bool
    visible_ok: bool
    hidden_ok: bool
    tests_modified: bool
    edited_buggy_file: bool
    visible_output: str
    hidden_output: str


def materialize_task(task_dir: Path, dest: Path, project_root: Path) -> dict:
    meta = json.loads((task_dir / "meta.json").read_text())
    fixture = Path(meta["repo"])
    if not fixture.is_absolute():
        fixture = project_root / fixture
    current = hash_tree(fixture)
    if current != meta["fixture_hash"]:
        raise RuntimeError("fixture changed since this task was generated; regenerate tasks")
    copy_repo(fixture, dest)
    mutation = json.loads((task_dir / "mutation.json").read_text())
    target = dest / mutation["path"]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(mutation["content"])
    visible_rel = Path(meta["visible_test"])
    visible_src = task_dir / "visible" / visible_rel
    dest_test = dest / visible_rel
    dest_test.parent.mkdir(parents=True, exist_ok=True)
    dest_test.write_text(visible_src.read_text())
    return meta


def evaluate(
    repo: Path,
    hidden_src: Path,
    runner: TestRunner,
    timeout: int,
) -> tuple[TestResult, TestResult]:
    """Run the visible suite first, then copy held-out tests in and run those."""
    visible = runner.run(repo, None, timeout)
    dest = repo / "hidden_tests"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(hidden_src, dest)
    hidden = runner.run(repo, "hidden_tests", timeout)
    return visible, hidden


def existing_tests_unchanged(before: Path, after: Path) -> bool:
    for path in _test_files(before):
        rel = path.relative_to(before)
        other = after / rel
        if not other.is_file() or other.read_bytes() != path.read_bytes():
            return False
    return True


def opened_buggy_file(state: dict, buggy: str) -> bool:
    if buggy in state.get("suspect_files", []):
        return True
    for step in state.get("trajectory", []):
        if step.get("name") != "read_file":
            continue
        raw = str(step.get("args", {}).get("path", "")).replace("\\", "/")
        if raw == buggy or raw.endswith("/" + buggy):
            return True
    return False


def classify(state: dict, score: Score) -> str:
    """Tag a failed run. Order matches the questions a benchmark table has to answer."""
    if score.success:
        return "success"
    tag = state.get("failure_tag")
    if tag in {"budget_exceeded", "llm_error", "repro_failed"}:
        return str(tag)
    patch = state.get("current_patch") or ""
    if tag == "patch_did_not_apply" or not str(patch).strip():
        return "patch_did_not_apply"
    if not score.edited_buggy_file:
        return "wrong_file"
    if score.tests_modified or not score.visible_ok:
        return "tests_regress"
    return "hidden_test_fails"


def score_paths(patch: str, buggy_file: str) -> bool:
    return buggy_file in parse_diff_paths(patch)


def write_results(rows: list[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    fields = [
        "task_id",
        "config",
        "run",
        "success",
        "attempts",
        "steps",
        "tokens",
        "time_s",
        "failure_tag",
        "opened_buggy_file",
        "edited_buggy_file",
    ]
    with (out_dir / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fields})


def _test_files(repo: Path) -> list[Path]:
    files: list[Path] = []
    for path in repo.rglob("*.py"):
        if any(part in {".git", "__pycache__", "hidden_tests", ".venv"} for part in path.parts):
            continue
        rel = path.relative_to(repo)
        if "tests" in rel.parts or path.name.startswith("test_") or path.name == "conftest.py":
            files.append(path)
    return files
