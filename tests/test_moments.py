"""Which moments applied and the score, on the real scorecard. No model, no database."""
from __future__ import annotations

from typing import Any

from api.config import ROOT
from scoring import moments
from scoring.scorecard import load_card

CARD = load_card(ROOT / "scoring" / "scorecard.yaml")
STAGE_OF = {m["id"]: m["stage"] for m in CARD["moments"]}
MUSTS = [m["id"] for m in CARD["moments"] if m["level"] == "must"]
GOODS = [m["id"] for m in CARD["moments"] if m["level"] == "good"]
ALL_STAGES = [s["id"] for s in CARD["stages"]]


def answers(yes: list[str] = (), no: list[str] = ()) -> dict[str, str]:
    """Unless named: an always-moment was not done, and nothing else came up."""
    out = {m["id"]: ("no" if m["when"] == "always" else "na") for m in CARD["moments"]}
    out.update({i: "yes" for i in yes})
    out.update({i: "no" for i in no})
    return out


def decide(ans: dict[str, str], started: list[str], **kw: Any) -> dict[str, str]:
    opts = {"call_kind": "first_conversation", "starts_at": None, "sale": False, "cut": False, **kw}
    return moments.decide(CARD, ans, started, **opts)


def test_a_hang_up_in_get_to_know_misses_nothing_later() -> None:
    started = ["opening", "get_to_know"]
    out = decide(answers(yes=["intro", "who_for", "state"]), started)
    assert out["intro"] == out["who_for"] == out["state"] == "done"
    assert out["age"] == out["existing_coverage"] == out["why_now"] == "not_applicable"
    later = [m["id"] for m in CARD["moments"] if m["n"] >= 14]
    assert {out[i] for i in later} == {"not_applicable"}
    assert out["no_quote_before_budget"] == out["health_not_first"] == "not_applicable"
    assert out["why_called"] == "missed"       # a Good in a stage the call went past
    assert moments.no_score_reason(CARD, out, started, "first_conversation") == "too_short"


WORKED_STARTED = ["opening", "get_to_know", "wants", "price_budget", "family"]
WORKED = answers(
    yes=["greeting", "intro", "who_for", "state", "age", "why_now", "no_quote_before_budget", "budget_comfortable",
         "who_handles", "person_name", "why_called", "ice_breaker", "term_considered"],
    no=["existing_coverage", "burial_or_cremation", "phone_check", "usual_range_checked", "coverage_amount"])


def test_the_worked_example_from_the_spec() -> None:
    out = decide(WORKED, WORKED_STARTED)
    assert out["existing_coverage"] == out["burial_or_cremation"] == "missed"
    assert out["without_coverage"] == out["how_it_feels"] == "not_applicable"
    assert {out[i] for i in MUSTS if STAGE_OF[i] in ALL_STAGES[5:]} == {"not_applicable"}
    assert moments._count(CARD, out, "must") == (9, 11)
    assert moments._count(CARD, out, "good") == (4, 7)
    assert moments.before_cap(CARD, out) == 88          # 9 of 11 is 81.8, plus 4 of 7 of a 10-point lift
    assert moments.ended_at(CARD, WORKED_STARTED, cut=False) == "family"
    assert moments.no_score_reason(CARD, out, WORKED_STARTED, "first_conversation") is None
    family = next(s for s in moments.stage_results(CARD, out, {"family": "12:40"}) if s["stage"] == "family")
    assert family == {"stage": "family", "label": "Family", "started": True, "start": "12:40",
                      "musts_done": 2, "musts_applied": 2, "goods_done": 0, "goods_applied": 0}


def test_jumping_from_opening_to_price_marks_what_was_skipped() -> None:
    out = decide(answers(yes=["intro", "budget_comfortable"]), ["opening", "price_budget"])
    assert out["who_for"] == out["why_now"] == out["burial_or_cremation"] == "missed"


def test_a_stray_yes_moves_nothing() -> None:
    out = decide(answers(yes=["intro", "health_why"]), ["opening"])
    assert out["health_why"] == "done"
    assert out["who_for"] == out["burial_or_cremation"] == "not_applicable"


def test_an_order_rule_moves_nothing_and_a_no_is_always_missed() -> None:
    started = ["opening"]
    kept = decide(answers(yes=["intro", "no_quote_before_budget", "health_not_first"]), started)
    assert kept["no_quote_before_budget"] == kept["health_not_first"] == "done"
    assert kept["who_for"] == kept["budget_comfortable"] == "not_applicable"
    broken = decide(answers(yes=["intro"], no=["no_quote_before_budget", "health_not_first"]), started)
    assert broken["no_quote_before_budget"] == broken["health_not_first"] == "missed"
    assert broken["who_for"] == "not_applicable"


