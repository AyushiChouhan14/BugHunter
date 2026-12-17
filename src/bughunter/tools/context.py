"""Shared arguments for every tool call."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bughunter.config import Settings
from bughunter.sandbox.results import TestRunner


@dataclass
class ToolContext:
    repo_root: Path
    settings: Settings
    runner: TestRunner | None = None
