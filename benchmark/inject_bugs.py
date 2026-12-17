"""AST mutations that become benchmark tasks.

A mutation is kept only when the clean suite passed and the mutated suite
fails at least one test. One of those failing tests is moved into
``hidden_tests/`` so the agent never sees the assertion it is graded on.
The rest of the file is left as the original source, with one expression
spliced, so the bug is a small edit rather than a reformatted file.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from benchmark.make_issue_text import make_issue_text  # noqa: E402
from bughunter.llm import LLM  # noqa: E402
from bughunter.sandbox.local_runner import LocalRunner  # noqa: E402
from bughunter.sandbox.workspace import copy_repo  # noqa: E402

FLIP = {
    ast.Lt: ast.Gt,
    ast.Gt: ast.Lt,
    ast.LtE: ast.GtE,
    ast.GtE: ast.LtE,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
}

_NODE_ID = re.compile(r"(tests/\S+::test_\w+)")


@dataclass
class Site:
    key: tuple
    kind: str
    description: str
    lineno: int
    node: ast.AST
    span: tuple[int, int, int, int]


def list_sites(source: str) -> list[Site]:
    return _iter_sites(ast.parse(source))


def apply_site(source: str, key: tuple) -> str | None:
    for site in _iter_sites(ast.parse(source)):
        if site.key != key:
            continue
        if site.kind == "remove_guard":
            return _delete_statement(source, site.node)
        _rewrite(site.node, site.kind)
        return _splice(source, site.span, ast.unparse(site.node))
    return None


def generate_tasks(
    fixture: Path,
    out_dir: Path,
    count: int = 30,
    llm: LLM | None = None,
) -> list[Path]:
    """Write up to ``count`` task folders. Returns the directories created."""
    fixture = fixture.resolve()
    project = ROOT
    if out_dir.exists():
        for child in out_dir.glob("task_*"):
            if child.is_dir():
                shutil.rmtree(child)
    out_dir.mkdir(parents=True, exist_ok=True)
    _require_clean(fixture)
    digest = hash_tree(fixture)
    repo_ref = _repo_ref(fixture, project)
    candidates = _candidates(fixture)
    created: list[Path] = []
    seen: set[str] = set()
    for rel, site in candidates:
        if len(created) >= count:
            break
        source = (fixture / rel).read_text()
        mutated = apply_site(source, site.key)
        if not mutated or mutated == source:
            continue
        fingerprint = hashlib.sha256(mutated.encode()).hexdigest()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        task = _try_task(
            fixture=fixture,
            out_dir=out_dir,
            index=len(created) + 1,
            rel=rel,
            site=site,
            mutated=mutated,
            digest=digest,
            repo_ref=repo_ref,
            llm=llm,
        )
        if task is not None:
            created.append(task)
    return created


def hash_tree(root: Path) -> str:
    digest = hashlib.sha256()
    files = [
        path
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    ]
    for path in sorted(files, key=lambda item: item.relative_to(root).as_posix()):
        rel = path.relative_to(root).as_posix()
        digest.update(rel.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def failing_nodeids(output: str) -> list[str]:
    found: list[str] = []
    for line in output.splitlines():
        if "FAILED" not in line:
            continue
        match = _NODE_ID.search(line)
        if match:
            found.append(match.group(1))
    return list(dict.fromkeys(found))


def split_test(source: str, func_name: str) -> tuple[str, str]:
    """Return ``(visible_module, hidden_module)`` after lifting one test out."""
    tree = ast.parse(source)
    target = None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            target = node
            break
    if target is None:
        raise RuntimeError(f"cannot find {func_name}")
    lines = source.splitlines(keepends=True)
    start = target.decorator_list[0].lineno if target.decorator_list else target.lineno
    end = target.end_lineno or target.lineno
    func_src = "".join(lines[start - 1 : end])
    visible = "".join(lines[: start - 1] + lines[end:])
    visible = re.sub(r"\n{3,}", "\n\n", visible).strip() + "\n"
    header = _needed_imports(source, func_src)
    hidden = header + "\n" + func_src if header else func_src
    if not hidden.endswith("\n"):
        hidden += "\n"
    return visible, hidden


def _needed_imports(source: str, func_src: str) -> str:
    """Keep imports the extracted test actually names, so hidden files stay lint-clean."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    kept: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            names = [alias.asname or alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [alias.asname or alias.name for alias in node.names]
        else:
            continue
        if any(re.search(rf"\b{re.escape(name)}\b", func_src) for name in names):
            kept.append("".join(lines[node.lineno - 1 : node.end_lineno]))
    return "".join(kept).strip() + ("\n" if kept else "")


