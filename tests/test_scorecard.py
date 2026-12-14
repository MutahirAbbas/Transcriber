from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
import yaml

from api.config import ROOT
from scoring.scorecard import load_card, load_frozen

REAL = ROOT / "scoring" / "scorecard.yaml"
FROZEN_V5 = ROOT / "scoring" / "scorecard.v5.yaml"


def _broken(tmp_path: Path, change) -> Path:
    card = yaml.safe_load(REAL.read_text())
    change(card)
    path = tmp_path / "card.yaml"
    path.write_text(yaml.safe_dump(card))
    return path


def test_the_real_scorecard_loads() -> None:
    card = load_card(REAL)
    assert card["version"] == 6 and card["target_score"] == 60
    assert [s["id"] for s in card["stages"]] == [
        "opening", "get_to_know", "wants", "price_budget", "family", "making_real", "health",
        "recommendation", "application", "decision"]
    moments = card["moments"]
    assert [m["n"] for m in moments] == list(range(1, 43))
    assert Counter(m["level"] for m in moments) == {"must": 23, "good": 19}
    opening = {m["id"]: m["level"] for m in moments if m["stage"] == "opening"}
    assert (opening["greeting"], opening["intro"]) == ("must", "good")       # a greeting is the must; the Open Care sentence is not
    assert [m["id"] for m in moments if m["when"] == "order_rule"] == ["no_quote_before_budget", "health_not_first"]
    assert sum(1 for m in moments if m["level"] == "must" and m["when"] == "comes_up") == 4
    assert len(card["flag_types"]) == 8
    assert [f["id"] for f in card["flag_types"] if f.get("from_record")] == ["waiting_period_not_explained"]
    assert card["scoring"] == {"good_lift": 10, "min_musts": 5, "short_call_stage": "get_to_know",
                               "flag_cap": {"if_any": "critical", "max_score": 50}}
    assert card["record_facts"]["plan_type"]["waiting_period"] == ["fe_graded", "fe_modified", "guaranteed_issue"]


def test_the_open_care_sentence_is_not_judged() -> None:
    card = load_card(REAL)
    assert not [m["id"] for m in card["moments"] if "open care" in (m["label"] + m.get("try", "")).lower()]


def test_no_suggested_line_asks_for_a_made_up_story() -> None:
    lines = " ".join(m.get("try", "") for m in load_card(REAL)["moments"]).lower()
    assert "story" not in lines and "my father" not in lines


def test_the_frozen_version_5_still_loads() -> None:
    card = load_frozen(FROZEN_V5)
    assert card["version"] == 5
    assert list(card["categories"]) == ["opening", "discovery", "value_presentation", "objection_handling", "compliance", "close"]


@pytest.mark.parametrize("change, problem", [
    (lambda c: c["moments"].append(dict(c["moments"][0], n=42)), "moment ids must be unique"),
    (lambda c: c["moments"][0].update(stage="nowhere"), "unknown stage"),
    (lambda c: c["moments"][0].update(level="nice"), "level"),
    (lambda c: c["moments"][0].update(when="sometimes"), "when"),
    (lambda c: c["moments"][1].update(n=1), "script order"),
    (lambda c: c["moments"][0].pop("label"), "no label"),
    (lambda c: c["moments"][0].update(weight=0), "weight"),
    (lambda c: c["stages"].append(dict(c["stages"][0])), "stage ids must be unique"),
    (lambda c: c["stages"][3].pop("starts_when"), "does not say when it starts"),
    (lambda c: c["scoring"].pop("good_lift"), "good_lift"),
    (lambda c: c["scoring"].update(min_musts="five"), "min_musts"),
    (lambda c: c["scoring"].update(short_call_stage="nowhere"), "short_call_stage"),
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
