"""Which moments applied on a call, and the score. Pure, and the only place either is decided:
the model says what happened on the call (the facts) and whether the agent did each thing
(yes / no); nothing here takes a number or an "applied" from it.

A moment applies only when the fact it needs is true. A caller who never hesitates cannot cost
the agent the hesitation step, and a model that answers "did not come up" cannot hide a miss:
the fact decides, not the answer.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any

RESULTS = ("done", "missed", "not_applicable", "not_heard")
ANSWERS = ("yes", "no", "na")
CALL_KINDS = ("first_conversation", "follow_up", "not_insurance")
NO_SCORE = ("not_insurance", "too_short", "too_few_musts")
ENDINGS = ("before_price", "after_price", "in_application", "application_done")

Card = dict[str, Any]


def seconds(stamp: str) -> int:
    minutes, secs = stamp.split(":")
    return int(minutes) * 60 + int(secs)


def price_early(card: Card, facts: dict[str, bool], *, price_after_s: float | None, call_kind: str, cut: bool) -> str:
    """Did the caller get a price soon, without having to ask twice. `price_after_s` is how long
    after the agent's first words the first price came, when one came."""
    if call_kind != "first_conversation":
        return "not_applicable"
    if not facts.get("price_given"):
        if not facts.get("caller_asked_price"):
            return "not_applicable"
        return "not_heard" if cut else "missed"          # asked for a price and never got one
    late = price_after_s is not None and price_after_s > card["scoring"]["price_within_s"]
    return "missed" if late or facts.get("caller_asked_price_twice") else "done"


def decide(card: Card, answers: dict[str, str], facts: dict[str, bool], computed: dict[str, str], *,
           call_kind: str, cut: bool) -> dict[str, str]:
    """`computed` carries the result of each moment the clock decides, by moment id."""
    out: dict[str, str] = {}
    first = call_kind == "first_conversation"
    for m in card["moments"]:
        answer = answers.get(m["id"], "no")
        if call_kind == "not_insurance":
            result = "not_applicable"
        elif "computed" in m:
            result = computed.get(m["id"], "not_applicable")
        elif "needs" in m:
            if not facts.get(m["needs"]) or (m.get("first_only") and not first):
                result = "not_applicable"
            elif answer == "yes":
                result = "done"
            else:
                result = "not_heard" if cut else "missed"
        elif not first:                                    # with nothing it needs, a moment belongs to a first conversation
            result = "not_applicable"
        elif answer == "yes":
            result = "done"
        elif answer == "na":
            result = "not_applicable"
        else:
            result = "not_heard" if cut else "missed"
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


def no_score_reason(card: Card, results: dict[str, str], facts: dict[str, bool], call_kind: str) -> str | None:
    if call_kind == "not_insurance":
        return "not_insurance"
    reached = facts.get("price_given") or facts.get("caller_asked_price") or facts.get("application_started")
    if call_kind == "first_conversation" and not reached:
        return "too_short"                                 # it ended before a price was even in question
    if _count(card, results, "must")[1] < card["scoring"]["min_musts"]:
        return "too_few_musts"
    return None


def ended_at(facts: dict[str, bool], cut: bool) -> str | None:
    """How far the call got, from what happened on it. Unknown when the recording was cut short."""
    if cut:
        return None
    if facts.get("application_completed"):
        return "application_done"
    if facts.get("application_started"):
        return "in_application"
    return "after_price" if facts.get("price_given") else "before_price"


def stage_starts(card: Card, fact_times: dict[str, str]) -> dict[str, str]:
    """When each part of the call began, from the facts: the first part at the start, pushing back
    at the first objection or hesitation, closing at the first yes or the application."""
    starts = {card["stages"][0]["id"]: "00:00"}
    for stage, names in (("pushback", ("price_objection", "hesitation")), ("closing", ("buying_signal", "application_started"))):
        times = [fact_times[n] for n in names if n in fact_times]
        if times and any(s["id"] == stage for s in card["stages"]):
            starts[stage] = min(times, key=seconds)
    return starts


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
    """The model's picks that really are missed Musts, most important first, then missed Musts in order."""
    missed = [m["id"] for m in card["moments"] if m["level"] == "must" and results.get(m["id"]) == "missed"]
    chosen: list[str] = []
    for pick in [*picks, *missed]:
        if pick in missed and pick not in chosen:
            chosen.append(pick)
    return chosen[:most]


def miss_time(card: Card, moment_id: str, given: str | None, fact_times: dict[str, str]) -> tuple[str, bool]:
    """Where to listen for something that was not done, and whether there are words there to show:
    the spot the model pointed at, else the moment the situation came up (the caller's hesitation,
    the price), which is a real place in the call. Failing both, the start, with nothing to show."""
    if given:
        return given, True
    moment = next(m for m in card["moments"] if m["id"] == moment_id)
    wanted = [moment["needs"]] if "needs" in moment else ["price_given", "caller_asked_price"] if "computed" in moment else []
    for fact in wanted:
        if fact in fact_times:
            return fact_times[fact], True
    return "00:00", False
