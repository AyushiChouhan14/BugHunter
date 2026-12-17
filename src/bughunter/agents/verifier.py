"""Apply the diff on a clean copy and trust only the sandbox result.

Success means the reproducing test now passes, the full suite passes, and the
number of tests did not drop. The model's own claim that tests passed is ignored.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from bughunter.run_context import RunContext
from bughunter.safety import ToolError
from bughunter.sandbox.workspace import copy_repo
from bughunter.state import AgentState
from bughunter.textutil import truncate
from bughunter.tools.patch_tools import (
    apply_diff,
    check_patch_safety,
    count_test_functions,
)


def run_verifier(state: AgentState, ctx: RunContext) -> dict:
    attempts = state["attempts"] + 1
    diff = state.get("current_patch") or ""
    previous = list(state["previous_patches"])
    if not diff.strip():
        return _reject(
            attempts,
            previous,
            diff,
            "patch_did_not_apply",
            "REJECTED: fixer did not produce a diff",
        )
    try:
        check_patch_safety(diff, ctx.settings.max_diff_lines)
    except ToolError as exc:
        return _reject(attempts, previous, diff, "patch_did_not_apply", f"REJECTED: {exc}")

    with tempfile.TemporaryDirectory(prefix="bughunter-sandbox-") as tmp:
        sandbox = Path(tmp) / "repo"
        copy_repo(ctx.origin, sandbox)
        if state["repro_test"] and state["repro_content"]:
            dest = sandbox / state["repro_test"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(state["repro_content"])
        before = count_test_functions(sandbox)
        try:
            apply_diff(sandbox, diff)
        except ToolError as exc:
            return _reject(
                attempts,
                previous,
                diff,
                "patch_did_not_apply",
                f"PATCH DID NOT APPLY: {exc}",
            )
        after = count_test_functions(sandbox)
        if after < before:
            return _reject(
                attempts,
                previous,
                diff,
                "tests_regress",
                f"REJECTED: test count dropped from {before} to {after}",
            )
        if state["repro_test"]:
            repro = ctx.runner.run(sandbox, state["repro_test"], ctx.settings.sandbox_timeout_s)
            if repro.output.startswith("TIMEOUT"):
                return _stop_budget(attempts, previous, repro.output)
            if not repro.ok:
                return _reject(
                    attempts,
                    previous,
                    diff,
                    "tests_regress",
                    "Repro test did not pass after the patch:\n" + repro.output,
                )
        suite = ctx.runner.run(sandbox, None, ctx.settings.sandbox_timeout_s)
        if suite.output.startswith("TIMEOUT"):
            return _stop_budget(attempts, previous, suite.output)
        if not suite.ok:
            return _reject(attempts, previous, diff, "tests_regress", suite.output)
        return {
            "attempts": attempts,
            "status": "done",
            "failure_tag": None,
            "last_test_output": truncate(suite.output, 2500),
            "verdict": "Patch passed the reproducing test and the full suite.",
            "previous_patches": previous,
        }


def run_confirm(state: AgentState, ctx: RunContext) -> dict:
    """The new test must fail on unpatched code. A pass means it missed the bug."""
    if not state["repro_content"] or not state["repro_test"]:
        feedback = state["last_test_output"] or "Reproducer did not write a test."
        return _confirm_rejected(state, feedback)
    with tempfile.TemporaryDirectory(prefix="bughunter-repro-") as tmp:
        sandbox = Path(tmp) / "repo"
        copy_repo(ctx.origin, sandbox)
        dest = sandbox / state["repro_test"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(state["repro_content"])
        result = ctx.runner.run(sandbox, state["repro_test"], ctx.settings.sandbox_timeout_s)
    if result.collection_error or (result.failed == 0 and result.passed == 0):
        feedback = "Repro test did not run:\n" + result.output
        return _confirm_rejected(state, feedback)
    if result.ok:
        feedback = (
            "Repro test passed on unpatched code, so it does not capture the bug.\n" + result.output
        )
        return _confirm_rejected(state, feedback)
    return {
        "repro_confirmed": True,
        "status": "fixing",
        "last_test_output": truncate(
            "Repro test failed on unpatched code, as required.\n" + result.output,
            2500,
        ),
    }


def _confirm_rejected(state: AgentState, feedback: str) -> dict:
    if state["repro_attempts"] >= state["max_repro_attempts"]:
        return {
            "repro_confirmed": False,
            "status": "failed",
            "failure_tag": "repro_failed",
            "last_test_output": truncate(feedback, 2500),
            "verdict": "Reproducing test never failed on the unpatched code.",
        }
    return {
        "repro_confirmed": False,
        "status": "reproducing",
        "last_test_output": truncate(feedback, 2500),
    }


def _reject(attempts: int, previous: list[str], diff: str, tag: str, output: str) -> dict:
    previous.append(diff)
    return {
        "attempts": attempts,
        "previous_patches": previous,
        "status": "verifying",
        "failure_tag": tag,
        "last_test_output": truncate(output, 2500),
        "verdict": truncate(output, 400),
    }


def _stop_budget(attempts: int, previous: list[str], output: str) -> dict:
    return {
        "attempts": attempts,
        "previous_patches": previous,
        "status": "failed",
        "failure_tag": "budget_exceeded",
        "last_test_output": truncate(output, 2500),
        "verdict": "Stopped: tests timed out.",
    }
