"""Read-only git status of the working copy."""

from __future__ import annotations

import subprocess

from pydantic import BaseModel, ConfigDict

from bughunter.tools.context import ToolContext


class GitDiffArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def git_diff(args: GitDiffArgs, ctx: ToolContext) -> str:
    proc = subprocess.run(
        ["git", "diff"],
        cwd=ctx.repo_root,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or "git diff failed"
        return f"ERROR: {detail}"
    return proc.stdout.strip() or "(no changes)"
