"""Find suspect files and write a short hypothesis. No edits happen here."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from bughunter.agents.common import clip_notes, load_prompt, reset_work, untrusted
from bughunter.agents.loop import run_agent_loop
from bughunter.run_context import RunContext
from bughunter.state import AgentState
from bughunter.textutil import truncate


class ExplorerFinish(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suspect_files: list[str] = Field(description="Repo-relative paths that likely contain the bug")
    hypothesis: str = Field(description="What is wrong and why, in 2-4 sentences")


def run_explorer(state: AgentState, ctx: RunContext) -> dict:
    notes = list(state["notes"])
    reexplored = state["reexplored"]
    if state["attempts"] > 0:
        # The second visit is the one chance to look again with the failure in hand.
        reexplored = True
        notes.append(
            "Re-exploring after failed patches. Latest output: "
            + truncate(state["last_test_output"], 1500)
        )
    reset_work(ctx, state["repro_test"], state["repro_content"])
    user = "\n".join(
        [
            untrusted("issue", state["issue"]),
            "Notes so far:\n" + clip_notes(notes),
            "Call finish when you have suspect_files and a hypothesis.",
        ]
    )
    update = run_agent_loop(
        system_prompt=load_prompt("explorer"),
        user_message=user,
        state={**state, "notes": notes},
        ctx=ctx,
        allowed=["list_dir", "grep", "read_file", "find_symbol", "git_diff"],
        max_tool_calls=ctx.settings.max_tool_calls_explorer,
        finish_model=ExplorerFinish,
        phase="exploring",
    )
    if update.get("status") == "failed":
        update["notes"] = notes
        update["reexplored"] = reexplored
        return update
    finish = update.get("finish") or {}
    hypothesis = str(finish.get("hypothesis") or "").strip()
    suspects = finish.get("suspect_files") or []
    if hypothesis:
        notes.append(hypothesis)
    elif not finish:
        notes.append("Explorer stopped before finish; the fixer will search with tools.")
    return {
        "notes": notes,
        "suspect_files": [str(item) for item in suspects],
        "status": "exploring",
        "reexplored": reexplored,
        "trajectory": update["trajectory"],
        "tokens_used": update["tokens_used"],
        "tool_steps": update["tool_steps"],
    }
