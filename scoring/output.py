"""The rules on the scorer's answer, enforced in code after the model replies.

`normalize_score` is pure: anything structurally wrong raises ScoreInvalid (the call goes to
`error` and Re-score retries). The model says what it heard: yes / no / did-not-come-up for each
moment of the script, and which stages started. Which moments applied, the score, the cap, the
things to work on and which flags exist are decided here and never taken from the model.
"""
from __future__ import annotations

import logging
import math
import re
from collections.abc import Collection
from typing import Any

from scoring import moments as rules
from scoring.listening import discovery_talk_share

log = logging.getLogger(__name__)

OUTCOMES = ("sale", "callback", "no_sale", "not_interested", "wrong_number", "unclear")
PLAN_TYPES = ("level", "graded", "guaranteed_issue", "unknown")
KINDS = ("flag", "coach", "good")
MAX_GOOD = 5
MAX_NOTE = 300
CUT_AT_S = 3590          # the dialer stops a recording at 59:59
END_SLACK_S = 5          # a time may round a little past the end of the audio
FOLLOWED = ("yes", "mostly", "no", "unclear")
CALLBACK = ("yes", "no", "na")
MAX_AGE = 130
MAX_USD = 10_000_000

_TS = re.compile(r"^(?:(\d{1,2}):)?(\d{1,3}):(\d{2})$")


class ScoreInvalid(ValueError):
    """The reason names fields only. It's stored and shown, so it never quotes the answer."""


def timestamp_s(ts: str) -> int:
    m = _TS.match(ts)
    if not m:
        raise ScoreInvalid(f"bad timestamp format ({len(ts)} chars)")
    hours, minutes, seconds = m.groups()
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)


def _mmss(ts: Any, where: str) -> str:
    """mm:ss with minutes allowed past 59, the form the transcript uses."""
    if not isinstance(ts, str):
        raise ScoreInvalid(f"{where}: timestamp missing")
    total = timestamp_s(ts.strip())
    return f"{total // 60:02d}:{total % 60:02d}"


def reject_constant(name: str) -> None:
    """For json.loads: NaN and Infinity aren't JSON, and shouldn't reach the database."""
    raise ScoreInvalid(f"answer contains {name}")


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ScoreInvalid(f"{where}: text missing")
    return value.strip()


