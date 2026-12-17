"""Copies of a repo the agent and the verifier are allowed to mutate.

Symlinks are dropped. Following them during the copy would pull host files
into the sandbox.
"""

from __future__ import annotations

import shutil
from pathlib import Path

SKIP_DIRS = {
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
    "node_modules",
    "runs",
}
SKIP_FILES = {".env"}


def copy_repo(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)

    def ignore(directory: str, names: list[str]) -> set[str]:
        skipped: set[str] = set()
        for name in names:
            path = Path(directory) / name
            if name in SKIP_DIRS or name in SKIP_FILES or path.is_symlink():
                skipped.add(name)
        return skipped

    shutil.copytree(src, dst, ignore=ignore, symlinks=False)
