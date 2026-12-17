"""Write a new test that fails on the unpatched code.

A test that already passes is rejected. It did not capture the bug, so it
cannot be the signal the fixer is graded on.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from bughunter.agents.common import clip_notes, load_prompt, reset_work, untrusted
from bughunter.agents.loop import run_agent_loop
from bughunter.run_context import RunContext
from bughunter.safety import ToolError, resolve_in_repo
from bughunter.state import AgentState


class ReproducerFinish(BaseModel):
    model_config = ConfigDict(extra="forbid")

    test_path: str = Field(description="Repo-relative path of the new test file")


def run_reproducer(state: AgentState, ctx: RunContext) -> dict:
    # Start from the original tree so a rejected test can be written again.
    reset_work(ctx, None, None)
    feedback = state["last_test_output"] if state["repro_attempts"] else None
    user = "\n".join(
        [
            untrusted("issue", state["issue"]),
            "Notes:\n" + clip_notes(state["notes"]),
            untrusted("previous_feedback", feedback),
            "Write one failing test, then call finish with its path.",
        ]
    )
    update = run_agent_loop(
        system_prompt=load_prompt("reproducer"),
        user_message=user,
        state=state,
        ctx=ctx,
        allowed=["list_dir", "grep", "read_file", "find_symbol", "write_test", "run_tests"],
        max_tool_calls=ctx.settings.max_tool_calls_reproducer,
        finish_model=ReproducerFinish,
        phase="reproducing",
    )
    attempts = state["repro_attempts"] + 1
    if update.get("status") == "failed":
        update["repro_attempts"] = attempts
        return update
    finish = update.get("finish") or {}
    path = str(finish.get("test_path") or "")
    content = _read_new_test(ctx, path) if path else None
    base = {
        "repro_attempts": attempts,
        "repro_confirmed": False,
        "trajectory": update["trajectory"],
        "tokens_used": update["tokens_used"],
        "tool_steps": update["tool_steps"],
        "status": "reproducing",
    }
    if content is None:
        return {
            **base,
            "repro_test": None,
            "repro_content": None,
            "last_test_output": "Reproducer did not write a readable test file.",
        }
    return {**base, "repro_test": path, "repro_content": content}


def _read_new_test(ctx: RunContext, path: str) -> str | None:
    try:
        target = resolve_in_repo(ctx.work, path)
    except ToolError:
        return None
    if not target.is_file():
        return None
    return target.read_text()