def _opt_str(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _opt_num(value: Any, limit: int) -> int | float | None:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        return None
    return value if 0 <= value <= limit else None


def _customer(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    age = _opt_num(value.get("age"), MAX_AGE)
    out = {
        "first_name": _opt_str(value.get("first_name")),
        "last_name": _opt_str(value.get("last_name")),
        "age": int(age) if age is not None else None,
        "state": _opt_str(value.get("state")),
    }
    return out if any(v is not None for v in out.values()) else None


def _sale(value: Any, outcome: str) -> dict[str, Any] | None:
    if outcome != "sale" or not isinstance(value, dict):
        return None
    plan = value.get("plan_type")
    return {
        "coverage_usd": _opt_num(value.get("coverage_usd"), MAX_USD),
        "premium_monthly_usd": _opt_num(value.get("premium_monthly_usd"), MAX_USD),
        "carrier": _opt_str(value.get("carrier")),
        "plan_type": plan if plan in PLAN_TYPES else "unknown",
    }


def _findings(value: Any, card: dict[str, Any]) -> tuple[list[dict[str, Any]], int, int]:
    """Flags and good moments in the model's answer, how many flags were dropped for a type the
    scorecard does not let it raise, and how many coaching notes were dropped: coaching is made
    here from the missed moments, in the scorecard's words, never the model's."""
    if not isinstance(value, list):
        raise ScoreInvalid("findings missing")
    flag_types = {f["id"]: f for f in card["flag_types"] if not f.get("from_record")}
    out: list[dict[str, Any]] = []
    dropped = coaches = goods = 0
    for i, f in enumerate(value):
        where = f"findings[{i}]"
        if not isinstance(f, dict) or f.get("kind") not in KINDS:
            raise ScoreInvalid(f"{where}: kind must be one of {', '.join(KINDS)}")
        kind = f["kind"]
        if kind == "coach":
            coaches += 1
            continue
        item: dict[str, Any] = {
            "kind": kind,
            "category": _opt_str(f.get("category")) or ("compliance" if kind == "flag" else "general"),
            "timestamp": _mmss(f.get("timestamp"), where),
            "text": _text(f.get("text"), where),
        }
        if kind == "flag":
            flag = flag_types.get(f.get("flag_type"))
            if flag is None:
                dropped += 1
                continue
            item.update(flag_type=flag["id"], severity=flag["severity"], label=flag["label"])
        else:
            goods += 1
            if goods > MAX_GOOD:
                continue
        out.append(item)
    if dropped:
        log.warning("scorer raised %d flag(s) outside flag_types; dropped", dropped)
    return out, dropped, coaches


def _required_phrases(value: Any, card: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per scorecard phrase, or the answer is invalid. This decides a critical flag, and
    a text search can't tell who said a phrase or whether it came before personal data, so a
    phrase the model skipped is retried rather than guessed, and `present` must cite when."""
    given = {r.get("phrase"): r for r in value if isinstance(r, dict)} if isinstance(value, list) else {}
    out = []
    for req in card["required_phrases"]:
        phrase = req["phrase"]
        where = f"required_phrases[{phrase}]"
        entry = given.get(phrase)
        if entry is None or not isinstance(entry.get("present"), bool):
            raise ScoreInvalid(f"{where}: no answer")
        present = entry["present"]
        out.append({"phrase": phrase, "present": present,
                    "timestamp": _mmss(entry.get("timestamp"), where) if present else None})
    return out


def _missing_phrase_flags(phrases: list[dict[str, Any]], findings: list[dict[str, Any]],
                          card: dict[str, Any]) -> list[dict[str, Any]]:
    flag_types = {f["id"]: f for f in card["flag_types"]}
    raised = {f.get("flag_type") for f in findings}
    added = []
    for req, seen in zip(card["required_phrases"], phrases):
        if not req.get("flag"):      # reported only
            continue
        flag = flag_types[req["flag"]]
        if not seen["present"] and flag["id"] not in raised:
            raised.add(flag["id"])
            added.append({
                "kind": "flag", "category": "compliance", "timestamp": "00:00",
                "text": f"“{req['phrase']}” was not said"
                        + (" before any personal data." if req.get("before_personal_data") else "."),
                "flag_type": flag["id"], "severity": flag["severity"], "label": flag["label"],
            })
    return added


SALE_ANSWERS = ("yes", "no", "unclear")


def _retention(value: Any, card: dict[str, Any], outcome: str, known_sale: bool = False) -> list[dict[str, Any]] | None:
    """One answer per scorecard signal, for sales only. Lenient on purpose: a signal the model
    skipped or answered oddly is "unclear", because a missing fact must never fail a whole review."""
    signals = card.get("retention_signals") or []
    # the sender's own record outranks the model's reading of how the call ended
    if (outcome != "sale" and not known_sale) or not signals:
        return None
    given = {r.get("signal"): r for r in value if isinstance(r, dict)} if isinstance(value, list) else {}
    out = []
    for signal in signals:
        entry = given.get(signal["id"]) or {}
        answer = entry.get("answer") if entry.get("answer") in SALE_ANSWERS else "unclear"
        stamp = None
        if answer != "unclear" and isinstance(entry.get("timestamp"), str):
            try:
                stamp = _mmss(entry["timestamp"], "retention")
            except ScoreInvalid:
                stamp = None
        out.append({"signal": signal["id"], "answer": answer, "timestamp": stamp})
    return out


def _stage_starts(value: Any, card: dict[str, Any]) -> dict[str, str]:
    """Stage id → when it first started. A stage the scorecard does not have is left out."""
    known = {s["id"] for s in card["stages"]}
    out: dict[str, str] = {}
    for entry in value if isinstance(value, list) else []:
        if not isinstance(entry, dict) or entry.get("stage") not in known:
            continue
        try:
            start = _mmss(entry.get("start"), "stages")
        except ScoreInvalid:
            continue
        stage = entry["stage"]
        if stage not in out or timestamp_s(start) < timestamp_s(out[stage]):
            out[stage] = start
    return out


def _inside(ts: Any, duration_s: float) -> str | None:
    """A time in the call, or None: malformed, or past the end of the audio."""
    if not isinstance(ts, str):
        return None
    try:
        stamp = _mmss(ts, "moment")
    except ScoreInvalid:
        return None
    return None if duration_s > 0 and timestamp_s(stamp) > duration_s + END_SLACK_S else stamp


def _answers(value: Any, card: dict[str, Any], duration_s: float) -> dict[str, dict[str, Any]]:
    """Exactly one answer for every moment on the scorecard. A moment skipped, repeated or made up
    is retried rather than guessed: a guess either way would mark an agent for nothing, or hide a miss."""
    if not isinstance(value, list):
        raise ScoreInvalid("moments missing")
    known = {m["id"] for m in card["moments"]}
    out: dict[str, dict[str, Any]] = {}
    for i, entry in enumerate(value):
        where = f"moments[{i}]"
        if not isinstance(entry, dict) or entry.get("id") not in known:
            raise ScoreInvalid(f"{where}: not a moment on the scorecard")
        if entry["id"] in out:
            raise ScoreInvalid(f"{where}: answered twice")
        if entry.get("answer") not in rules.ANSWERS:
            raise ScoreInvalid(f"{where}: answer must be one of {', '.join(rules.ANSWERS)}")
        stamp = _inside(entry.get("timestamp"), duration_s)
        if entry["answer"] == "yes" and stamp is None:
            raise ScoreInvalid(f"{where}: a yes needs the time it happened")
        note = _opt_str(entry.get("note"))
        out[entry["id"]] = {"answer": entry["answer"], "timestamp": stamp, "note": note[:MAX_NOTE] if note else None}
    if len(out) != len(known):
        raise ScoreInvalid(f"moments: {len(known) - len(out)} of {len(known)} have no answer")
    return out


def _listening(value: Any, duration_s: float) -> dict[str, Any]:
    given = value if isinstance(value, dict) else {}
    followed = given.get("followed_client") if isinstance(given.get("followed_client"), dict) else {}
    answer = followed.get("answer") if followed.get("answer") in FOLLOWED else "unclear"
    stamps = [s for s in (_inside(t, duration_s) for t in followed.get("timestamps") or [] if isinstance(t, str)) if s][:2] \
        if isinstance(followed.get("timestamps"), list) else []
    callback = given.get("callback_set") if given.get("callback_set") in CALLBACK else "na"
    return {"followed_client": {"answer": answer, "timestamps": stamps}, "callback_set": callback}


def _seconds(starts: dict[str, str], stage: str) -> float | None:
    return float(timestamp_s(starts[stage])) if stage in starts else None


def normalize_score(data: Any, card: dict[str, Any], speakers: Collection[str] = (), known_sale: bool = False, *,
                    segments: Collection[Any] = (), duration_s: float = 0.0, plan_type: str | None = None) -> dict[str, Any]:
    try:
        return _normalize(data, card, speakers, known_sale, segments, duration_s, plan_type)
    except (TypeError, OverflowError, AttributeError):   # a list where a string belongs, and the like
        raise ScoreInvalid("answer has the wrong shape") from None


def _normalize(data: Any, card: dict[str, Any], speakers: Collection[str], known_sale: bool,
               segments: Collection[Any], duration_s: float, plan_type: str | None) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ScoreInvalid("answer is not a JSON object")
    outcome = data.get("call_outcome")
    if outcome not in OUTCOMES:
        raise ScoreInvalid("call_outcome is not one of the allowed values")
    call_kind = data.get("call_kind")
    if call_kind not in rules.CALL_KINDS:
        raise ScoreInvalid("call_kind is not one of the allowed values")
    agent_speaker = _opt_str(data.get("agent_speaker"))
    agent_speaker = agent_speaker if agent_speaker in speakers else None
    stage_ids = [s["id"] for s in card["stages"]]
    starts_at = data.get("starts_at") if call_kind == "follow_up" and data.get("starts_at") in stage_ids else None
    starts = _stage_starts(data.get("stages"), card)
    answers = _answers(data.get("moments"), card, duration_s)
    # An order rule answered yes or no says the thing happened (a price was quoted, a health question
    # was asked), so its stage started, listed or not. The stage list alone proved unsteady: the
    # same call listed "Health questions" on one run and left it out on the next.
    for m in card["moments"]:
        given = answers[m["id"]]
        if m["when"] == "order_rule" and given["answer"] in ("yes", "no") and m["stage"] not in starts:
            starts[m["stage"]] = given["timestamp"] or max(starts.values(), key=timestamp_s, default="00:00")
    started = [s for s in stage_ids if s in starts]
    cut = duration_s >= CUT_AT_S

    # ---- decided here, from what the model heard ----
    results = rules.decide(card, {i: a["answer"] for i, a in answers.items()}, started,
                           call_kind=call_kind, starts_at=starts_at, sale=outcome == "sale", cut=cut)
    by_id = {m["id"]: m for m in card["moments"]}
    moment_rows = []
    for m in card["moments"]:
        result, given = results[m["id"]], answers[m["id"]]
        if result == "done":
            stamp: str | None = given["timestamp"]
        elif result == "missed":
            stamp = rules.miss_time(card, m["id"], given["timestamp"], starts)
        else:
            stamp = None
        moment_rows.append({"id": m["id"], "result": result, "answer": given["answer"], "timestamp": stamp,
                            # a miss the model pointed at has words to show; one it did not has only a place to listen from
                            "pointed": result == "missed" and given["timestamp"] is not None,
                            "note": given["note"] if result == "missed" else None})
    times = {row["id"]: row["timestamp"] for row in moment_rows}
    notes = {row["id"]: row["note"] for row in moment_rows}

    reason = rules.no_score_reason(card, results, started, call_kind)
    before = None if reason else rules.before_cap(card, results)
    picks = data.get("work_on") if isinstance(data.get("work_on"), list) else []
    work_on = rules.pick_work_on(card, results, [p for p in picks if isinstance(p, str)])

    findings, dropped, dropped_coach = _findings(data.get("findings"), card)
    phrases = _required_phrases(data.get("required_phrases"), card)
    findings += _missing_phrase_flags(phrases, findings, card)
    plan = card.get("record_facts", {}).get("plan_type", {})
    if plan_type in (plan.get("waiting_period") or []) and results.get("plan_type_and_wait") == "missed":
        flag = next(f for f in card["flag_types"] if f["id"] == "waiting_period_not_explained")
        named = (plan.get("labels") or {}).get(plan_type, plan_type)
        findings.append({"kind": "flag", "category": "compliance", "timestamp": times["plan_type_and_wait"],
                         "text": f"The record says {named}; no waiting period was explained on this call.",
                         "flag_type": flag["id"], "severity": flag["severity"], "label": flag["label"]})
    for pick in work_on:
        moment = by_id[pick]
        findings.append({"kind": "coach", "category": moment["stage"], "timestamp": times[pick],
                         "text": notes[pick] or moment["label"], "better": moment.get("try") or moment["label"],
                         "coach_type": pick, "label": moment["label"]})
    findings.sort(key=lambda f: timestamp_s(f["timestamp"]))

    cap = card["scoring"]["flag_cap"]
    capped = any(f["kind"] == "flag" and f.get("severity") == cap["if_any"] for f in findings)
    overall = min(before, cap["max_score"]) if before is not None and capped else before

    listening = _listening(data.get("listening"), duration_s)
    listening["discovery_talk_share"] = discovery_talk_share(
        segments, agent_speaker, _seconds(starts, "get_to_know"), _seconds(starts, "recommendation"))
    return {
        "agent_speaker": agent_speaker,
        "agent_name": _opt_str(data.get("agent_name")),
        "customer": _customer(data.get("customer")),
        "call_outcome": outcome,
        "sale": _sale(data.get("sale"), outcome),
        "summary": _text(data.get("summary"), "summary"),
        "call_kind": call_kind,
        "starts_at": starts_at,
        "phases": sorted(({"phase": s, "start": starts[s]} for s in started), key=lambda p: timestamp_s(p["start"])),
        "moments": moment_rows,
        "stage_results": rules.stage_results(card, results, starts),
        "ended_at": rules.ended_at(card, started, cut),
        "recording_cut": cut,
        "overall_score": overall,
        "score_before_cap": before,
        "no_score_reason": reason,
        "work_on": work_on,
        "work_on_next": {"intro": "Work on next", "items": [by_id[p]["label"] for p in work_on]},
        "findings": findings,
        "required_phrases": phrases,
        "retention": _retention(data.get("retention"), card, outcome, known_sale),
        "listening": listening,
        "offered_coverage_usd": _opt_num(data.get("offered_coverage_usd"), MAX_USD),
        "record_facts": {"plan_type": plan_type} if plan_type else {},
        "_meta": {"dropped_flags": dropped, "dropped_coach": dropped_coach},
    }
