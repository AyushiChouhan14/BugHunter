"""Graph state.

The state is a plain dict so LangGraph can merge node updates and so a saved
trajectory can be reloaded without the process that produced it.
"""

from __future__ import annotations

import time
from typing import TypedDict

from bughunter.config import Settings


class AgentState(TypedDict):
    issue: str
    repo_path: str
    notes: list[str]
    suspect_files: list[str]
    repro_test: str | None
    repro_content: str | None
    repro_confirmed: bool
    repro_attempts: int
    current_patch: str | None
    previous_patches: list[str]
    attempts: int
    last_test_output: str | None
    status: str
    trajectory: list[dict]
    tokens_used: int
    tool_steps: int
    started_at: float
    reexplored: bool
    verdict: str
    pr_branch: str | None
    pr_base: str | None
    pr_path: str | None
    failure_tag: str | None
    use_explorer: bool
    use_reproducer: bool
    use_error_feedback: bool
    max_patch_attempts: int
    max_repro_attempts: int
    reexplore_after: int


def initial_state(issue: str, repo_path: str, settings: Settings) -> AgentState:
    """Copy routing flags into the state so the router stays a pure function."""
    return {
        "issue": issue,
        "repo_path": repo_path,
        "notes": [],
        "suspect_files": [],
        "repro_test": None,
        "repro_content": None,
        "repro_confirmed": False,
        "repro_attempts": 0,
        "current_patch": None,
        "previous_patches": [],
        "attempts": 0,
        "last_test_output": None,
        "status": "exploring" if settings.use_explorer else "fixing",
        "trajectory": [],
        "tokens_used": 0,
        "tool_steps": 0,
        "started_at": time.time(),
        "reexplored": False,
        "verdict": "",
        "pr_branch": None,
        "pr_base": None,
        "pr_path": None,
        "failure_tag": None,
        "use_explorer": settings.use_explorer,
        "use_reproducer": settings.use_reproducer,
        "use_error_feedback": settings.use_error_feedback,
        "max_patch_attempts": settings.max_patch_attempts,
        "max_repro_attempts": settings.max_repro_attempts,
        "reexplore_after": settings.reexplore_after,
    }
