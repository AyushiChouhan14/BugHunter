"""Pytest results shared by the Docker runner, the local runner, and the verifier."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict


class TestResult(BaseModel):
    # Pytest collects classes named Test*. This is a result object, not a test.
    __test__ = False

    model_config = ConfigDict(extra="ignore")

    ok: bool
    passed: int = 0
    failed: int = 0
    errors: int = 0
    output: str = ""
    returncode: int = 0
    collection_error: bool = False


class TestRunner(Protocol):
    def run(self, repo: Path, selector: str | None, timeout: int) -> TestResult:
        """Run pytest in ``repo``. ``selector`` None means the whole suite."""


def parse_pytest_output(output: str, returncode: int) -> TestResult:
    """Read the counts pytest prints in its summary line.

    A collection or import error has a non-zero exit and zero failed tests.
    The reproducer must not treat that as "the bug was reproduced".
    """

    def grab(word: str) -> int:
        match = re.search(rf"(\d+) {word}", output)
        return int(match.group(1)) if match else 0

    failed = grab("failed")
    passed = grab("passed")
    errors = grab("error")
    collection_error = returncode != 0 and failed == 0 and passed == 0
    ok = returncode == 0 and failed == 0 and errors == 0 and passed > 0
    return TestResult(
        ok=ok,
        passed=passed,
        failed=failed,
        errors=errors,
        output=output,
        returncode=returncode,
        collection_error=collection_error,
    )


def format_result(result: TestResult) -> str:
    header = (
        f"passed={result.passed} failed={result.failed} "
        f"errors={result.errors} ok={str(result.ok).lower()}"
    )
    body = result.output.strip()
    return header if not body else f"{header}\n{body}"
