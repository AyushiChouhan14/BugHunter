"""Host pytest runner.

Unit tests and ``--allow-local-sandbox`` use this. It does not create a
network namespace or a memory cap. The default CLI path is ``DockerRunner``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from bughunter.sandbox.pytest_cmd import pytest_args
from bughunter.sandbox.results import TestResult, parse_pytest_output
from bughunter.textutil import truncate


class LocalRunner:
    def run(self, repo: Path, selector: str | None, timeout: int) -> TestResult:
        cmd = [sys.executable, "-m", "pytest", *pytest_args(repo, selector, str(repo))]
        env = os.environ.copy()
        env.pop("PYTEST_ADDOPTS", None)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.run(
                cmd,
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            output = _combine(exc.stdout, exc.stderr)
            return TestResult(
                ok=False,
                output=f"TIMEOUT: tests exceeded {timeout}s\n{output}",
                returncode=124,
            )
        output = truncate(_combine(proc.stdout, proc.stderr), 8000)
        return parse_pytest_output(output, proc.returncode)


def _combine(stdout: str | bytes | None, stderr: str | bytes | None) -> str:
    def text(value: str | bytes | None) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return value

    return (text(stdout) + "\n" + text(stderr)).strip()
