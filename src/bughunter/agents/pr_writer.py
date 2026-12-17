"""Write PR.md and, when the repo is a clean git checkout, commit on a new branch.

The body is filled from the run, not from a second model call, so it cannot
invent a root cause the explorer never wrote down.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from bughunter.run_context import RunContext
from bughunter.safety import ToolError
from bughunter.state import AgentState
from bughunter.textutil import slugify, truncate
from bughunter.tools.patch_tools import apply_diff, parse_diff_paths


class PRSkip(Exception):
    """The fix is verified, but this checkout should not receive a commit."""


def run_pr_writer(state: AgentState, ctx: RunContext) -> dict:
    ctx.out_dir.mkdir(parents=True, exist_ok=True)
    branch = "bughunter/" + slugify(state["issue"])
    base = ""
    note = ""
    try:
        branch, base = commit_fix(ctx.origin, state, branch)
        note = f"Committed on branch {branch}."
    except PRSkip as exc:
        note = str(exc)
    except (ToolError, subprocess.CalledProcessError, OSError) as exc:
        note = f"Verified, but the commit was not created: {exc}"
    body = (
        (ctx.origin / "PR.md").read_text()
        if (ctx.origin / "PR.md").is_file()
        else render_pr(state, branch, base or "(current)")
    )
    pr_path = ctx.out_dir / "PR.md"
    pr_path.write_text(body)
    if state["current_patch"]:
        diff = state["current_patch"]
        (ctx.out_dir / "fix.diff").write_text(diff if diff.endswith("\n") else diff + "\n")
    if state["repro_content"]:
        (ctx.out_dir / "repro_test.py").write_text(state["repro_content"])
    github_note = ""
    if ctx.settings.open_github and note.startswith("Committed"):
        github_note = _try_github(ctx, state, branch, base, body)
    verdict = " ".join(part for part in (state["verdict"], note, github_note) if part)
    return {
        "status": "done",
        "pr_branch": branch if note.startswith("Committed") else None,
        "pr_base": base or None,
        "pr_path": str(pr_path),
        "verdict": verdict.strip(),
    }


def render_pr(state: AgentState, branch: str, base: str) -> str:
    hypothesis = state["notes"][0] if state["notes"] else "The issue describes the failure."
    files = ", ".join(parse_diff_paths(state["current_patch"] or "")) or "(none)"
    tests = state["repro_test"] or "(none — reproducer was off)"
    verified = (
        "The reproducing test failed on the unpatched code and passed after the patch. "
        if state["repro_test"]
        else "No reproducing test was required for this config. "
    )
    diff = truncate(state["current_patch"] or "", 4000)
    title = "fix: " + slugify(state["issue"]).replace("-", " ")
    return (
        f"# {title}\n\n"
        f"Branch: `{branch}`\n"
        f"Base: `{base}`\n\n"
        f"## Root cause\n{hypothesis}\n\n"
        f"## What changed\nFiles: {files}\n\n```diff\n{diff}\n```\n\n"
        f"## Tests added\n{tests}\n\n"
        "## Risks\n"
        "- Only the sandbox suite and the new reproducing test were checked.\n"
        "- Behavior those tests do not cover can still regress.\n\n"
        "## How verified\n"
        f"- {verified}\n"
        "- The full visible pytest suite passed in the sandbox.\n"
        "- Existing test files were not modified.\n"
        f"- Patch attempts: {state['attempts']}\n"
    )


def commit_fix(origin: Path, state: AgentState, branch: str) -> tuple[str, str]:
    if not (origin / ".git").exists():
        raise PRSkip(
            "Repo is not a git repository. Wrote PR.md and fix.diff to the output directory."
        )
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=origin,
        capture_output=True,
        text=True,
    )
    if status.stdout.strip():
        raise PRSkip(
            "Working tree is dirty. Left it untouched and wrote artifacts to the output directory."
        )
    current = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=origin,
        capture_output=True,
        text=True,
    )
    base = current.stdout.strip()
    if not base:
        raise PRSkip("HEAD is detached. Not creating a commit.")
    if not (state.get("current_patch") or "").strip():
        raise PRSkip("No patch to commit. Wrote the run artifacts only.")
    taken = subprocess.run(
        ["git", "branch", "--list", branch],
        cwd=origin,
        capture_output=True,
        text=True,
    )
    if taken.stdout.strip():
        branch = f"{branch}-{int(time.time())}"
    git = _git_cmd()
    subprocess.run(
        [*git, "checkout", "-b", branch],
        cwd=origin,
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        apply_diff(origin, state["current_patch"] or "")
        if state["repro_test"] and state["repro_content"]:
            dest = origin / state["repro_test"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(state["repro_content"])
        (origin / "PR.md").write_text(render_pr(state, branch, base))
        subprocess.run([*git, "add", "-A"], cwd=origin, check=True, capture_output=True, text=True)
        subprocess.run(
            [*git, "commit", "-m", _commit_message(state)],
            cwd=origin,
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        subprocess.run([*git, "checkout", base], cwd=origin, capture_output=True)
        subprocess.run([*git, "branch", "-D", branch], cwd=origin, capture_output=True)
        raise
    return branch, base


def _try_github(ctx: RunContext, state: AgentState, branch: str, base: str, body: str) -> str:
    import os

    from bughunter.github_pr import open_owned_pr

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return "GitHub PR skipped: no GITHUB_TOKEN."
    try:
        url = open_owned_pr(
            origin=ctx.origin,
            branch=branch,
            base=base,
            title="fix: " + slugify(state["issue"]).replace("-", " "),
            body=body,
            token=token,
        )
    except Exception as exc:
        return f"GitHub PR was not opened: {exc}"
    return f"GitHub: {url}"


def _commit_message(state: AgentState) -> str:
    title = "fix: " + slugify(state["issue"]).replace("-", " ")
    detail = state["notes"][-1] if state["notes"] else "Verified by the Bug Hunter suite."
    return f"{title}\n\n{detail}\n"


def _git_cmd() -> list[str]:
    """Pass an identity only when git has none, and never write git config."""
    probe = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True)
    cmd = ["git"]
    if probe.returncode != 0 or not probe.stdout.strip():
        cmd.extend(["-c", "user.name=Bug Hunter", "-c", "user.email=bughunter@example.com"])
    return cmd
