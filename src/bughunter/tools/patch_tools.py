"""Unified diffs.

The fixer submits a diff. We reject it before ``git apply`` if it touches
tests or config that could silence pytest, and we apply it on a throwaway
copy when the model asks ``apply_patch`` so a failed experiment does not
stick to the working tree.
"""

from __future__ import annotations

import ast
import subprocess
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from bughunter.safety import ToolError, is_protected_path, resolve_in_repo
from bughunter.sandbox.workspace import copy_repo
from bughunter.tools.context import ToolContext


class ApplyPatchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diff: str = Field(description="Unified diff with a/ and b/ prefixes")


class WriteTestArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(description="New file under tests/, named test_*.py")
    content: str = Field(description="Full pytest module source")


def parse_diff_paths(diff: str) -> list[str]:
    paths: list[str] = []
    for line in diff.splitlines():
        if not line.startswith(("+++ ", "--- ")):
            continue
        raw = line[4:].strip().split("\t", 1)[0].strip()
        if raw == "/dev/null":
            continue
        if raw.startswith(("a/", "b/")):
            raw = raw[2:]
        if raw and raw not in paths:
            paths.append(raw)
    return paths


def changed_line_count(diff: str) -> int:
    count = 0
    for line in diff.splitlines():
        if line.startswith(("+++", "---")):
            continue
        if line.startswith(("+", "-")):
            count += 1
    return count


def check_patch_safety(diff: str, max_diff_lines: int) -> list[str]:
    """Raise ``ToolError`` when a diff should never be applied. Return its paths."""
    if "@@" not in diff:
        raise ToolError("not a unified diff (missing hunk headers)")
    count = changed_line_count(diff)
    if count == 0:
        raise ToolError("diff does not change any lines")
    if count > max_diff_lines:
        raise ToolError(f"diff changes {count} lines; limit is {max_diff_lines}")
    paths = parse_diff_paths(diff)
    if not paths:
        raise ToolError("diff does not name any files")
    for rel in paths:
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts:
            raise ToolError(f"path escapes repository root: {rel}")
        if is_protected_path(rel):
            raise ToolError(f"refusing to edit protected path: {rel}")
    return paths


def apply_diff(repo: Path, diff: str) -> None:
    """Apply a unified diff with ``git apply``. Works even when ``repo`` is not a git repo."""
    payload = diff if diff.endswith("\n") else diff + "\n"
    proc = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", "-"],
        input=payload,
        text=True,
        cwd=repo,
        capture_output=True,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "git apply failed").strip()
        raise ToolError(detail)


def apply_patch(args: ApplyPatchArgs, ctx: ToolContext) -> str:
    """Safety-check the diff and apply it on a throwaway copy.

    The copy is discarded. The verifier is what actually keeps a patch, and
    only the diff passed to ``finish`` is that patch.
    """
    paths = check_patch_safety(args.diff, ctx.settings.max_diff_lines)
    with tempfile.TemporaryDirectory(prefix="bughunter-patch-") as tmp:
        scratch = Path(tmp) / "repo"
        copy_repo(ctx.repo_root, scratch)
        apply_diff(scratch, args.diff)
    joined = ", ".join(paths)
    return f"patch applies cleanly to: {joined}"


def write_test(args: WriteTestArgs, ctx: ToolContext) -> str:
    """Create one new pytest file. Overwriting an existing test is refused."""
    rel = Path(args.path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ToolError("test path must be relative to the repo root")
    if "tests" not in rel.parts or "hidden_tests" in rel.parts:
        raise ToolError("new tests must live under tests/")
    if not (rel.name.startswith("test_") and rel.name.endswith(".py")):
        raise ToolError("test file name must match test_*.py")
    if len(args.content) > 20_000:
        raise ToolError("test content is too large")
    try:
        tree = ast.parse(args.content)
    except SyntaxError as exc:
        raise ToolError(f"test is not valid Python: {exc}") from exc
    names = [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]
    if not names:
        raise ToolError("test file must define at least one test_ function")
    target = resolve_in_repo(ctx.repo_root, args.path)
    if target.exists():
        raise ToolError("refusing to overwrite an existing file")
    target.parent.mkdir(parents=True, exist_ok=True)
    text = args.content if args.content.endswith("\n") else args.content + "\n"
    target.write_text(text)
    return f"wrote {args.path} with {', '.join(names)}"


def count_test_functions(repo: Path) -> int:
    """Count ``test_*`` functions. A drop means a patch removed coverage."""
    count = 0
    for path in repo.rglob("*.py"):
        if any(part in SKIP_COUNT for part in path.parts):
            continue
        rel_parts = path.relative_to(repo).parts
        if "tests" not in rel_parts and not path.name.startswith("test_"):
            continue
        try:
            tree = ast.parse(path.read_text())
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "test_"
            ):
                count += 1
    return count


SKIP_COUNT = {".git", ".venv", "venv", "__pycache__", "hidden_tests"}
