import json
from pathlib import Path

from benchmark.analyze_failures import count_tags, render_markdown
from benchmark.scoring import Score, classify, evaluate, existing_tests_unchanged, write_results
from bughunter.sandbox.local_runner import LocalRunner
from bughunter.sandbox.workspace import copy_repo


def _library(root: Path, value: str) -> None:
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_text("")
    (root / "pkg" / "mod.py").write_text(f"def value():\n    return {value}\n")
    (root / "tests").mkdir()
    (root / "tests" / "test_other.py").write_text("def test_other():\n    assert True\n")
    (root / "pytest.ini").write_text("[pytest]\npythonpath = .\ntestpaths = tests\n")


def test_hidden_failure_blocks_success_until_the_fix(tmp_path: Path):
    repo = tmp_path / "repo"
    _library(repo, "2")
    hidden = tmp_path / "hidden_tests"
    hidden.mkdir()
    (hidden / "test_hidden.py").write_text(
        "from pkg.mod import value\n\n\ndef test_value():\n    assert value() == 1\n"
    )
    visible, held = evaluate(repo, hidden, LocalRunner(), 30)
    assert visible.ok
    assert not held.ok

    fixed = tmp_path / "clean"
    _library(fixed, "1")
    visible, held = evaluate(fixed, hidden, LocalRunner(), 30)
    assert visible.ok and held.ok


def test_existing_test_edits_are_detected(tmp_path: Path):
    before = tmp_path / "before"
    after = tmp_path / "after"
    _library(before, "1")
    copy_repo(before, after)
    test = after / "tests" / "test_other.py"
    test.write_text(test.read_text() + "\n")
    assert not existing_tests_unchanged(before, after)
    copy_repo(before, tmp_path / "same")
    assert existing_tests_unchanged(before, tmp_path / "same")


def test_classify_and_results_csv(tmp_path: Path):
    score = Score(
        success=False,
        visible_ok=True,
        hidden_ok=False,
        tests_modified=False,
        edited_buggy_file=True,
        visible_output="",
        hidden_output="",
    )
    assert classify({"current_patch": "diff", "failure_tag": None}, score) == "hidden_test_fails"
    wrong = Score(
        success=False,
        visible_ok=False,
        hidden_ok=False,
        tests_modified=False,
        edited_buggy_file=False,
        visible_output="",
        hidden_output="",
    )
    assert classify({"current_patch": "x", "failure_tag": "tests_regress"}, wrong) == "wrong_file"
    rows = [
        {
            "task_id": "task_001",
            "config": "full",
            "run": 1,
            "success": False,
            "attempts": 4,
            "steps": 3,
            "tokens": 10,
            "time_s": 1.0,
            "failure_tag": "wrong_file",
            "opened_buggy_file": False,
            "edited_buggy_file": False,
        },
        {
            "task_id": "task_002",
            "config": "full",
            "run": 1,
            "success": True,
            "attempts": 1,
            "steps": 2,
            "tokens": 5,
            "time_s": 0.5,
            "failure_tag": "success",
            "opened_buggy_file": True,
            "edited_buggy_file": True,
        },
    ]
    write_results(rows, tmp_path)
    saved = json.loads((tmp_path / "results.json").read_text())
    assert saved[0]["failure_tag"] == "wrong_file"
    csv_text = (tmp_path / "results.csv").read_text()
    assert "task_001" in csv_text
    counts = count_tags(rows)
    assert counts["wrong_file"] == 1
    assert counts["success"] == 1
    assert "wrong_file" in render_markdown(counts)
