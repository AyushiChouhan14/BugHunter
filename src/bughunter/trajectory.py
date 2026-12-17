"""Saved runs.

A trajectory is the audit log: every tool call, the patch, and the verdict.
The viewer and the benchmark both read this file instead of re-running the model.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from bughunter.state import AgentState

REQUIRED_KEYS = ("status", "trajectory", "tokens_used")


def trajectory_payload(state: AgentState, elapsed_s: float | None = None) -> dict:
    elapsed = elapsed_s if elapsed_s is not None else time.time() - state["started_at"]
    return {
        "issue": state["issue"],
        "repo_path": state["repo_path"],
        "status": state["status"],
        "attempts": state["attempts"],
        "tokens_used": state["tokens_used"],
        "tool_steps": state["tool_steps"],
        "elapsed_s": round(elapsed, 3),
        "notes": state["notes"],
        "suspect_files": state["suspect_files"],
        "repro_test": state["repro_test"],
        "repro_content": state["repro_content"],
        "current_patch": state["current_patch"],
        "failure_tag": state["failure_tag"],
        "verdict": state["verdict"],
        "pr_branch": state["pr_branch"],
        "pr_base": state["pr_base"],
        "pr_path": state["pr_path"],
        "config": {
            "use_explorer": state["use_explorer"],
            "use_reproducer": state["use_reproducer"],
            "use_error_feedback": state["use_error_feedback"],
        },
        "trajectory": state["trajectory"],
    }


def save_trajectory(path: Path, state: AgentState, elapsed_s: float | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(trajectory_payload(state, elapsed_s), indent=2) + "\n")


def load_trajectory(path: Path) -> dict:
    data = json.loads(path.read_text())
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        raise ValueError(f"trajectory missing keys: {', '.join(missing)}")
    return data


def format_summary(state: dict) -> str:
    lines = [
        f"status: {state['status']}",
        f"attempts: {state['attempts']}",
        f"tool calls: {state['tool_steps']}",
        f"tokens: {state['tokens_used']}",
    ]
    if state.get("failure_tag"):
        lines.append(f"failure: {state['failure_tag']}")
    if state.get("verdict"):
        lines.append(str(state["verdict"]))
    if state.get("pr_branch"):
        lines.append(f"branch: {state['pr_branch']}")
    if state.get("pr_path"):
        lines.append(f"PR: {state['pr_path']}")
    return "\n".join(lines)
