"""Objects the graph closes over. They are not part of the serializable state."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bughunter.config import Settings
from bughunter.llm import LLM
from bughunter.sandbox.results import TestRunner


@dataclass
class RunContext:
    origin: Path
    work: Path
    settings: Settings
    llm: LLM
    runner: TestRunner
    out_dir: Path
