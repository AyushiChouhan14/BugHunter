"""Shared builders for agent tests. No test here calls a live model."""

from __future__ import annotations

import difflib
import os
import subprocess
from pathlib import Path

from bughunter.llm import LLMResponse, ToolCallRequest
from bughunter.sandbox.results import TestResult


def unified(rel: str, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
        )
    )


def git_init(path: Path) -> None:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=path, check=True, capture_output=True, env=env)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "commit",
            "-m",
            "init",
        ],
        cwd=path,
        check=True,
        capture_output=True,
        env=env,
    )


def finish(arguments: dict, call_id: str = "finish") -> LLMResponse:
    return LLMResponse(tool_calls=[ToolCallRequest(id=call_id, name="finish", arguments=arguments)])


def call(name: str, arguments: dict, call_id: str | None = None) -> LLMResponse:
    return LLMResponse(
        tool_calls=[ToolCallRequest(id=call_id or name, name=name, arguments=arguments)]
    )


class ScriptedRunner:
    """Pytest stand-in. Each ``run`` pops the next result, ignoring the tree."""

    def __init__(self, results: list[TestResult]) -> None:
        self.results = list(results)
        self.calls: list[str | None] = []

    def run(self, repo: Path, selector: str | None, timeout: int) -> TestResult:
        del repo, timeout
        self.calls.append(selector)
        if not self.results:
            raise RuntimeError("ScriptedRunner ran out of results")
        return self.results.pop(0)
