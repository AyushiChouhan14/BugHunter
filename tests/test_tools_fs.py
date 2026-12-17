from pathlib import Path

from bughunter.config import Settings
from bughunter.tools.context import ToolContext
from bughunter.tools.registry import build_registry, dispatch


def _ctx(repo: Path) -> ToolContext:
    return ToolContext(repo_root=repo, settings=Settings())


def test_read_grep_and_symbol(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "mod.py").write_text("def clamp(n):\n    return n\n")
    registry = build_registry()
    ctx = _ctx(repo)
    window = dispatch(registry, "read_file", {"path": "mod.py", "start": 1, "end": 1}, ctx)
    assert "def clamp" in window
    assert "return n" not in window
    found = dispatch(registry, "find_symbol", {"name": "clamp"}, ctx)
    assert "mod.py:1:" in found
    matches = dispatch(registry, "grep", {"pattern": "clamp", "path": "."}, ctx)
    assert "clamp" in matches


def test_path_escape_and_symlink_are_rejected(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "ok.py").write_text("x = 1\n")
    outside = tmp_path / "secret.txt"
    outside.write_text("nope")
    (repo / "link").symlink_to(outside)
    registry = build_registry()
    ctx = _ctx(repo)
    escaped = dispatch(registry, "read_file", {"path": "../../etc/passwd"}, ctx)
    absolute = dispatch(registry, "read_file", {"path": "/etc/passwd"}, ctx)
    linked = dispatch(registry, "read_file", {"path": "link"}, ctx)
    assert escaped.startswith("ERROR") and "escapes" in escaped
    assert absolute.startswith("ERROR") and "escapes" in absolute
    assert linked.startswith("ERROR") and "escapes" in linked
    listing = dispatch(registry, "list_dir", {"path": "."}, ctx)
    assert "symlink" in listing
    assert "nope" not in listing


def test_grep_rejects_bad_regex(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    result = dispatch(build_registry(), "grep", {"pattern": "(", "path": "."}, _ctx(repo))
    assert result.startswith("ERROR")
