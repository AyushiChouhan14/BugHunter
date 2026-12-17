"""Read-only repository tools.

Outputs are line-numbered and truncated on purpose: the model should search,
then read a window, instead of pasting a whole file into the prompt.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from bughunter.safety import ToolError, resolve_in_repo
from bughunter.tools.context import ToolContext

_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    "hidden_tests",
}


class ListDirArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(default=".", description="Directory relative to the repo root")


class ReadFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(description="File relative to the repo root")
    start: int = Field(default=1, ge=1, description="First line to return, 1-based")
    end: int | None = Field(default=None, description="Last line to return, inclusive")


class GrepArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pattern: str = Field(description="Regular expression")
    path: str = Field(default=".", description="File or directory relative to the repo root")


class FindSymbolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="Exact function or class name")


def list_dir(args: ListDirArgs, ctx: ToolContext) -> str:
    directory = resolve_in_repo(ctx.repo_root, args.path)
    if not directory.exists():
        raise ToolError(f"path does not exist: {args.path}")
    if not directory.is_dir():
        raise ToolError(f"not a directory: {args.path}")
    lines: list[str] = []
    for child in sorted(directory.iterdir(), key=lambda item: item.name):
        if child.is_symlink():
            lines.append(f"{child.name} -> symlink (not followed)")
        elif child.is_dir():
            lines.append(child.name + "/")
        else:
            lines.append(child.name)
        if len(lines) >= ctx.settings.max_list_entries:
            lines.append(f"...[truncated at {ctx.settings.max_list_entries} entries]")
            break
    return "\n".join(lines) if lines else "(empty)"


def read_file(args: ReadFileArgs, ctx: ToolContext) -> str:
    path = resolve_in_repo(ctx.repo_root, args.path)
    if not path.is_file():
        raise ToolError(f"not a file: {args.path}")
    if path.stat().st_size > ctx.settings.max_file_bytes:
        raise ToolError("file is too large to read")
    try:
        text = path.read_text()
    except UnicodeDecodeError as exc:
        raise ToolError("file is not valid text") from exc
    if "\x00" in text:
        raise ToolError("file looks binary")
    lines = text.splitlines()
    start = args.start
    window = ctx.settings.max_read_lines
    end = args.end if args.end is not None else start + window - 1
    if end < start:
        raise ToolError("end is before start")
    if end - start + 1 > window:
        end = start + window - 1
    start = min(start, len(lines) + 1)
    selected = lines[start - 1 : end]
    if not selected:
        return "(no lines in that range)"
    numbered = [f"{index}|{line}" for index, line in enumerate(selected, start=start)]
    return "\n".join(numbered)


def grep(args: GrepArgs, ctx: ToolContext) -> str:
    root = resolve_in_repo(ctx.repo_root, args.path)
    if not root.exists():
        raise ToolError(f"path does not exist: {args.path}")
    try:
        re.compile(args.pattern)
    except re.error as exc:
        raise ToolError(f"invalid regex: {exc}") from exc
    rg = _rg_path()
    if rg is not None:
        return _grep_rg(rg, args.pattern, root, ctx)
    return _grep_python(args.pattern, root, ctx)


def find_symbol(args: FindSymbolArgs, ctx: ToolContext) -> str:
    if not args.name.isidentifier():
        raise ToolError("symbol name must be an identifier")
    matches: list[str] = []
    for path in _python_files(ctx.repo_root):
        try:
            tree = ast.parse(path.read_text())
        except (SyntaxError, UnicodeDecodeError):
            continue
        rel = path.relative_to(ctx.repo_root).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if node.name != args.name:
                    continue
                kind = "class" if isinstance(node, ast.ClassDef) else "function"
                matches.append(f"{rel}:{node.lineno}: {kind} {node.name}")
                if len(matches) >= ctx.settings.max_grep_matches:
                    return "\n".join(matches)
    return "\n".join(matches) if matches else f"(no symbol named {args.name})"


def _grep_rg(rg: str, pattern: str, root: Path, ctx: ToolContext) -> str:
    cmd = [
        rg,
        "-n",
        "--no-heading",
        "--color",
        "never",
        "-m",
        str(ctx.settings.max_grep_matches),
        "-g",
        "!**/.git/**",
        "-g",
        "!**/hidden_tests/**",
        "-e",
        pattern,
        str(root),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 1:
        return "(no matches)"
    if proc.returncode not in (0, 1):
        return _grep_python(pattern, root, ctx)
    return _relativize(proc.stdout, ctx.repo_root) or "(no matches)"


def _grep_python(pattern: str, root: Path, ctx: ToolContext) -> str:
    regex = re.compile(pattern)
    lines: list[str] = []
    files = [root] if root.is_file() else _python_files(root)
    for path in files:
        if path.suffix != ".py" and root.is_file() is False:
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(ctx.repo_root).as_posix()
        for lineno, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                lines.append(f"{rel}:{lineno}:{line}")
                if len(lines) >= ctx.settings.max_grep_matches:
                    return "\n".join(lines)
    return "\n".join(lines) if lines else "(no matches)"


def _relativize(output: str, repo_root: Path) -> str:
    prefix = str(repo_root.resolve()) + os.sep
    rewritten: list[str] = []
    for line in output.splitlines():
        if line.startswith(prefix):
            line = line[len(prefix) :]
        rewritten.append(line)
    return "\n".join(rewritten)


def _python_files(root: Path) -> list[Path]:
    files: list[Path] = []
    if root.is_file():
        return [root]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name for name in dirnames if name not in _SKIP_DIRS and not name.startswith(".")
        ]
        for name in filenames:
            if name.endswith(".py"):
                files.append(Path(dirpath) / name)
    return files


def _rg_path() -> str | None:
    from shutil import which

    return which("rg")
