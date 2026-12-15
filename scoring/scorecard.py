"""Load and check scorecard.yaml. A bad scorecard should stop the app at startup, not surface
as a strange score later."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

SEVERITIES = ("critical", "major")
LEVELS = ("must", "good")
COMPUTED = ("price_early",)


def load_card(path: Path) -> dict[str, Any]:
    card = yaml.safe_load(path.read_text())
    problems = _problems(card)
    if problems:
        raise ValueError(f"{path.name}: " + "; ".join(problems))
    return card


def load_frozen(path: Path) -> dict[str, Any]:
    """An earlier version's scorecard, kept only to label the reviews it scored. Nothing is scored
    with it again, so it is not held to today's shape."""
    return yaml.safe_load(path.read_text())


def _whole(value: Any, least: int = 0) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


def _named(rows: list[dict[str, Any]], what: str) -> list[str]:
    ids = [r.get("id") for r in rows]
    out = [f"{what} ids must be unique"] if len(set(ids)) != len(ids) else []
    return out + [f"{what} {r.get('id')} has no label" for r in rows if not r.get("label")]


def _problems(card: dict[str, Any]) -> list[str]:
    stages = card.get("stages") or []
    stage_ids = [s.get("id") for s in stages]
    out = _named(stages, "stage")
    out += [f"stage {s.get('id')} does not say when it starts" for s in stages if not s.get("starts_when")]
    facts = card.get("facts") or []
    fact_ids = {f.get("id") for f in facts}
    out += _named(facts, "fact")
    endings = card.get("endings") or []
    out += _named(endings, "ending")
    if {e.get("id") for e in endings} != {"before_price", "after_price", "in_application", "application_done"}:
        out.append("endings must be before_price, after_price, in_application and application_done")
    out += [f"fact {name} is used by the rules and is not on the scorecard" for name in
            ("price_given", "caller_asked_price", "caller_asked_price_twice", "price_objection", "hesitation",
             "buying_signal", "application_started", "application_completed") if name not in fact_ids]

    moments = card.get("moments") or []
    ids = [m.get("id") for m in moments]
    if len(set(ids)) != len(ids):
        out.append("moment ids must be unique")
    if [m.get("n") for m in moments] != list(range(1, len(moments) + 1)):
        out.append("moments must be numbered 1, 2, 3… in order")
    for m in moments:
        name = m.get("id")
        if m.get("stage") not in stage_ids:
            out.append(f"moment {name} is in unknown stage {m.get('stage')}")
        if m.get("level") not in LEVELS:
            out.append(f"moment {name}: level must be one of {', '.join(LEVELS)}")
        if "needs" in m and m["needs"] not in fact_ids:
            out.append(f"moment {name} needs unknown fact {m['needs']}")
        if "computed" in m and (m["computed"] not in COMPUTED or "needs" in m):
            out.append(f"moment {name}: computed must be one of {', '.join(COMPUTED)}, and takes no needs")
        if not m.get("label"):
            out.append(f"moment {name} has no label")
        if "weight" in m and not _whole(m["weight"], 1):
            out.append(f"moment {name}: weight must be a whole number from 1")
    order = {s: i for i, s in enumerate(stage_ids)}
    places = [order[m["stage"]] for m in moments if m.get("stage") in order]
    if places != sorted(places):
        out.append("moments must follow the order of their stages")

    scoring = card.get("scoring") or {}
    for key in ("good_lift", "min_musts"):
        if not _whole(scoring.get(key)):
            out.append(f"scoring.{key} must be a whole number")
    if not _whole(scoring.get("price_within_s"), 1):
        out.append("scoring.price_within_s must be a whole number of seconds")
    cap = scoring.get("flag_cap") or {}
    if cap.get("if_any") not in SEVERITIES or not _whole(cap.get("max_score")):
        out.append("scoring.flag_cap needs if_any and max_score")

    flags = {f["id"]: f for f in card.get("flag_types") or []}
    if len(flags) != len(card.get("flag_types") or []):
        out.append("flag_types ids must be unique")
    out += [f"flag {f['id']} has unknown severity {f.get('severity')}"
            for f in flags.values() if f.get("severity") not in SEVERITIES]
    out += [f"flag {f['id']} has no label" for f in flags.values() if not f.get("label")]
    out += [f"required phrase {r['phrase']!r} maps to unknown flag {r.get('flag')}"
            for r in card.get("required_phrases") or [] if r.get("flag") is not None and r.get("flag") not in flags]

    plan = (card.get("record_facts") or {}).get("plan_type") or {}
    flag_from = ((card.get("record_facts") or {}).get("saved_outcome") or {}).get("flag_from_s", 0)
    if isinstance(flag_from, bool) or not isinstance(flag_from, (int, float)) or flag_from < 0:
        out.append("record_facts.saved_outcome.flag_from_s must be a number of seconds, zero or more")
    if not set(plan.get("waiting_period") or []) <= set(plan.get("known") or []):
        out.append("record_facts.plan_type.waiting_period must all be on its known list")

    signals = card.get("retention_signals") or []
    if len({s.get("id") for s in signals}) != len(signals):
        out.append("retention_signals ids must be unique")
    out += [f"retention signal {s.get('id')} has no label" for s in signals if not s.get("label")]
    if not _whole(card.get("target_score")):
        out.append("target_score must be a whole number")
    return out
