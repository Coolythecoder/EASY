from __future__ import annotations

from difflib import get_close_matches
from typing import Iterable


def suggest_name(name: str, candidates: Iterable[str]) -> str | None:
    """Return the closest visible name for a beginner-friendly diagnostic."""
    matches = get_close_matches(name, sorted(set(candidates)), n=1, cutoff=0.65)
    return matches[0] if matches else None


def with_suggestion(message: str, name: str, candidates: Iterable[str]) -> str:
    suggestion = suggest_name(name, candidates)
    if suggestion is None:
        return message
    return f"{message} Did you mean '{suggestion}'?"
