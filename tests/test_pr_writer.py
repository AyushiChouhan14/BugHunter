import subprocess
from pathlib import Path

from bughunter.github_pr import open_owned_pr, parse_github_remote
from tests.conftest import git_init


def test_parse_github_remote():
    assert parse_github_remote("git@github.com:ayushi/demo.git") == ("ayushi", "demo")
    assert parse_github_remote("https://github.com/ayushi/demo") == ("ayushi", "demo")
    assert parse_github_remote("https://example.com/ayushi/demo") is None


def test_pr_is_refused_when_the_token_user_does_not_own_the_repo(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("hi\n")
    git_init(repo)
    subprocess.run(
        ["git", "remote", "add", "origin", "https://github.com/someone/demo.git"],
        cwd=repo,
        check=True,
    )
    pushes: list = []

    def transport(method: str, url: str, payload: dict | None) -> dict:
        del method, payload
        if url.endswith("/user"):
            return {"login": "other"}
        raise AssertionError(url)

    message = open_owned_pr(
        origin=repo,
        branch="bughunter/fix",
        base="main",
        title="fix",
        body="body",
        token="secret-token",
        transport=transport,
        pusher=lambda *args: pushes.append(args),
    )
    assert "refusing" in message
    assert pushes == []
    assert "secret-token" not in message


def test_owned_repo_is_pushed_then_opened(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("hi\n")
    git_init(repo)
    subprocess.run(
        ["git", "remote", "add", "origin", "https://github.com/someone/demo.git"],
        cwd=repo,
        check=True,
    )
    pushes: list = []
    seen: list = []

    def transport(method: str, url: str, payload: dict | None) -> dict:
        seen.append((method, url))
        if url.endswith("/user"):
            return {"login": "someone"}
        if url.endswith("/pulls"):
            assert payload is not None
            assert payload["head"] == "bughunter/fix"
            return {"html_url": "https://github.com/someone/demo/pull/1"}
        raise AssertionError(url)

    message = open_owned_pr(
        origin=repo,
        branch="bughunter/fix",
        base="main",
        title="fix",
        body="body",
        token="secret-token",
        transport=transport,
        pusher=lambda *args: pushes.append(args),
    )
    assert message == "https://github.com/someone/demo/pull/1"
    assert len(pushes) == 1
    assert [method for method, _url in seen] == ["GET", "POST"]
