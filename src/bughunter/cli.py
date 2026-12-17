"""Command line entry: ``python -m bughunter --repo PATH --issue FILE``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from bughunter.config import PRESET_NAMES, Settings, load_dotenv
from bughunter.graph import run_bughunter
from bughunter.llm import LiveLLM
from bughunter.trajectory import format_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bughunter",
        description="Read a bug report, reproduce it, patch it, and verify the suite.",
    )
    parser.add_argument("--repo", required=True, help="Path to the Python project")
    parser.add_argument("--issue", required=True, help="Path to a text file with the bug report")
    parser.add_argument("--config", default="full", choices=PRESET_NAMES)
    parser.add_argument(
        "--out",
        default=None,
        help="Directory for trajectory.json, PR.md, and fix.diff",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="LiteLLM model name, overriding BUGHUNTER_MODEL",
    )
    parser.add_argument("--sandbox", choices=["docker", "local"], default=None)
    parser.add_argument(
        "--allow-local-sandbox",
        action="store_true",
        help="Allow pytest on the host. Off by default because it has no network or memory cap.",
    )
    parser.add_argument(
        "--github",
        action="store_true",
        help="Push and open a PR only if the token user owns the origin repo",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    load_dotenv(Path.cwd() / ".env")
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = Settings.preset(args.config)
    if args.model:
        settings.model = args.model
    if args.sandbox:
        settings.sandbox = args.sandbox
    if args.github:
        settings.open_github = True
    if settings.sandbox == "local" and not args.allow_local_sandbox:
        parser.error(
            "Refusing the local sandbox. It runs repository tests on the host. "
            "Use Docker, or pass --allow-local-sandbox if you accept that."
        )
    repo = Path(args.repo)
    issue_path = Path(args.issue)
    if not repo.is_dir():
        parser.error(f"repo does not exist: {repo}")
    if not issue_path.is_file():
        parser.error(f"issue file does not exist: {issue_path}")
    out = Path(args.out) if args.out else None
    final = run_bughunter(
        repo,
        issue_path.read_text(),
        settings,
        LiveLLM(settings.model),
        out_dir=out,
    )
    print(format_summary(final))
    if final["status"] != "done":
        sys.exit(1)


if __name__ == "__main__":
    main()