def _require_clean(fixture: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="bughunter-clean-") as tmp:
        scratch = Path(tmp) / "repo"
        copy_repo(fixture, scratch)
        result = LocalRunner().run(scratch, None, 60)
    if not result.ok:
        raise RuntimeError("fixture tests must pass before injection:\n" + result.output)


def _candidates(fixture: Path) -> list[tuple[str, Site]]:
    found: list[tuple[str, Site]] = []
    for path in _library_files(fixture):
        rel = path.relative_to(fixture).as_posix()
        for site in list_sites(path.read_text()):
            found.append((rel, site))
    found.sort(key=lambda item: (item[0], item[1].lineno, item[1].key[1], item[1].kind))
    return found


def _try_task(
    *,
    fixture: Path,
    out_dir: Path,
    index: int,
    rel: str,
    site: Site,
    mutated: str,
    digest: str,
    repo_ref: str,
    llm: LLM | None,
) -> Path | None:
    with tempfile.TemporaryDirectory(prefix="bughunter-mut-") as tmp:
        scratch = Path(tmp) / "repo"
        copy_repo(fixture, scratch)
        (scratch / rel).write_text(mutated)
        result = LocalRunner().run(scratch, None, 60)
        if result.failed < 1:
            return None
        nodeids = failing_nodeids(result.output)
        if not nodeids:
            return None
        nodeid = nodeids[0]
        func = nodeid.split("::", 1)[1].split("[", 1)[0]
        test_rel = nodeid.split("::", 1)[0]
        visible, hidden = split_test((fixture / test_rel).read_text(), func)
        (scratch / test_rel).write_text(visible)
        hidden_dir = scratch / "hidden_tests"
        hidden_dir.mkdir()
        (hidden_dir / "test_hidden.py").write_text(hidden)
        hidden_result = LocalRunner().run(scratch, "hidden_tests", 60)
        if hidden_result.ok or hidden_result.failed < 1:
            return None
        task = out_dir / f"task_{index:03d}"
        (task / "hidden_tests").mkdir(parents=True)
        (task / "visible" / Path(test_rel).parent).mkdir(parents=True)
        hidden_path = task / "hidden_tests" / "test_hidden.py"
        visible_path = task / "visible" / test_rel
        hidden_path.write_text(hidden)
        visible_path.write_text(visible)
        _lint_generated(hidden_path)
        _lint_generated(visible_path)
        (task / "mutation.json").write_text(
            json.dumps({"path": rel, "content": mutated}, indent=2) + "\n"
        )
        (task / "issue.md").write_text(
            make_issue_text(func, result.output, llm),
        )
        meta = {
            "id": task.name,
            "repo": repo_ref,
            "fixture_hash": digest,
            "mutation": site.kind,
            "file": rel,
            "lineno": site.lineno,
            "description": site.description,
            "hidden_test": func,
            "visible_test": test_rel,
        }
        (task / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        return task


def _lint_generated(path: Path) -> None:
    """Match project style so generated tests do not fail ruff in CI."""
    sibling = Path(sys.executable).with_name("ruff")
    ruff = str(sibling) if sibling.is_file() else shutil.which("ruff")
    if ruff is None:
        return
    subprocess.run([ruff, "check", "--fix", str(path)], capture_output=True)
    subprocess.run([ruff, "format", str(path)], capture_output=True)


def _library_files(fixture: Path) -> list[Path]:
    files: list[Path] = []
    for path in fixture.rglob("*.py"):
        parts = path.relative_to(fixture).parts
        if any(part in {"tests", "hidden_tests", "__pycache__"} for part in parts):
            continue
        if path.name == "conftest.py":
            continue
        files.append(path)
    return sorted(files)


def _repo_ref(fixture: Path, project: Path) -> str:
    try:
        return fixture.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return str(fixture.resolve())


def _iter_sites(tree: ast.AST) -> list[Site]:
    defined = {node.name for node in getattr(tree, "body", []) if isinstance(node, ast.FunctionDef)}
    collector = _Collector(defined)
    collector.visit(tree)
    sites = list(collector.sites)
    for stmts in _stmt_lists(tree):
        for index, stmt in enumerate(stmts):
            if index < len(stmts) - 1 and _is_guard(stmt):
                sites.append(_make_site(stmt, "remove_guard", "remove_guard"))
    return sites


def _stmt_lists(tree: ast.AST) -> list[list[ast.stmt]]:
    found: list[list[ast.stmt]] = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(node, field, None)
            if (
                isinstance(stmts, list)
                and stmts
                and all(isinstance(item, ast.stmt) for item in stmts)
            ):
                found.append(stmts)
    return found


def _is_guard(stmt: ast.stmt) -> bool:
    if not isinstance(stmt, ast.If) or stmt.orelse or len(stmt.body) != 1:
        return False
    body = stmt.body[0]
    if isinstance(body, ast.Raise):
        return True
    return (
        isinstance(body, ast.Return)
        and isinstance(body.value, ast.Constant)
        and body.value.value is None
    )


class _Collector(ast.NodeVisitor):
    def __init__(self, defined: set[str]) -> None:
        self.defined = defined
        self.sites: list[Site] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._defaults(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._defaults(node)
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        if len(node.ops) == 1 and type(node.ops[0]) in FLIP:
            current = type(node.ops[0]).__name__
            flipped = FLIP[type(node.ops[0])].__name__
            self._add(node, "flip_compare", f"flip_compare {current} -> {flipped}")
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        if isinstance(node.op, (ast.And, ast.Or)):
            current = "And" if isinstance(node.op, ast.And) else "Or"
            target = "Or" if current == "And" else "And"
            self._add(node, "flip_boolop", f"flip_boolop {current} -> {target}")
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if isinstance(node.slice, ast.Slice) and _slice_shiftable(node.slice):
            self._add(node, "off_by_one_slice", "off_by_one slice")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if _is_range(node) and _range_shiftable(node):
            self._add(node, "off_by_one_range", "off_by_one range")
        elif _is_swap(node, self.defined):
            assert isinstance(node.func, ast.Name)
            self._add(node, "swap_args", f"swap_args {node.func.id}")
        self.generic_visit(node)

    def _defaults(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        args = node.args
        # args[-0:] is the whole list, so only slice when defaults exist.
        if args.defaults:
            names = [arg.arg for arg in args.args[-len(args.defaults) :]]
            for name, default in zip(names, args.defaults, strict=True):
                self._maybe_default(name, default)
        for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
            if default is not None:
                self._maybe_default(arg.arg, default)

    def _maybe_default(self, name: str, default: ast.expr) -> None:
        if not isinstance(default, ast.Constant):
            return
        if isinstance(default.value, bool):
            new = not default.value
            self._add(default, "change_default", f"change_default {name} {default.value} -> {new}")
        elif isinstance(default.value, int):
            self._add(
                default,
                "change_default",
                f"change_default {name} {default.value} -> {default.value + 1}",
            )

    def _add(self, node: ast.AST, kind: str, description: str) -> None:
        self.sites.append(_make_site(node, kind, description))


def _make_site(node: ast.AST, kind: str, description: str) -> Site:
    span = (node.lineno, node.col_offset, node.end_lineno or node.lineno, node.end_col_offset or 0)
    return Site(
        key=(node.lineno, node.col_offset, kind),
        kind=kind,
        description=description,
        lineno=node.lineno,
        node=node,
        span=span,
    )


def _rewrite(node: ast.AST, kind: str) -> None:
    if kind == "flip_compare":
        assert isinstance(node, ast.Compare)
        node.ops[0] = FLIP[type(node.ops[0])]()
        return
    if kind == "flip_boolop":
        assert isinstance(node, ast.BoolOp)
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        return
    if kind == "off_by_one_slice":
        assert isinstance(node, ast.Subscript)
        sl = node.slice
        assert isinstance(sl, ast.Slice)
        if sl.upper is not None and _shiftable_down(sl.upper):
            sl.upper = _down(sl.upper)
        else:
            assert sl.lower is not None
            sl.lower = _up(sl.lower)
        return
    if kind == "off_by_one_range":
        assert isinstance(node, ast.Call)
        if len(node.args) == 1:
            node.args[0] = _down(node.args[0])
        else:
            node.args[1] = _down(node.args[1])
        return
    if kind == "swap_args":
        assert isinstance(node, ast.Call)
        node.args[0], node.args[1] = node.args[1], node.args[0]
        return
    if kind == "change_default":
        assert isinstance(node, ast.Constant)
        if isinstance(node.value, bool):
            node.value = not node.value
        else:
            node.value = int(node.value) + 1
        return
    raise RuntimeError(f"unknown mutation {kind}")


def _name(node: ast.Name) -> ast.Name:
    return ast.Name(id=node.id, ctx=ast.Load())


def _is_int(node: ast.expr) -> bool:
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, int)
        and not isinstance(node.value, bool)
    )


def _down(node: ast.expr) -> ast.expr:
    if isinstance(node, ast.Name):
        return ast.BinOp(left=_name(node), op=ast.Sub(), right=ast.Constant(1))
    if _is_int(node):
        assert isinstance(node, ast.Constant)
        return ast.Constant(int(node.value) - 1)
    raise RuntimeError("cannot shift expression down")


def _up(node: ast.expr) -> ast.expr:
    if isinstance(node, ast.Name):
        return ast.BinOp(left=_name(node), op=ast.Add(), right=ast.Constant(1))
    if _is_int(node):
        assert isinstance(node, ast.Constant)
        return ast.Constant(int(node.value) + 1)
    raise RuntimeError("cannot shift expression up")


def _shiftable_down(node: ast.expr) -> bool:
    return isinstance(node, ast.Name) or _is_int(node)


def _slice_shiftable(sl: ast.Slice) -> bool:
    if sl.upper is not None and _shiftable_down(sl.upper):
        return True
    return sl.lower is not None and _shiftable_down(sl.lower)


def _is_range(node: ast.Call) -> bool:
    return isinstance(node.func, ast.Name) and node.func.id == "range"


def _range_shiftable(node: ast.Call) -> bool:
    if len(node.args) == 1 and _shiftable_down(node.args[0]):
        return True
    return len(node.args) == 2 and _shiftable_down(node.args[1])


def _is_swap(node: ast.Call, defined: set[str]) -> bool:
    if not isinstance(node.func, ast.Name) or node.func.id not in defined:
        return False
    if len(node.args) < 2:
        return False
    return not any(isinstance(arg, ast.Starred) for arg in node.args[:2])


def _splice(source: str, span: tuple[int, int, int, int], replacement: str) -> str:
    start_line, start_col, end_line, end_col = span
    lines = source.splitlines(keepends=True)
    start = sum(len(lines[i]) for i in range(start_line - 1)) + start_col
    end = sum(len(lines[i]) for i in range(end_line - 1)) + end_col
    return source[:start] + replacement + source[end:]


def _delete_statement(source: str, node: ast.AST) -> str:
    lines = source.splitlines(keepends=True)
    del lines[node.lineno - 1 : node.end_lineno or node.lineno]
    return "".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Inject mutations and write benchmark tasks")
    parser.add_argument("--repo", type=Path, default=ROOT / "benchmark" / "fixtures" / "samplelib")
    parser.add_argument("--out", type=Path, default=ROOT / "benchmark" / "tasks")
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Rewrite issue text with BUGHUNTER_MODEL",
    )
    args = parser.parse_args(argv)
    llm = None
    if args.llm:
        from bughunter.config import Settings
        from bughunter.llm import LiveLLM

        llm = LiveLLM(Settings.from_env().model)
    tasks = generate_tasks(args.repo, args.out, args.count, llm)
    print(f"wrote {len(tasks)} tasks to {args.out}")
    if len(tasks) < args.count:
        print(f"warning: wanted {args.count} failing mutations, kept {len(tasks)}", file=sys.stderr)


if __name__ == "__main__":
    main()
