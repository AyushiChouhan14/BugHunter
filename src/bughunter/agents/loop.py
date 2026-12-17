"""ReAct loop: the model asks for a tool, we run it, the result goes back in.

The loop stops when the model calls finish, when it stops calling tools, or
when a budget is hit. Tool results are truncated before they re-enter the prompt.
"""

from __future__ import annotations

import json
import time

from pydantic import BaseModel, ValidationError

from bughunter.llm import LLMResponse, ToolCallRequest
from bughunter.run_context import RunContext
from bughunter.state import AgentState
from bughunter.textutil import truncate
from bughunter.tools.context import ToolContext
from bughunter.tools.registry import build_registry, dispatch, finish_schema, openai_schema


def run_agent_loop(
    *,
    system_prompt: str,
    user_message: str,
    state: AgentState,
    ctx: RunContext,
    allowed: list[str],
    max_tool_calls: int,
    finish_model: type[BaseModel],
    phase: str,
) -> dict:
    registry = build_registry()
    tool_ctx = ToolContext(repo_root=ctx.work, settings=ctx.settings, runner=ctx.runner)
    schemas = [openai_schema(registry[name]) for name in allowed if name in registry]
    schemas.append(finish_schema(finish_model))
    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]
    trajectory = list(state["trajectory"])
    tokens = state["tokens_used"]
    steps = state["tool_steps"]
    phase_calls = 0
    finish: dict | None = None

    def snapshot(**extra: object) -> dict:
        payload = {
            "trajectory": trajectory,
            "tokens_used": tokens,
            "tool_steps": steps,
            "finish": finish,
            "status": state["status"],
        }
        payload.update(extra)
        return payload

    for _ in range(max_tool_calls):
        reason = _over_budget(state, ctx, tokens, steps)
        if reason:
            return snapshot(
                status="failed",
                failure_tag="budget_exceeded",
                verdict=f"Stopped: {reason}.",
            )
        try:
            response = ctx.llm.complete(messages, schemas)
        except Exception as exc:
            return snapshot(
                status="failed",
                failure_tag="llm_error",
                verdict=f"LLM call failed: {exc}",
            )
        tokens += response.prompt_tokens + response.completion_tokens
        if tokens > ctx.settings.max_tokens:
            return snapshot(
                status="failed",
                failure_tag="budget_exceeded",
                verdict="Stopped: token budget.",
            )
        calls = list(response.tool_calls)
        if not calls and response.content:
            calls = _loose_calls(response.content)
        if not calls:
            trajectory.append(
                {
                    "name": "message",
                    "args": {},
                    "result_summary": truncate(response.content, ctx.settings.max_output_chars),
                    "phase": phase,
                }
            )
            break
        messages.append(_assistant_message(response, calls))
        for call in calls:
            phase_calls += 1
            steps += 1
            if phase_calls > max_tool_calls or steps > ctx.settings.max_tool_calls_total:
                trajectory.append(_record(call, "ERROR: tool-call budget reached", phase))
                return snapshot(
                    status="failed",
                    failure_tag="budget_exceeded",
                    verdict="Stopped: tool-call budget.",
                )
            if call.name == "finish":
                try:
                    finish = finish_model.model_validate(call.arguments).model_dump()
                    summary = "finish accepted"
                    stop = True
                except ValidationError as exc:
                    finish = None
                    summary = "ERROR: " + truncate(str(exc), 500)
                    stop = False
                trajectory.append(_record(call, summary, phase))
                messages.append(_tool_message(call.id, summary))
                if stop:
                    return snapshot()
                continue
            if call.name not in allowed:
                result = f"ERROR: tool not allowed in this phase: {call.name}"
            else:
                result = dispatch(registry, call.name, call.arguments, tool_ctx)
            trajectory.append(_record(call, result, phase))
            messages.append(_tool_message(call.id, result))
            if time.time() - state["started_at"] > ctx.settings.max_wall_clock_s:
                return snapshot(
                    status="failed",
                    failure_tag="budget_exceeded",
                    verdict="Stopped: wall clock.",
                )
    return snapshot()


def _over_budget(state: AgentState, ctx: RunContext, tokens: int, steps: int) -> str | None:
    if time.time() - state["started_at"] > ctx.settings.max_wall_clock_s:
        return "wall clock"
    if tokens > ctx.settings.max_tokens:
        return "token budget"
    if steps > ctx.settings.max_tool_calls_total:
        return "tool-call budget"
    return None


def _loose_calls(content: str) -> list[ToolCallRequest]:
    from bughunter.llm import parse_loose_tool_calls

    return parse_loose_tool_calls(content)


def _record(call: ToolCallRequest, summary: str, phase: str) -> dict:
    return {
        "name": call.name,
        "args": _public_args(call.arguments),
        "result_summary": summary,
        "phase": phase,
    }


def _public_args(args: dict) -> dict:
    clean: dict = {}
    for key, value in args.items():
        if isinstance(value, str) and len(value) > 2000:
            clean[key] = truncate(value, 2000)
        else:
            clean[key] = value
    return clean


def _assistant_message(response: LLMResponse, calls: list[ToolCallRequest]) -> dict:
    return {
        "role": "assistant",
        "content": response.content or "",
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
            }
            for call in calls
        ],
    }


def _tool_message(call_id: str, content: str) -> dict:
    return {"role": "tool", "tool_call_id": call_id, "content": content}
