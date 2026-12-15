"""Which moments applied on a call and the score, decided in code from the facts and the answers."""
from __future__ import annotations

import copy
from typing import Any

from api.config import ROOT
from scoring import moments
from scoring.scorecard import load_card

CARD = load_card(ROOT / "scoring" / "scorecard.yaml")
ASKED = [m["id"] for m in CARD["moments"] if "computed" not in m]
MUSTS = [m["id"] for m in CARD["moments"] if m["level"] == "must"]
EVERYTHING = {f["id"]: True for f in CARD["facts"]} | {"caller_asked_price": False, "caller_asked_price_twice": False}


def decide(answers: dict[str, str] | None = None, facts: dict[str, bool] | None = None, *, kind: str = "first_conversation",
           cut: bool = False, price: str = "done") -> dict[str, str]:
    given = {i: "yes" for i in ASKED} | (answers or {})
    return moments.decide(CARD, given, EVERYTHING | (facts or {}), {"price_early": price}, call_kind=kind, cut=cut)


def test_with_everything_come_up_and_done_every_moment_is_done() -> None:
    assert set(decide().values()) == {"done"}
    assert moments.before_cap(CARD, decide()) == 100


def test_a_moment_whose_situation_never_came_up_does_not_apply_whatever_was_answered() -> None:
    for answer in ("yes", "no", "na"):
        out = decide({"hesitation_asked": answer}, {"hesitation": False})
        assert out["hesitation_asked"] == "not_applicable"
    assert moments.before_cap(CARD, decide({"hesitation_asked": "no"}, {"hesitation": False})) == 100


def test_when_the_situation_came_up_anything_but_a_yes_is_a_miss() -> None:
    assert decide({"hesitation_asked": "no"})["hesitation_asked"] == "missed"
    assert decide({"hesitation_asked": "na"})["hesitation_asked"] == "missed"       # "did not come up" cannot hide it
    assert decide({})["hesitation_asked"] == "done"


def test_a_moment_that_needs_nothing_belongs_to_a_first_conversation() -> None:
    assert decide({"who_for": "no"})["who_for"] == "missed"
    assert decide({"who_for": "na"})["who_for"] == "not_applicable"
    assert decide({"who_for": "yes"}, kind="follow_up")["who_for"] == "not_applicable"


def test_a_follow_up_is_judged_on_what_happens_after_the_price_only() -> None:
    out = decide(kind="follow_up", price="not_applicable")
    to_price = {m["id"] for m in CARD["moments"] if m["stage"] == "to_price"}
    assert {out[i] for i in to_price} == {"not_applicable"}
    assert {out[i] for i in out if i not in to_price} == {"done"}


def test_a_call_that_was_not_about_insurance_has_nothing_that_applies() -> None:
    assert set(decide(kind="not_insurance").values()) == {"not_applicable"}


def test_on_a_recording_that_was_cut_a_step_not_heard_is_not_a_miss() -> None:
    out = decide({"read_back": "no", "who_for": "no"}, cut=True)
    assert out["read_back"] == out["who_for"] == "not_heard"
    assert moments.before_cap(CARD, out) == 100


def test_the_price_came_soon_enough_when_it_was_inside_the_limit_and_not_asked_for_twice() -> None:
    def early(after: float | None, kind: str = "first_conversation", cut: bool = False, **facts: bool) -> str:
        return moments.price_early(CARD, {"price_given": after is not None, **facts}, price_after_s=after, call_kind=kind, cut=cut)
    assert (early(120), early(300), early(301)) == ("done", "done", "missed")
    assert early(60, caller_asked_price=True) == "done"
    assert early(60, caller_asked_price=True, caller_asked_price_twice=True) == "missed"
    assert early(None) == "not_applicable"                                   # no price was ever in question
    assert early(None, caller_asked_price=True) == "missed"                  # asked, and never got one
    assert early(None, cut=True, caller_asked_price=True) == "not_heard"
    assert early(900, kind="follow_up") == "not_applicable"


def test_the_score_is_musts_done_over_musts_applied_and_goods_only_add() -> None:
    assert moments.before_cap(CARD, decide({"hesitation_asked": "no", "price_fits": "no"})) == 88        # 7 of 9 is 77.8, plus 10
    no_goods = {m["id"]: "no" for m in CARD["moments"] if m["level"] == "good"}
    assert moments.before_cap(CARD, decide(no_goods)) == 100                                      # a missed Good costs nothing
    assert moments.before_cap(CARD, decide(no_goods | {"price_fits": "no"})) == 89                # 8 of 9, and no lift
    assert moments.before_cap(CARD, decide({i: "no" for i in MUSTS}, price="missed")) == 10      # the lift alone
    assert moments.before_cap(CARD, decide(kind="not_insurance")) is None


