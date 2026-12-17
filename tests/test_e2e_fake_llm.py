"""A scripted model fixes a real slice bug and pytest is the judge."""

import subprocess
from pathlib import Path

from bughunter.config import Settings
from bughunter.graph import run_bughunter
from bughunter.llm import FakeLLM
from bughunter.sandbox.local_runner import LocalRunner
from tests.conftest import call, finish, git_init, unified

SOURCE = "def first_n(items, n):\n    return items[: n - 1]\n"
FIXED = "def first_n(items, n):\n    return items[:n]\n"
REPRO = (
    "from widget import first_n\n\n\n"
    "def test_bughunter_repro_first_one():\n"
    '    assert first_n(["a", "b", "c"], 1) == ["a"]\n'
)


def test_fake_model_fixes_widget_and_commits(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "widget.py").write_text(SOURCE)
    (repo / "tests" / "test_widget.py").write_text(
        "from widget import first_n\n\n\n"
        "def test_first_two():\n"
        "    assert first_n([1, 2, 3, 4], 2) == [1, 2]\n"
    )
    (repo / "pytest.ini").write_text("[pytest]\npythonpath = .\ntestpaths = tests\n")
    git_init(repo)
    diff = unified("widget.py", SOURCE, FIXED)
    llm = FakeLLM(
        [
            call("grep", {"pattern": "first_n", "path": "."}),
            call("read_file", {"path": "widget.py", "start": 1, "end": 5}),
            finish(
                {
                    "suspect_files": ["widget.py"],
                    "hypothesis": "first_n drops the last requested item",
                }
            ),
            call(
                "write_test",
                {"path": "tests/test_bughunter_repro_window.py", "content": REPRO},
            ),
            finish({"test_path": "tests/test_bughunter_repro_window.py"}),
            finish({"diff": diff, "rationale": "stop trimming one extra item"}),
        ]
    )
    final = run_bughunter(
        repo,
        "first_n drops the last requested item",
        Settings.preset("full"),
        llm,
        LocalRunner(),
        tmp_path / "out",
    )
    assert final["status"] == "done", final["verdict"]
    assert "return items[:n]" in (repo / "widget.py").read_text()
    branch = subprocess.check_output(
        ["git", "branch", "--show-current"], cwd=repo, text=True
    ).strip()
    assert branch.startswith("bughunter/")
    assert "## Tests added" in (tmp_path / "out" / "PR.md").read_text()
    assert (tmp_path / "out" / "trajectory.json").is_file()
