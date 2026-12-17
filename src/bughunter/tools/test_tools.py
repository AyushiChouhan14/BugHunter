"""Ask the sandbox to run pytest. The verifier does not trust this tool's word."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from bughunter.safety import ToolError
from bughunter.sandbox.results import format_result
from bughunter.tools.context import ToolContext

_SELECTOR = re.compile(r"[\w./:\-\[\]=, *]+")


class RunTestsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selector: str = Field(default="", description="Pytest node id or path. Empty runs the suite.")


def run_tests(args: RunTestsArgs, ctx: ToolContext) -> str:
    if ctx.runner is None:
        raise ToolError("no test runner configured")
    selector = args.selector.strip() or None
    if selector and _SELECTOR.fullmatch(selector) is None:
        raise ToolError("selector has unsupported characters")
    result = ctx.runner.run(ctx.repo_root, selector, ctx.settings.sandbox_timeout_s)
    return format_result(result)
