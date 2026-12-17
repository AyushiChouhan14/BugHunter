"""LLM client.

Every model call goes through this module so token counts stay honest and tests
can substitute ``FakeLLM``. Models without native tool calling can still drive
the loop: if a response has no tool calls, we look for a JSON object in the text.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field


class ToolCallRequest(BaseModel):
    """One tool call, whether it came from the provider or from JSON-in-text."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    arguments: dict = Field(default_factory=dict)


class LLMResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: str = ""
    tool_calls: list[ToolCallRequest] = Field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLM(Protocol):
    def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        """Return the next assistant turn."""


@dataclass
class FakeLLM:
    """Scripted model for tests. Each ``complete`` pops the next response."""

    steps: list[LLMResponse]
    calls: list[dict] = field(default_factory=list)

    def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        names = []
        for tool in tools:
            function = tool.get("function", {})
            names.append(function.get("name", ""))
        self.calls.append({"messages": messages, "tools": names})
        if not self.steps:
            raise RuntimeError("FakeLLM ran out of scripted responses")
        return self.steps.pop(0)


class LiveLLM:
    """LiteLLM wrapper. The import is lazy so unit tests do not load providers."""

    def __init__(self, model: str) -> None:
        self.model = model

    def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        import litellm

        kwargs: dict = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = tools
        raw = litellm.completion(**kwargs)
        message = raw.choices[0].message
        calls = _native_tool_calls(getattr(message, "tool_calls", None) or [])
        content = message.content or ""
        if not calls and content:
            calls = parse_loose_tool_calls(content)
        usage = getattr(raw, "usage", None)
        prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion = int(getattr(usage, "completion_tokens", 0) or 0)
        return LLMResponse(
            content=content,
            tool_calls=calls,
            prompt_tokens=prompt,
            completion_tokens=completion,
        )


def parse_loose_tool_calls(content: str) -> list[ToolCallRequest]:
    """Pull tool calls out of assistant text.

    Some open models ignore the tools API and print JSON instead. Accepting
    that shape keeps the same loop working without pretending the text is code
    we should exec.
    """
    found: list[ToolCallRequest] = []
    for obj in _json_objects(content[:20_000]):
        name = obj.get("tool") or obj.get("name")
        if not isinstance(name, str) or not name:
            continue
        raw_args = obj.get("args", obj.get("arguments", {}))
        if isinstance(raw_args, str):
            try:
                raw_args = json.loads(raw_args) if raw_args else {}
            except json.JSONDecodeError:
                continue
        if not isinstance(raw_args, dict):
            continue
        found.append(
            ToolCallRequest(id=f"loose-{uuid.uuid4().hex[:8]}", name=name, arguments=raw_args)
        )
    return found


def _json_objects(text: str) -> list[dict]:
    decoder = json.JSONDecoder()
    found: list[dict] = []
    index = 0
    while index < len(text):
        if text[index] == "{":
            try:
                obj, end = decoder.raw_decode(text, index)
            except json.JSONDecodeError:
                index += 1
                continue
            if isinstance(obj, dict):
                found.append(obj)
            index = end
            continue
        index += 1
    return found


def _native_tool_calls(raw_calls: list) -> list[ToolCallRequest]:
    calls: list[ToolCallRequest] = []
    for index, raw in enumerate(raw_calls):
        function = getattr(raw, "function", None)
        name = getattr(function, "name", None) if function is not None else None
        if name is None and isinstance(raw, dict):
            function = raw.get("function", {})
            name = function.get("name")
            arguments = function.get("arguments", {})
            call_id = raw.get("id") or f"call-{index}"
        else:
            arguments = getattr(function, "arguments", {}) if function is not None else {}
            call_id = getattr(raw, "id", None) or f"call-{index}"
        if not name:
            continue
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments) if arguments else {}
            except json.JSONDecodeError:
                arguments = {}
        if not isinstance(arguments, dict):
            arguments = {}
        calls.append(ToolCallRequest(id=str(call_id), name=str(name), arguments=arguments))
    return calls
