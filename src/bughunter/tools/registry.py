"""Tool schemas and the dispatcher.

Arguments are validated before the function runs. A bad path or a bad diff
comes back as text, because the model needs the error in the next turn more
than the process needs a traceback.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from bughunter.safety import ToolError
from bughunter.textutil import truncate
from bughunter.tools.context import ToolContext
from bughunter.tools.fs_tools import (
    FindSymbolArgs,
    GrepArgs,
    ListDirArgs,
    ReadFileArgs,
    find_symbol,
    grep,
    list_dir,
    read_file,
)
from bughunter.tools.git_tools import GitDiffArgs, git_diff
from bughunter.tools.patch_tools import ApplyPatchArgs, WriteTestArgs, apply_patch, write_test
from bughunter.tools.test_tools import RunTestsArgs, run_tests

ToolFunc = Callable[[BaseModel, ToolContext], str]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args_model: type[BaseModel]
    func: ToolFunc


TOOLS: tuple[Tool, ...] = (
    Tool(
        "list_dir",
        "List one directory. Names only, no recursion. Symlinks are not followed.",
        ListDirArgs,
        list_dir,
    ),
    Tool(
        "read_file",
        "Read a line window of a text file. Lines are numbered. Prefer a narrow range.",
        ReadFileArgs,
        read_file,
    ),
    Tool(
        "grep",
        "Search files for a regular expression. Results are truncated.",
        GrepArgs,
        grep,
    ),
    Tool(
        "find_symbol",
        "Find a function or class by exact name using the Python AST.",
        FindSymbolArgs,
        find_symbol,
    ),
    Tool(
        "git_diff",
        "Show the working tree diff. Read-only.",
        GitDiffArgs,
        git_diff,
    ),
    Tool(
        "apply_patch",
        "Check that a unified diff applies on a throwaway copy. Does not keep the edit. "
        "Refuses diffs that touch tests or pytest config.",
        ApplyPatchArgs,
        apply_patch,
    ),
    Tool(
        "write_test",
        "Create a new pytest file under tests/. Refuses to overwrite anything.",
        WriteTestArgs,
        write_test,
    ),
    Tool(
        "run_tests",
        "Run pytest in the sandbox. Empty selector runs the whole suite.",
        RunTestsArgs,
        run_tests,
    ),
)


def build_registry() -> dict[str, Tool]:
    return {tool.name: tool for tool in TOOLS}


def openai_schema(tool: Tool) -> dict:
    parameters = tool.args_model.model_json_schema()
    parameters.pop("title", None)
    parameters.pop("$schema", None)
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": parameters,
        },
    }


def finish_schema(model: type[BaseModel]) -> dict:
    parameters = model.model_json_schema()
    parameters.pop("title", None)
    parameters.pop("$schema", None)
    return {
        "type": "function",
        "function": {
            "name": "finish",
            "description": (
                "Call when this phase's goal is done. Do not call other tools in the same turn."
            ),
            "parameters": parameters,
        },
    }


def dispatch(registry: dict[str, Tool], name: str, args: dict, ctx: ToolContext) -> str:
    tool = registry.get(name)
    if tool is None:
        return f"ERROR: unknown tool {name}"
    try:
        parsed = tool.args_model.model_validate(args)
    except ValidationError as exc:
        return "ERROR: invalid arguments: " + truncate(str(exc), 500)
    try:
        result = tool.func(parsed, ctx)
    except ToolError as exc:
        return f"ERROR: {exc}"
    return truncate(result, ctx.settings.max_output_chars)
