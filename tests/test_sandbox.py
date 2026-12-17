import shutil
import subprocess
from pathlib import Path

import pytest

from bughunter.sandbox.docker_runner import DockerRunner, build_docker_cmd
from bughunter.sandbox.results import parse_pytest_output


def test_docker_command_disables_network(tmp_path: Path):
    (tmp_path / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    cmd = build_docker_cmd(
        repo=tmp_path,
        image="bughunter-sandbox",
        selector=None,
        memory="1g",
        cpus="2",
        pids=256,
        name="bughunter-test",
    )
    assert cmd[cmd.index("--network") + 1] == "none"
    assert cmd[cmd.index("--memory") + 1] == "1g"
    assert cmd[cmd.index("--memory-swap") + 1] == "1g"
    assert "--pids-limit" in cmd


def test_docker_runner_uses_that_command(tmp_path: Path):
    seen: dict = {}

    def fake_exec(cmd, **kwargs):
        del kwargs
        seen["cmd"] = cmd

        class Completed:
            returncode = 0
            stdout = "1 passed in 0.01s\n"
            stderr = ""

        return Completed()

    result = DockerRunner(executor=fake_exec).run(tmp_path, None, 30)
    cmd = seen["cmd"]
    assert cmd[cmd.index("--network") + 1] == "none"
    assert result.ok
    assert result.passed == 1


def test_parse_pytest_summary():
    failed = parse_pytest_output("1 failed, 2 passed in 0.1s\n", 1)
    assert not failed.ok
    assert failed.failed == 1
    assert failed.passed == 2
    assert not failed.collection_error
    clean = parse_pytest_output("3 passed in 0.1s\n", 0)
    assert clean.ok
    missing = parse_pytest_output("ERROR no tests ran\n", 5)
    assert missing.collection_error
    assert not missing.ok


def _docker_ready() -> bool:
    if shutil.which("docker") is None:
        return False
    info = subprocess.run(["docker", "info"], capture_output=True)
    if info.returncode != 0:
        return False
    image = subprocess.run(["docker", "image", "inspect", "python:3.11-slim"], capture_output=True)
    return image.returncode == 0


@pytest.mark.skipif(not _docker_ready(), reason="docker or python:3.11-slim is not available")
def test_container_network_is_disabled():
    proc = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "python:3.11-slim",
            "python",
            "-c",
            "import urllib.request; urllib.request.urlopen('http://example.com', timeout=5)",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode != 0
