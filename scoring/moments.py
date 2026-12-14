"""Which moments of the script applied on a call, and the score. Pure, and the only place either
is decided: the model says what it heard (yes / no / did not come up, and which stages started);
nothing here takes a number or an "applied" from it.

A call is judged only on the part of the script it reached. How far it got is read from the
stages that started, never from one answer, so a stray line cannot make half the script look
skipped.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any

RESULTS = ("done", "missed", "not_applicable", "not_heard")
ANSWERS = ("yes", "no", "na")
CALL_KINDS = ("first_conversation", "follow_up", "not_insurance")
NO_SCORE = ("not_insurance", "too_short", "too_few_musts")

Card = dict[str, Any]


def _stage_order(card: Card) -> dict[str, int]:
    return {s["id"]: i for i, s in enumerate(card["stages"])}


def _furthest(card: Card, started: list[str]) -> int | None:
    order = _stage_order(card)
    reached = [order[s] for s in started if s in order]
    return max(reached) if reached else None


def _first_stage(card: Card, started: list[str], call_kind: str, starts_at: str | None) -> int:
    """Where judging begins. A follow-up that greets before it carries on is still a follow-up, so
    without a stated start it begins at the first stage after the opening that it worked on."""
    if call_kind != "follow_up":
        return 0
    order = _stage_order(card)
    if starts_at in order:
        return order[starts_at]
    later = [order[s] for s in started if s in order and order[s] > 0]
    return min(later) if later else 0


def decide(card: Card, answers: dict[str, str], started: list[str], *, call_kind: str,
           starts_at: str | None, sale: bool, cut: bool) -> dict[str, str]:
    order = _stage_order(card)
    furthest = _furthest(card, started)
    first = _first_stage(card, started, call_kind, starts_at)
    went_past_all = sale and not cut and furthest == len(card["stages"]) - 1
    last_done: dict[str, int] = {}      # per stage, the latest moment done there; order rules move nothing
    for m in card["moments"]:
        if answers.get(m["id"]) == "yes" and m["when"] != "order_rule":
            last_done[m["stage"]] = m["n"]

    out: dict[str, str] = {}
    for m in card["moments"]:
        answer = answers.get(m["id"], "no")
        place = order[m["stage"]]
        if answer == "yes":
            result = "done"
        elif m["when"] == "order_rule":
            result = "missed" if answer == "no" else "not_applicable"
        elif m["when"] == "comes_up" and answer == "na":
            result = "not_applicable"
        elif place < first:
            result = "not_applicable"
        elif went_past_all or (furthest is not None and (
                place < furthest or (place == furthest and m["n"] < last_done.get(m["stage"], 0)))):
            result = "missed"
        else:
            result = "not_heard" if cut else "not_applicable"
        out[m["id"]] = result
    return out


def _tally(card: Card, results: dict[str, str], level: str) -> tuple[int, int]:
    """Weight done, weight applied (done + missed)."""
    done = applied = 0
    for m in card["moments"]:
        if m["level"] != level or results.get(m["id"]) not in ("done", "missed"):
            continue
        weight = m.get("weight", 1)
        applied += weight
        done += weight if results[m["id"]] == "done" else 0
    return done, applied


def _count(card: Card, results: dict[str, str], level: str, stage: str | None = None) -> tuple[int, int]:
    rows = [results.get(m["id"]) for m in card["moments"] if m["level"] == level and stage in (None, m["stage"])]
    return rows.count("done"), rows.count("done") + rows.count("missed")


def before_cap(card: Card, results: dict[str, str]) -> int | None:
    """Musts carry the score; Goods only add, up to `good_lift`. Rounds halves up, never above 100."""
    must_done, must_applied = _tally(card, results, "must")
    if not must_applied:
        return None
    good_done, good_applied = _tally(card, results, "good")
    total = Fraction(100 * must_done, must_applied)
    if good_applied:
        total += Fraction(card["scoring"]["good_lift"] * good_done, good_applied)
    return min(100, int(total + Fraction(1, 2)))


def no_score_reason(card: Card, results: dict[str, str], started: list[str], call_kind: str) -> str | None:
    if call_kind == "not_insurance":
        return "not_insurance"
    furthest = _furthest(card, started)
    short = _stage_order(card)[card["scoring"]["short_call_stage"]]
    if call_kind == "first_conversation" and (furthest is None or furthest <= short):
        return "too_short"
    if _count(card, results, "must")[1] < card["scoring"]["min_musts"]:
        return "too_few_musts"
    return None


def ended_at(card: Card, started: list[str], cut: bool) -> str | None:
    furthest = _furthest(card, started)
    return None if cut or furthest is None else card["stages"][furthest]["id"]


def stage_results(card: Card, results: dict[str, str], starts: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    for stage in card["stages"]:
        musts_done, musts_applied = _count(card, results, "must", stage["id"])
        goods_done, goods_applied = _count(card, results, "good", stage["id"])
        out.append({"stage": stage["id"], "label": stage["label"], "started": stage["id"] in starts,
                    "start": starts.get(stage["id"]), "musts_done": musts_done, "musts_applied": musts_applied,
                    "goods_done": goods_done, "goods_applied": goods_applied})
    return out


MAX_WORK_ON = 5      # the owner, 2026-12-14: a five-point list, so the page stays clean


def pick_work_on(card: Card, results: dict[str, str], picks: list[str], most: int = MAX_WORK_ON) -> list[str]:
    """The model's picks that really are missed Musts, most important first, then missed Musts in script order."""
    missed = [m["id"] for m in card["moments"] if m["level"] == "must" and results.get(m["id"]) == "missed"]
    chosen: list[str] = []
    for pick in [*picks, *missed]:
        if pick in missed and pick not in chosen:
            chosen.append(pick)
    return chosen[:most]


def miss_time(card: Card, moment_id: str, given: str | None, starts: dict[str, str]) -> str:
    """Where to listen for something that was not said: the spot the model pointed at, else where
    its stage began, else where the next stage that started began."""
    if given:
        return given
    order = _stage_order(card)
    place = order[next(m["stage"] for m in card["moments"] if m["id"] == moment_id)]
    for stage in card["stages"][place:]:
        if stage["id"] in starts:
            return starts[stage["id"]]
    return "00:00"
