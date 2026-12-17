"""Open a pull request only when the token's user owns the repository.

The owner check happens before any push. A token for a different account
cannot be used to open a PR on someone else's repo, even if the local
checkout has push access.
"""

from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from collections.abc import Callable
from pathlib import Path

_REMOTE = re.compile(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$")

Transport = Callable[[str, str, dict | None], dict]
Pusher = Callable[[Path, str, str, str, str], None]


def parse_github_remote(url: str) -> tuple[str, str] | None:
    match = _REMOTE.search(url.strip())
    if not match:
        return None
    return match.group("owner"), match.group("repo")


def open_owned_pr(
    *,
    origin: Path,
    branch: str,
    base: str,
    title: str,
    body: str,
    token: str,
    transport: Transport | None = None,
    pusher: Pusher | None = None,
) -> str:
    remote = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        cwd=origin,
        capture_output=True,
        text=True,
    )
    if remote.returncode != 0:
        return "skipped: no origin remote"
    parsed = parse_github_remote(remote.stdout)
    if parsed is None:
        return "skipped: origin is not a GitHub repository"
    owner, repo = parsed
    caller = transport or _transport(token)
    user = caller("GET", "https://api.github.com/user", None)
    login = str(user.get("login", ""))
    if login.lower() != owner.lower():
        return f"refusing to open PR: authenticated user {login} does not own {owner}/{repo}"
    (pusher or git_push)(origin, branch, token, owner, repo)
    created = caller(
        "POST",
        f"https://api.github.com/repos/{owner}/{repo}/pulls",
        {"title": title, "head": branch, "base": base, "body": body},
    )
    return str(created.get("html_url") or "pull request created")


def git_push(origin: Path, branch: str, token: str, owner: str, repo: str) -> None:
    url = f"https://x-access-token:{token}@github.com/{owner}/{repo}.git"
    proc = subprocess.run(
        ["git", "push", url, f"HEAD:{branch}"],
        cwd=origin,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "git push failed").replace(token, "***")
        raise RuntimeError(detail.strip())


def _transport(token: str) -> Transport:
    def call(method: str, url: str, payload: dict | None) -> dict:
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "bughunter",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    return call
