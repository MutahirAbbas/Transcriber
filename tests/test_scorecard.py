from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
import yaml

from api.config import ROOT
from scoring.scorecard import load_card, load_frozen

REAL = ROOT / "scoring" / "scorecard.yaml"
FROZEN_V5 = ROOT / "scoring" / "scorecard.v5.yaml"
FROZEN_V6 = ROOT / "scoring" / "scorecard.v6.yaml"


def _broken(tmp_path: Path, change) -> Path:
    card = yaml.safe_load(REAL.read_text())
    change(card)
    path = tmp_path / "card.yaml"
    path.write_text(yaml.safe_dump(card))
    return path


def test_the_real_scorecard_loads() -> None:
    card = load_card(REAL)
    assert card["version"] == 7 and card["target_score"] == 60
    assert [s["id"] for s in card["stages"]] == ["to_price", "pushback", "closing"]
    moments = card["moments"]
    assert [m["n"] for m in moments] == list(range(1, 23))
    assert Counter(m["level"] for m in moments) == {"must": 9, "good": 13}
    assert [m["id"] for m in moments if m["level"] == "must"] == [
        "price_early", "one_amount", "sized_to_cost", "why_this_plan", "price_fits",
        "price_objection_answered", "hesitation_asked", "callback_day_time", "straight_to_application"]
    assert [m["id"] for m in moments if "computed" in m] == ["price_early"]
    # every must is tied to something that happened on the call, so none can be charged to a caller who never raised it
    assert all("needs" in m or "computed" in m for m in moments if m["level"] == "must")
    assert {m["id"]: m["needs"] for m in moments if m["stage"] == "pushback"} == {
        "price_objection_answered": "price_objection", "hesitation_asked": "hesitation", "callback_day_time": "callback"}
    assert len(card["facts"]) == 9 and [e["id"] for e in card["endings"]] == ["before_price", "after_price", "in_application", "application_done"]
    assert len(card["flag_types"]) == 10 and card["flag_types"][-1]["id"] == "offensive_remarks"
    assert [f["id"] for f in card["flag_types"] if f.get("from_record")] == ["waiting_period_not_explained", "saved_outcome_does_not_fit"]
    assert card["record_facts"]["saved_outcome"]["no_conversation"] == ["not_reached", "audio_issue"]
    assert card["record_facts"]["saved_outcome"]["flag_from_s"] == 60
    assert card["scoring"] == {"good_lift": 10, "min_musts": 3, "price_within_s": 300,
                               "flag_cap": {"if_any": "critical", "max_score": 50}}
    assert card["record_facts"]["plan_type"]["waiting_period"] == ["fe_graded", "fe_modified", "guaranteed_issue"]


def test_the_scripts_budget_and_family_questions_are_good_to_do_never_a_cost() -> None:
    level = {m["id"]: m["level"] for m in load_card(REAL)["moments"]}
    assert level["budget_first"] == level["who_handles"] == level["cost_made_real"] == level["why_now"] == "good"


def test_the_steps_winning_calls_skip_are_good_to_do_so_reaching_the_application_never_costs_points() -> None:
    level = {m["id"]: m["level"] for m in load_card(REAL)["moments"]}
    assert level["basics_before_price"] == level["payment_at_hand"] == level["plan_type_and_wait"] == level["read_back"] == "good"


def test_the_open_care_sentence_is_not_judged() -> None:
    card = load_card(REAL)
    assert not [m["id"] for m in card["moments"] if "open care" in (m["label"] + m.get("try", "")).lower()]


def test_no_suggested_line_asks_for_a_made_up_story_or_promises_approval() -> None:
    lines = " ".join(m.get("try", "") for m in load_card(REAL)["moments"]).lower()
    assert "story" not in lines and "my father" not in lines
    assert "approved" not in lines and "guarantee" not in lines


def test_the_frozen_versions_still_load_as_they_were() -> None:
    five = load_frozen(FROZEN_V5)
    assert five["version"] == 5
    assert list(five["categories"]) == ["opening", "discovery", "value_presentation", "objection_handling", "compliance", "close"]
    six = load_frozen(FROZEN_V6)
    assert six["version"] == 6 and len(six["moments"]) == 42 and len(six["stages"]) == 10
    assert six["scoring"]["flag_cap"] == {"if_any": "critical", "max_score": 50}


@pytest.mark.parametrize("change, problem", [
    (lambda c: c["moments"].append(dict(c["moments"][0], n=23)), "moment ids must be unique"),
    (lambda c: c["moments"][0].update(stage="nowhere"), "unknown stage"),
    (lambda c: c["moments"][0].update(level="nice"), "level"),
    (lambda c: c["moments"][0].update(needs="the_weather"), "needs unknown fact"),
    (lambda c: c["moments"][1].update(computed="a_feeling"), "computed must be"),
    (lambda c: c["moments"][1].update(needs="price_given"), "takes no needs"),
    (lambda c: c["moments"][1].update(n=1), "numbered"),
    (lambda c: c["moments"][0].update(stage="closing"), "order of their stages"),
    (lambda c: c["moments"][0].pop("label"), "no label"),
    (lambda c: c["moments"][0].update(weight=0), "weight"),
    (lambda c: c["stages"].append(dict(c["stages"][0])), "stage ids must be unique"),
    (lambda c: c["stages"][1].pop("starts_when"), "does not say when it starts"),
    (lambda c: c["facts"].append(dict(c["facts"][0])), "fact ids must be unique"),
    (lambda c: c["facts"].pop(0), "used by the rules"),
    (lambda c: c["endings"].pop(), "endings must be"),
    (lambda c: c["scoring"].pop("good_lift"), "good_lift"),
    (lambda c: c["scoring"].update(min_musts="three"), "min_musts"),
    (lambda c: c["scoring"].update(price_within_s=0), "price_within_s"),
    (lambda c: c["scoring"]["flag_cap"].update(if_any="minor"), "flag_cap"),
    (lambda c: c["flag_types"][0].update(severity="minor"), "unknown severity"),
    (lambda c: c["flag_types"].append(dict(c["flag_types"][0])), "flag_types ids must be unique"),
    (lambda c: c["required_phrases"][0].update(flag="nope"), "unknown flag"),
    (lambda c: c["record_facts"]["plan_type"]["waiting_period"].append("gold"), "waiting_period"),
    (lambda c: c.update(target_score="sixty"), "target_score"),
])
def test_a_bad_scorecard_is_refused_at_load(tmp_path: Path, change, problem: str) -> None:
    with pytest.raises(ValueError, match=problem):
        load_card(_broken(tmp_path, change))
