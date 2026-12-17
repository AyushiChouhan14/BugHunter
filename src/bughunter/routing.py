"""Where the graph goes next.

This is separate from LangGraph so the attempt cap and the re-explore rule can
be tested as ordinary functions. A node sets the facts; these functions only
read them.
"""

from __future__ import annotations

from bughunter.state import AgentState


def route_start(state: AgentState) -> str:
    if state["use_explorer"]:
        return "explorer"
    return "fixer"


def route_after_explorer(state: AgentState) -> str:
    if state["status"] == "failed":
        return "fail"
    if state["use_reproducer"] and not state["repro_confirmed"]:
        return "reproducer"
    return "fixer"


def route_after_reproducer(state: AgentState) -> str:
    if state["status"] == "failed":
        return "fail"
    return "confirm_repro"


def route_after_confirm(state: AgentState) -> str:
    if state["status"] == "failed":
        return "fail"
    if state["repro_confirmed"]:
        return "fixer"
    return "reproducer"


def route_after_fixer(state: AgentState) -> str:
    if state["status"] == "failed":
        return "fail"
    return "verifier"


def route_after_verifier(state: AgentState) -> str:
    """Retry until the cap, and send the agent back to explore once after two failures.

    Error-feedback ablations set ``use_error_feedback`` false, which also forces
    ``max_patch_attempts`` to 1. Either condition ends the run.
    """
    if state["status"] == "done":
        return "pr_writer"
    if state["status"] == "failed":
        return "fail"
    if not state["use_error_feedback"] or state["attempts"] >= state["max_patch_attempts"]:
        return "fail"
    if (
        state["use_explorer"]
        and state["attempts"] == state["reexplore_after"]
        and not state["reexplored"]
    ):
        return "explorer"
    return "fixer"
