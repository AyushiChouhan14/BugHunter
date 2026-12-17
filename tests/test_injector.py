import json
import shutil
from pathlib import Path

from benchmark.inject_bugs import apply_site, generate_tasks, list_sites
from benchmark.make_issue_text import make_issue_text
from benchmark.scoring import materialize_task
from bughunter.sandbox.local_runner import LocalRunner

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmark" / "fixtures" / "samplelib"


def test_mutations_splice_one_expression():
    source = "def f(n):\n    return n > 0\n"
    site = next(item for item in list_sites(source) if item.kind == "flip_compare")
    mutated = apply_site(source, site.key)
    assert mutated is not None
    assert "n < 0" in mutated
    assert "def f(n):" in mutated

    sliced = "def first_n(items, n):\n    return items[:n]\n"
    site = next(item for item in list_sites(sliced) if item.kind == "off_by_one_slice")
    assert "n - 1" in apply_site(sliced, site.key)

    ranged = "def count_up(n):\n    return list(range(n))\n"
    site = next(item for item in list_sites(ranged) if item.kind == "off_by_one_range")
    assert "n - 1" in apply_site(ranged, site.key)

    default = "def repeat(text, times=2):\n    return text * times\n"
    site = next(item for item in list_sites(default) if item.kind == "change_default")
    assert "times=3" in apply_site(default, site.key)

    flag = "def greet(name, excited=False):\n    return name\n"
    site = next(item for item in list_sites(flag) if item.kind == "change_default")
    assert "excited=True" in apply_site(flag, site.key)

    both = "def both(a, b):\n    return a and b\n"
    site = next(item for item in list_sites(both) if item.kind == "flip_boolop")
    assert "a or b" in apply_site(both, site.key)

    guard = "def safe_div(a, b):\n    if b == 0:\n        return None\n    return a / b\n"
    site = next(item for item in list_sites(guard) if item.kind == "remove_guard")
    removed = apply_site(guard, site.key)
    assert "if b == 0" not in removed
    assert "return a / b" in removed

    swapped = (
        "def subtract(a, b):\n"
        "    return a - b\n\n\n"
        "def balance_after(balance, debit):\n"
        "    return subtract(balance, debit)\n"
    )
    site = next(item for item in list_sites(swapped) if item.kind == "swap_args")
    assert "subtract(debit, balance)" in apply_site(swapped, site.key)


def test_issue_text_drops_paths():
    output = (
        "samplelib/ops.py:4: in is_positive\n"
        "    return n > 0\n"
        "E   AssertionError: 1 should be positive\n"
    )
    issue = make_issue_text("test_is_positive", output)
    assert ".py:" not in issue
    assert "1 should be positive" in issue


def test_generated_task_hides_one_failing_test(tmp_path: Path):
    tasks = generate_tasks(FIXTURE, tmp_path / "tasks", count=1)
    assert len(tasks) == 1
    issue = (tasks[0] / "issue.md").read_text()
    assert ".py:" not in issue
    meta = json.loads((tasks[0] / "meta.json").read_text())
    repo = tmp_path / "repo"
    materialize_task(tasks[0], repo, ROOT)
    visible = (repo / meta["visible_test"]).read_text()
    assert f"def {meta['hidden_test']}" not in visible
    shutil.copytree(tasks[0] / "hidden_tests", repo / "hidden_tests")
    buggy = LocalRunner().run(repo, "hidden_tests", 30)
    assert not buggy.ok
    (repo / meta["file"]).write_text((FIXTURE / meta["file"]).read_text())
    restored = LocalRunner().run(repo, "hidden_tests", 30)
    assert restored.ok
