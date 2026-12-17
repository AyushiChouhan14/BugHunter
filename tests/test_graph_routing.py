"""The attempt cap is a property of a real graph run, not only of the router."""

from pathlib import Path

from bughunter.config import Settings
from bughunter.graph import run_bughunter
from bughunter.llm import FakeLLM
from bughunter.sandbox.results import TestResult
from tests.conftest import ScriptedRunner, call, finish, unified


def _repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    source = "VALUE = 1\n"
    (repo / "pkg.py").write_text(source)
    return repo, unified("pkg.py", source, "VALUE = 2\n")


def test_attempt_cap_reexplores_once_then_stops(tmp_path: Path):
    repo, diff = _repo(tmp_path)
    settings = Settings.preset("feedback")
    hypothesis = {"suspect_files": ["pkg.py"], "hypothesis": "VALUE is wrong"}
    patch = {"diff": diff, "rationale": "set it"}
    llm = FakeLLM(
        [
            finish(hypothesis, "explore-1"),
            finish(patch, "fix-1"),
            finish(patch, "fix-2"),
            finish(hypothesis, "explore-2"),
            finish(patch, "fix-3"),
            finish(patch, "fix-4"),
        ]
    )
    failed = TestResult(ok=False, failed=1, passed=0, output="1 failed\n")
    final = run_bughunter(
        repo,
        "VALUE is wrong",
        settings,
        llm,
        ScriptedRunner([failed, failed, failed, failed]),
        tmp_path / "out",
    )
    assert final["status"] == "failed"
    assert final["attempts"] == 4
    assert final["reexplored"] is True
    explores = [
        step
        for step in final["trajectory"]
        if step["phase"] == "exploring" and step["name"] == "finish"
    ]
    assert len(explores) == 2
    assert final["failure_tag"]


def test_passing_suite_reaches_the_pr_writer(tmp_path: Path):
    from tests.conftest import git_init

    repo, diff = _repo(tmp_path)
    git_init(repo)
    settings = Settings.preset("explorer")
    llm = FakeLLM(
        [
            finish({"suspect_files": ["pkg.py"], "hypothesis": "VALUE should be 2"}),
            finish({"diff": diff, "rationale": "set VALUE to 2"}),
        ]
    )
    passed = TestResult(ok=True, passed=1, failed=0, output="1 passed\n")
    final = run_bughunter(
        repo,
        "VALUE should be 2",
        settings,
        llm,
        ScriptedRunner([passed]),
        tmp_path / "out",
    )
    assert final["status"] == "done"
    assert final["attempts"] == 1
    body = (tmp_path / "out" / "PR.md").read_text()
    assert "## Root cause" in body
    assert "## How verified" in body
    assert "VALUE = 2" in (repo / "pkg.py").read_text()


def test_reproducer_must_fail_before_a_fix(tmp_path: Path):
    repo, diff = _repo(tmp_path)
    settings = Settings.preset("full")
    content = "def test_bughunter_repro_value():\n    assert False\n"
    test_path = "tests/test_bughunter_repro_value.py"
    llm = FakeLLM(
        [
            finish({"suspect_files": ["pkg.py"], "hypothesis": "VALUE is wrong"}),
            call("write_test", {"path": test_path, "content": content}),
            finish({"test_path": test_path}, "repro-1"),
            call("write_test", {"path": test_path, "content": content}, "write-2"),
            finish({"test_path": test_path}, "repro-2"),
            finish({"diff": diff, "rationale": "set VALUE"}),
        ]
    )
    runner = ScriptedRunner(
        [
            TestResult(ok=True, passed=1, output="1 passed\n"),
            TestResult(ok=False, failed=1, output="1 failed\n"),
            TestResult(ok=True, passed=1, output="1 passed\n"),
            TestResult(ok=True, passed=2, output="2 passed\n"),
        ]
    )
    final = run_bughunter(repo, "VALUE is wrong", settings, llm, runner, tmp_path / "out")
    assert final["status"] == "done"
    assert final["repro_confirmed"] is True
    assert final["repro_attempts"] == 2
    assert len(runner.calls) == 4