def test_a_follow_up_is_judged_from_where_it_starts() -> None:
    started = ["opening", "recommendation", "application"]
    ans = answers(yes=["intro", "one_solution", "plan_said_plainly", "payment_at_hand", "first_payment_date"])
    out = decide(ans, started, call_kind="follow_up", starts_at="recommendation")
    assert out["intro"] == "done"
    assert {out[i] for i in MUSTS if STAGE_OF[i] in ALL_STAGES[1:7]} == {"not_applicable"}
    assert out["plan_type_and_wait"] == "missed"
    # the model did not say where it starts: the first stage after the greeting is taken
    assert decide(ans, started, call_kind="follow_up") == out
    # the same answers read as a first conversation would mark the whole discovery missed
    assert decide(ans, started)["who_for"] == "missed"


def test_a_sale_went_past_everything() -> None:
    out = decide(answers(yes=["intro", "sent_for_decision"]), ALL_STAGES, sale=True)
    assert out["read_back"] == "missed" and out["change_explained"] == "not_applicable"
    assert moments.ended_at(CARD, ALL_STAGES, cut=False) == "decision"
    dropped = decide(answers(yes=["intro", "sent_for_decision"]), ALL_STAGES, sale=False)
    assert dropped["read_back"] == "not_applicable"     # the line dropped while waiting for the carrier


def test_a_cut_recording_is_not_heard() -> None:
    out = decide(answers(yes=["intro", "sent_for_decision"]), ALL_STAGES, sale=True, cut=True)
    assert out["read_back"] == "not_heard"
    assert moments.ended_at(CARD, ALL_STAGES, cut=True) is None
    assert moments.before_cap(CARD, {**out, "read_back": "missed"}) <= moments.before_cap(CARD, out)


def test_goods_only_add() -> None:
    every_must = {i: "done" for i in MUSTS} | {i: "missed" for i in GOODS}
    assert moments.before_cap(CARD, every_must) == 100
    half = {i: ("done" if n % 2 else "missed") for n, i in enumerate(MUSTS)} | {i: "not_applicable" for i in GOODS}
    base = moments.before_cap(CARD, half)
    assert moments.before_cap(CARD, half | {i: "done" for i in GOODS}) == base + 10
    assert moments.before_cap(CARD, half | {i: "missed" for i in GOODS}) == base
    assert moments.before_cap(CARD, {i: "done" for i in MUSTS + GOODS}) == 100
    assert moments.before_cap(CARD, {i: "not_applicable" for i in MUSTS + GOODS}) is None


def test_a_heavier_must_counts_for_more() -> None:
    card = {**CARD, "moments": [dict(m, weight=3) if m["id"] == "greeting" else m for m in CARD["moments"]]}
    results = {"greeting": "missed", "who_for": "done"}
    assert moments.before_cap(card, results) == 25 and moments.before_cap(CARD, results) == 50


def test_no_score_reasons() -> None:
    done = {i: "done" for i in MUSTS}
    assert moments.no_score_reason(CARD, done, ALL_STAGES, "not_insurance") == "not_insurance"
    assert moments.no_score_reason(CARD, done, [], "first_conversation") == "too_short"
    assert moments.no_score_reason(CARD, done, ["opening", "get_to_know"], "first_conversation") == "too_short"
    few = {i: "done" for i in MUSTS[:4]}
    assert moments.no_score_reason(CARD, few, ["recommendation"], "follow_up") == "too_few_musts"
    assert moments.no_score_reason(CARD, done, ["recommendation"], "follow_up") is None


def test_picks_must_be_missed_musts_and_fall_back_to_script_order() -> None:
    out = decide(WORKED, WORKED_STARTED)
    assert moments.pick_work_on(CARD, out, ["burial_or_cremation"]) == ["burial_or_cremation", "existing_coverage"]
    assert moments.pick_work_on(CARD, out, ["phone_check", "intro", "made_up"]) == ["existing_coverage", "burial_or_cremation"]
    assert moments.pick_work_on(CARD, {i: "done" for i in MUSTS}, ["intro"]) == []
    all_missed = {i: "missed" for i in MUSTS}
    five = moments.pick_work_on(CARD, all_missed, ["read_back", "who_handles"])
    assert five == ["read_back", "who_handles", "greeting", "dollar_a_day", "who_for"]      # never more than five


def test_miss_time_falls_back_stage_then_next_stage_then_zero() -> None:
    starts = {"opening": "00:00", "price_budget": "06:10"}
    assert moments.miss_time(CARD, "burial_or_cremation", "04:02", starts) == "04:02"
    assert moments.miss_time(CARD, "budget_comfortable", None, starts) == "06:10"
    assert moments.miss_time(CARD, "burial_or_cremation", None, starts) == "06:10"
    assert moments.miss_time(CARD, "read_back", None, starts) == "00:00"