def test_a_weight_counts_a_moment_more_than_once() -> None:
    card = copy.deepcopy(CARD)
    next(m for m in card["moments"] if m["id"] == "price_fits")["weight"] = 3
    results = decide({"price_fits": "no"})
    assert moments.before_cap(card, results) == 83        # 8 of 11 is 72.7, plus the lift
    assert moments.before_cap(CARD, results) == 99        # 8 of 9 is 88.9, plus the lift


def test_no_score_when_the_call_never_got_to_a_price_or_has_too_little_to_judge() -> None:
    nothing = {f["id"]: False for f in CARD["facts"]}
    def reason(facts: dict[str, bool], kind: str = "first_conversation", price: str = "not_applicable") -> str | None:
        results = moments.decide(CARD, {i: "yes" for i in ASKED}, nothing | facts, {"price_early": price}, call_kind=kind, cut=False)
        return moments.no_score_reason(CARD, results, nothing | facts, kind)
    assert reason({}) == "too_short"
    assert reason({}, "not_insurance") == "not_insurance"
    assert reason({"price_given": True}, price="done") is None                                   # five steps about the price apply
    assert reason({"caller_asked_price": True}, price="missed") == "too_few_musts"               # one step is not enough
    # a call back that only finishes an application has no selling step on it: it is not given a score
    assert reason({"application_started": True, "application_completed": True}, "follow_up") == "too_few_musts"
    assert reason({"hesitation": True, "callback": True, "buying_signal": True}, "follow_up") is None


def test_where_a_call_ended_follows_how_far_it_got() -> None:
    assert moments.ended_at({}, False) == "before_price"
    assert moments.ended_at({"price_given": True, "hesitation": True, "callback": True}, False) == "after_price"
    assert moments.ended_at({"price_given": True, "application_started": True}, False) == "in_application"
    assert moments.ended_at({"application_started": True, "application_completed": True}, False) == "application_done"
    assert moments.ended_at({"application_completed": True}, True) is None                       # a cut recording: unknown
    assert {moments.ended_at(f, False) for f in ({}, {"price_given": True})} <= {e["id"] for e in CARD["endings"]}


def test_each_part_of_the_call_starts_when_its_first_fact_happened() -> None:
    assert moments.stage_starts(CARD, {}) == {"to_price": "00:00"}
    times = {"price_given": "02:00", "hesitation": "09:10", "price_objection": "04:30", "application_started": "12:00", "buying_signal": "11:15"}
    assert moments.stage_starts(CARD, times) == {"to_price": "00:00", "pushback": "04:30", "closing": "11:15"}
    assert moments.stage_starts(CARD, {"buying_signal": "10:05", "application_started": "9:59"})["closing"] == "9:59"     # by the clock, not the text


def test_the_parts_of_the_call_are_added_up_by_stage() -> None:
    rows = moments.stage_results(CARD, decide({"hesitation_asked": "no", "who_for": "no"}), {"to_price": "00:00", "pushback": "03:00"})
    by_stage = {row["stage"]: row for row in rows}
    assert [row["stage"] for row in rows] == ["to_price", "pushback", "closing"]
    assert (by_stage["to_price"]["musts_done"], by_stage["to_price"]["musts_applied"]) == (5, 5)
    assert (by_stage["to_price"]["goods_done"], by_stage["to_price"]["goods_applied"]) == (8, 9)
    assert (by_stage["pushback"]["musts_done"], by_stage["pushback"]["musts_applied"], by_stage["pushback"]["start"]) == (2, 3, "03:00")
    assert (by_stage["closing"]["started"], by_stage["closing"]["start"], by_stage["closing"]["musts_applied"]) == (False, None, 1)


def test_the_work_on_list_is_missed_musts_only_the_models_picks_first_and_five_at_most() -> None:
    results = decide({i: "no" for i in MUSTS} | {"who_for": "no"}, price="missed")
    picks = moments.pick_work_on(CARD, results, ["hesitation_asked", "who_for", "made_up", "read_back", "straight_to_application", "hesitation_asked"])
    assert picks[:2] == ["hesitation_asked", "straight_to_application"] and len(picks) == 5       # a Good, like the read-back, is never a pick
    assert picks[2:] == ["price_early", "one_amount", "sized_to_cost"]              # then in the scorecard's order
    assert moments.pick_work_on(CARD, decide(), ["read_back"]) == []


def test_a_miss_points_where_the_model_did_or_where_the_situation_came_up() -> None:
    times: dict[str, Any] = {"price_given": "02:00", "hesitation": "04:00", "caller_asked_price": "00:40"}
    assert moments.miss_time(CARD, "hesitation_asked", "04:20", times) == ("04:20", True)
    assert moments.miss_time(CARD, "hesitation_asked", None, times) == ("04:00", True)
    assert moments.miss_time(CARD, "price_early", None, times) == ("02:00", True)
    assert moments.miss_time(CARD, "price_early", None, {"caller_asked_price": "00:40"}) == ("00:40", True)
    assert moments.miss_time(CARD, "who_for", None, times) == ("00:00", False)                  # never asked: nowhere to point
    assert moments.miss_time(CARD, "read_back", None, times) == ("00:00", False)
