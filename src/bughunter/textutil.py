"""Small string helpers shared by tools, prompts, and the PR writer."""

from __future__ import annotations

import re


def truncate(text: str | None, max_chars: int) -> str:
    """Keep tool results short so one file read cannot fill the context window."""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    omitted = len(text) - max_chars
    return text[:max_chars] + f"\n...[truncated {omitted} chars]"


def slugify(text: str, max_words: int = 6) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(words[:max_words]) or "fix"
