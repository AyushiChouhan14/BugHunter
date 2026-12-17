"""Turn a pytest failure into a user-style issue.

The draft keeps the assertion text and drops paths and line numbers. A model
may rewrite that draft, but the rewrite is discarded if a path sneaks back in.
The agent is not supposed to be told which line was mutated.
"""

from __future__ import annotations

import re

from bughunter.llm import LLM

_PATH_LINE = re.compile(r"[\w./\\-]+\.py:\d+|\bline \d+\b", re.IGNORECASE)

_REWRITE = (
    "Rewrite the bug report in a short, natural user voice. "
    "Do not include file paths, line numbers, or a patch. "
    "Do not mention that the bug was injected."
)


def make_issue_text(test_name: str, failure_output: str, llm: LLM | None = None) -> str:
    draft = render_draft(test_name, safe_failure_summary(failure_output))
    if llm is None:
        return draft
    response = llm.complete(
        [
            {"role": "system", "content": _REWRITE},
            {"role": "user", "content": draft},
        ],
        tools=[],
    )
    cleaned = drop_secret_lines(response.content)
    if not cleaned.strip() or _PATH_LINE.search(cleaned):
        return draft
    return cleaned if cleaned.endswith("\n") else cleaned + "\n"


def render_draft(test_name: str, summary: str) -> str:
    readable = test_name.removeprefix("test_").replace("_", " ")
    return (
        f"I hit a failure around {readable}.\n\n"
        f"The test reported:\n{summary}\n\n"
        "Please fix the implementation. I did not change the tests, "
        "and I do not know which line is wrong.\n"
    )


def safe_failure_summary(output: str) -> str:
    kept: list[str] = []
    for line in output.splitlines():
        if _PATH_LINE.search(line):
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith(">"):
            continue
        if stripped.startswith("E "):
            stripped = stripped[2:].strip()
        if "Error" in stripped or stripped.startswith("assert"):
            if stripped not in kept:
                kept.append(stripped)
    return "\n".join(kept[:8]) or "the test failed"


def drop_secret_lines(text: str) -> str:
    lines = [line for line in text.splitlines() if not _PATH_LINE.search(line)]
    return "\n".join(lines).strip()
