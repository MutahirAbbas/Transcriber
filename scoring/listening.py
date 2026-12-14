"""How much of the discovery part of a call the agent talked, counted from the transcript.
Shown beside the score, never part of it."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def discovery_talk_share(segments: Iterable[Any], agent_speaker: str | None,
                         start_s: float | None, end_s: float | None) -> float | None:
    """The agent's words over everyone's, for lines that start in [start_s, end_s). None when the
    speakers are not told apart or nothing was said in that part."""
    if agent_speaker is None or start_s is None:
        return None
    agent = total = 0
    for seg in segments:
        at = getattr(seg, "start", None)
        if at is None or at < start_s or (end_s is not None and at >= end_s):
            continue
        words = len((getattr(seg, "text", "") or "").split())
        total += words
        if getattr(seg, "speaker", None) == agent_speaker:
            agent += words
    return round(agent / total, 2) if total else None
