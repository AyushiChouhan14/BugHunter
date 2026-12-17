"""Shared pytest argv for every runner.

Pinning ``-c`` to a config inside the target repo stops pytest from walking up
into Bug Hunter's own ``pyproject.toml`` and collecting the wrong tests.
"""

from __future__ import annotations

from pathlib import Path

_CONFIG_NAMES = ("pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml")


def pinned_config(repo: Path) -> Path | None:
    for name in _CONFIG_NAMES:
        path = repo / name
        if not path.is_file():
            continue
        if name == "pyproject.toml" and not _pyproject_has_pytest(path):
            continue
        return path
    return None


def pytest_args(repo: Path, selector: str | None, root: str) -> list[str]:
    args = [
        "-q",
        "--tb=short",
        "-p",
        "no:cacheprovider",
        "--rootdir",
        root,
        "--confcutdir",
        root,
    ]
    config = pinned_config(repo)
    if config is not None:
        args.extend(["-c", str(Path(root) / config.name)])
    if selector:
        args.append(selector)
    return args


def _pyproject_has_pytest(path: Path) -> bool:
    text = path.read_text(errors="replace")
    return "[tool.pytest" in text or "[pytest]" in text
