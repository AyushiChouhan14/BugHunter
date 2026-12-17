"""Run pytest inside a container with no network and a memory cap.

The command is built in one function so tests can prove ``--network none``
without a Docker daemon. A missing daemon becomes a failed test result, not
a traceback the model has to interpret.
"""

from __future__ import annotations

import subprocess
import uuid
from collections.abc import Callable
from pathlib import Path

from bughunter.sandbox.pytest_cmd import pytest_args
from bughunter.sandbox.results import TestResult, parse_pytest_output
from bughunter.textutil import truncate

Executor = Callable[..., subprocess.CompletedProcess]


def build_docker_cmd(
    *,
    repo: Path,
    image: str,
    selector: str | None,
    memory: str,
    cpus: str,
    pids: int,
    name: str,
) -> list[str]:
    """Argv for ``docker run``. Network is disabled and swap cannot raise the cap."""
    cmd = [
        "docker",
        "run",
        "--rm",
        "--name",
        name,
        "--network",
        "none",
        "--memory",
        memory,
        "--memory-swap",
        memory,
        "--cpus",
        cpus,
        "--pids-limit",
        str(pids),
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-v",
        f"{repo.resolve()}:/repo",
        "-w",
        "/repo",
        image,
        "python",
        "-m",
        "pytest",
        *pytest_args(repo, selector, "/repo"),
    ]
    return cmd


class DockerRunner:
    def __init__(
        self,
        image: str = "bughunter-sandbox",
        memory: str = "1g",
        cpus: str = "2",
        pids: int = 256,
        executor: Executor | None = None,
    ) -> None:
        self.image = image
        self.memory = memory
        self.cpus = cpus
        self.pids = pids
        self.executor = executor or subprocess.run

    def run(self, repo: Path, selector: str | None, timeout: int) -> TestResult:
        name = f"bughunter-{uuid.uuid4().hex[:8]}"
        cmd = build_docker_cmd(
            repo=repo,
            image=self.image,
            selector=selector,
            memory=self.memory,
            cpus=self.cpus,
            pids=self.pids,
            name=name,
        )
        try:
            proc = self.executor(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            subprocess.run(["docker", "kill", name], capture_output=True)
            output = _combine(exc.stdout, exc.stderr)
            return TestResult(
                ok=False,
                output=f"TIMEOUT: tests exceeded {timeout}s\n{output}",
                returncode=124,
            )
        except FileNotFoundError:
            return TestResult(
                ok=False,
                output="docker is not installed; cannot run the sandbox",
                returncode=127,
                collection_error=True,
            )
        output = truncate(_combine(proc.stdout, proc.stderr), 8000)
        if proc.returncode != 0 and "failed" not in output and "passed" not in output:
            return TestResult(
                ok=False,
                output=output or "docker run failed",
                returncode=proc.returncode,
                collection_error=True,
            )
        return parse_pytest_output(output, proc.returncode)


def _combine(stdout: str | bytes | None, stderr: str | bytes | None) -> str:
    def text(value: str | bytes | None) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return value

    return (text(stdout) + "\n" + text(stderr)).strip()
