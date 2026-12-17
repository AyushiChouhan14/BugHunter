"""Test runners. Docker is the production sandbox; local is for tests and explicit opt-in."""

from __future__ import annotations

from bughunter.config import Settings
from bughunter.sandbox.results import TestRunner


def make_runner(settings: Settings) -> TestRunner:
    if settings.sandbox == "local":
        from bughunter.sandbox.local_runner import LocalRunner

        return LocalRunner()
    from bughunter.sandbox.docker_runner import DockerRunner

    return DockerRunner(
        image=settings.docker_image,
        memory=settings.sandbox_memory,
        cpus=settings.sandbox_cpus,
        pids=settings.sandbox_pids,
    )
