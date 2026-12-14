from __future__ import annotations

from scoring.listening import discovery_talk_share
from transcribers.base import Segment

SEGMENTS = [
    Segment(0, 5, "hello this is before the part we count", "A"),
    Segment(10, 15, "one two three four five six", "A"),
    Segment(15, 20, "one two three four", "B"),
    Segment(30, 35, "after the part we count", "A"),
]


def test_the_agents_share_of_the_words_in_the_window() -> None:
    assert discovery_talk_share(SEGMENTS, "A", 10, 30) == 0.6
    assert discovery_talk_share(SEGMENTS, "B", 10, 30) == 0.4


def test_an_open_end_runs_to_the_end_of_the_call() -> None:
    assert discovery_talk_share(SEGMENTS, "A", 10, None) == round(11 / 15, 2)


def test_no_figure_without_speakers_a_start_or_words() -> None:
    assert discovery_talk_share(SEGMENTS, None, 10, 30) is None
    assert discovery_talk_share(SEGMENTS, "A", None, 30) is None
    assert discovery_talk_share(SEGMENTS, "A", 100, 200) is None
