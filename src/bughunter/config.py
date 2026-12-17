"""Budgets and run presets.

Caps live in one place so a runaway model cannot loop forever, and so ablation
configs (no explorer, no retries, no reproducer) are explicit rather than
scattered through the graph.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PRESET_NAMES = ("fixer_only", "explorer", "feedback", "full")

_PRESET_FLAGS = {
    "fixer_only": {
        "use_explorer": False,
        "use_reproducer": False,
        "use_error_feedback": False,
    },
    "explorer": {
        "use_explorer": True,
        "use_reproducer": False,
        "use_error_feedback": False,
    },
    "feedback": {
        "use_explorer": True,
        "use_reproducer": False,
        "use_error_feedback": True,
    },
    "full": {
        "use_explorer": True,
        "use_reproducer": True,
        "use_error_feedback": True,
    },
}


@dataclass
class Settings:
    """Limits the agent is not allowed to cross, plus which phases are enabled."""

    model: str = "groq/llama-3.3-70b-versatile"
    max_tool_calls_explorer: int = 15
    max_tool_calls_reproducer: int = 8
    max_tool_calls_fixer: int = 8
    max_tool_calls_total: int = 40
    max_patch_attempts: int = 4
    max_repro_attempts: int = 2
    reexplore_after: int = 2
    max_tokens: int = 100_000
    max_wall_clock_s: int = 600
    max_read_lines: int = 200
    max_grep_matches: int = 50
    max_list_entries: int = 200
    max_output_chars: int = 4_000
    max_diff_lines: int = 200
    max_file_bytes: int = 1_000_000
    sandbox_timeout_s: int = 120
    sandbox_memory: str = "1g"
    sandbox_cpus: str = "2"
    sandbox_pids: int = 256
    docker_image: str = "bughunter-sandbox"
    sandbox: str = "docker"
    use_explorer: bool = True
    use_reproducer: bool = True
    use_error_feedback: bool = True
    open_github: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        """Read model and sandbox selection from the environment.

        API keys are intentionally not copied onto this object. LiteLLM reads
        them itself, and the GitHub helper reads GITHUB_TOKEN at call time.
        """
        settings = cls()
        settings.model = os.getenv("BUGHUNTER_MODEL", settings.model)
        settings.sandbox = os.getenv("BUGHUNTER_SANDBOX", settings.sandbox)
        settings.docker_image = os.getenv("BUGHUNTER_DOCKER_IMAGE", settings.docker_image)
        return settings

    @classmethod
    def preset(cls, name: str) -> Settings:
        """Return an ablation config.

        ``fixer_only`` and ``explorer`` get one patch attempt so "no error
        feedback" means no retry loop, matching the benchmark table.
        """
        if name not in _PRESET_FLAGS:
            known = ", ".join(PRESET_NAMES)
            raise ValueError(f"unknown config {name!r}. Choose from: {known}")
        settings = cls.from_env()
        for key, value in _PRESET_FLAGS[name].items():
            setattr(settings, key, value)
        if not settings.use_error_feedback:
            settings.max_patch_attempts = 1
        return settings


def load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines into the environment without overriding real env.

    A small loader avoids a dependency and never prints values.
    """
    if not path.is_file():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)
