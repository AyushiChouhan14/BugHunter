from pathlib import Path

from bughunter.config import Settings
from bughunter.tools.context import ToolContext
from bughunter.tools.patch_tools import count_test_functions
from bughunter.tools.registry import build_registry, dispatch
from tests.conftest import unified


def _apply(repo: Path, diff: str) -> str:
    ctx = ToolContext(repo_root=repo, settings=Settings())
    return dispatch(build_registry(), "apply_patch", {"diff": diff}, ctx)


def test_patch_touching_tests_is_rejected(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    before = "def test_x():\n    assert True\n"
    (repo / "pkg.py").write_text("VALUE = 1\n")
    (repo / "tests" / "test_pkg.py").write_text(before)
    diff = unified("tests/test_pkg.py", before, "def test_x():\n    assert False\n")
    result = _apply(repo, diff)
    assert "protected" in result
    assert "assert True" in (repo / "tests" / "test_pkg.py").read_text()


def test_patch_escaping_repo_is_rejected(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    diff = "\n".join(
        [
            "--- a/../../etc/passwd",
            "+++ b/../../etc/passwd",
            "@@ -1 +1 @@",
            "-root",
            "+toor",
            "",
        ]
    )
    result = _apply(repo, diff)
    assert "escapes" in result


def test_source_patch_applies_on_a_throwaway_copy(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    before = "VALUE = 1\n"
    (repo / "pkg.py").write_text(before)
    result = _apply(repo, unified("pkg.py", before, "VALUE = 2\n"))
    assert "applies cleanly" in result
    assert (repo / "pkg.py").read_text() == before


def test_write_test_only_creates_new_files_under_tests(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    registry = build_registry()
    ctx = ToolContext(repo_root=repo, settings=Settings())
    content = "def test_new():\n    assert True\n"
    created = dispatch(
        registry,
        "write_test",
        {"path": "tests/test_new.py", "content": content},
        ctx,
    )
    assert created.startswith("wrote")
    again = dispatch(
        registry,
        "write_test",
        {"path": "tests/test_new.py", "content": content},
        ctx,
    )
    assert "overwrite" in again
    outside = dispatch(registry, "write_test", {"path": "pkg.py", "content": content}, ctx)
    assert outside.startswith("ERROR")
    assert count_test_functions(repo) == 1
