"""Path and patch guards.

The model only touches a repository through tools. These checks are why a
prompt-injected issue cannot read the host filesystem or rewrite tests to
make a bad patch look green.
"""

from __future__ import annotations

from pathlib import Path


class ToolError(Exception):
    """A tool failure the agent is allowed to see and recover from."""


PROTECTED_FILENAMES = frozenset(
    {
        "conftest.py",
        "pytest.ini",
        "setup.cfg",
        "pyproject.toml",
        "tox.ini",
        "setup.py",
    }
)


def resolve_in_repo(repo_root: Path, raw: str) -> Path:
    """Resolve ``raw`` and reject anything that lands outside ``repo_root``.

    ``Path.resolve`` follows symlinks, so a link inside the repo cannot point
    at files on the host.
    """
    if raw is None or not str(raw).strip():
        raise ToolError("path is empty")
    root = repo_root.resolve()
    candidate = Path(raw)
    resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise ToolError(f"path escapes repository root: {raw}")
    return resolved


def is_protected_path(rel: str) -> bool:
    """True for tests and for files that can disable or rewrite the suite.

    ``apply_patch`` rejects every flagged path, including files that do not
    exist yet. New tests are added only by ``write_test``, so a diff cannot
    sneak a weakened test in beside the source change.
    """
    path = Path(rel)
    if path.is_absolute() or ".." in path.parts:
        return True
    name = path.name
    if name in PROTECTED_FILENAMES:
        return True
    if name.startswith("test_") and name.endswith(".py"):
        return True
    if name.endswith("_test.py"):
        return True
    if "tests" in path.parts or "hidden_tests" in path.parts:
        return True
    return False
