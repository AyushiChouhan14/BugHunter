"""Turn the notes and the failing output into a minimal unified diff."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from bughunter.agents.common import clip_notes, load_prompt, reset_work, untrusted
from bughunter.agents.loop import run_agent_loop
from bughunter.run_context import RunContext
from bughunter.safety import ToolError
from bughunter.state import AgentState
from bughunter.textutil import truncate
from bughunter.tools.context import ToolContext
from bughunter.tools.fs_tools import ReadFileArgs, read_file


class FixerFinish(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diff: str = Field(description="Unified diff to submit. This is the only edit that is kept.")
    rationale: str = Field(default="", description="One sentence on why this diff fixes the bug")


def run_fixer(state: AgentState, ctx: RunContext) -> dict:
    reset_work(ctx, state["repro_test"], state["repro_content"])
    user = _user_message(state, ctx)
    update = run_agent_loop(
        system_prompt=load_prompt("fixer"),
        user_message=user,
        state=state,
        ctx=ctx,
        allowed=[
            "list_dir",
            "grep",
            "read_file",
            "find_symbol",
            "git_diff",
            "apply_patch",
            "run_tests",
        ],
        max_tool_calls=ctx.settings.max_tool_calls_fixer,
        finish_model=FixerFinish,
        phase="fixing",
    )
    if update.get("status") == "failed":
        return update
    finish = update.get("finish") or {}
    notes = list(state["notes"])
    rationale = str(finish.get("rationale") or "").strip()
    if rationale:
        notes.append("Fixer: " + rationale)
    return {
        "current_patch": str(finish.get("diff") or ""),
        "notes": notes,
        "status": "fixing",
        "trajectory": update["trajectory"],
        "tokens_used": update["tokens_used"],
        "tool_steps": update["tool_steps"],
    }


def _user_message(state: AgentState, ctx: RunContext) -> str:
    parts = [
        untrusted("issue", state["issue"]),
        "Notes:\n" + clip_notes(state["notes"]),
        "Suspect files and excerpts:\n" + _snippets(state, ctx),
    ]
    if state["repro_test"]:
        parts.append(f"Reproducing test path: {state['repro_test']}")
    include_output = state["last_test_output"] and (
        state["use_error_feedback"] or state["attempts"] == 0
    )
    if include_output:
        parts.append(untrusted("test_output", truncate(state["last_test_output"], 2500)))
    if state["use_error_feedback"] and state["previous_patches"]:
        prior = "\n\n".join(truncate(diff, 1500) for diff in state["previous_patches"][-2:])
        parts.append(untrusted("previous_diffs", prior))
    parts.append("Call finish with a minimal unified diff.")
    return "\n".join(parts)


def _snippets(state: AgentState, ctx: RunContext) -> str:
    if not state["suspect_files"]:
        return "(none yet; use grep and read_file)"
    tool_ctx = ToolContext(repo_root=ctx.work, settings=ctx.settings, runner=ctx.runner)
    blocks: list[str] = []
    for rel in state["suspect_files"][:5]:
        try:
            text = read_file(ReadFileArgs(path=rel, start=1, end=160), tool_ctx)
        except ToolError as exc:
            text = str(exc)
        blocks.append(f"## {rel}\n{text}")
    return "\n\n".join(blocks)
