"""The trial of the script scorecard: stored, masked transcripts in; one page per call out, old
score beside new, for a person to judge.

It opens no database and changes no stored review. Its input is a folder of JSON files, one per
call: {external_id, old_score, old_scorecard_version, plan_type, known_sale, duration_s,
agent_name, transcript: {segments: [{start, end, speaker, text}]}}. Its output is Markdown under
--out, which holds callers' words and so stays out of git (results/ is ignored).

    python -m scripts.trial_v6 --in results/trial-v6/in --out results/trial-v6 --twice id1,id2,id3
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from scoring.output import timestamp_s
from transcribers.base import Segment, TranscriptResult

KINDS = {"first_conversation": "First conversation", "follow_up": "Follow-up call", "not_insurance": "Not about life insurance"}
NO_SCORE = {"not_insurance": "the call was not about life insurance", "too_short": "the call never got past “Get to know them”",
            "too_few_musts": "too few of the script's must-do steps applied"}


def to_result(call: dict[str, Any]) -> TranscriptResult:
    segments = [Segment(float(s.get("start") or 0), float(s.get("end") or s.get("start") or 0), (s.get("text") or "").strip(), s.get("speaker"))
                for s in (call.get("transcript") or {}).get("segments", []) if (s.get("text") or "").strip()]
    res = TranscriptResult(provider="stored", model="stored", call_id=str(call["external_id"]), segments=segments,
                           latency_s=0.0, audio_duration_s=float(call.get("duration_s") or (segments[-1].end if segments else 0)))
    res.known_sale = bool(call.get("known_sale"))        # type: ignore[attr-defined]
    res.plan_type = call.get("plan_type")                # type: ignore[attr-defined]
    return res


def _mmss(seconds: float) -> str:
    return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"


def words_at(res: TranscriptResult, stamp: str, agent: str | None, before: int = 8, after: int = 30, most: int = 8) -> list[str]:
    """The call's own lines around a time: never the model's wording."""
    at = timestamp_s(stamp)
    lines = [s for s in res.segments if at - before <= s.start <= at + after][:most]
    who = lambda s: "Speaker" if agent is None or not s.speaker else ("Agent" if s.speaker == agent else "Client")
    return [f"[{_mmss(s.start)}] {who(s)}: {s.text}" for s in lines]


def page(call: dict[str, Any], res: TranscriptResult, score: dict[str, Any], card: dict[str, Any]) -> str:
    out = [f"# {call['external_id']}", ""]
    if score.get("parse_error"):
        return "\n".join([*out, f"**The review did not finish:** {score.get('reason')}", ""])
    by_id = {m["id"]: m for m in card["moments"]}
    ending_label = {e["id"]: e["label"] for e in card.get("endings") or card["stages"]}
    rows = {m["id"]: m for m in score["moments"]}
    new = (f"**{score['overall_score']} of 100**" + (f" (held at the cap; {score['score_before_cap']} before it)"
                                                      if score["overall_score"] != score["score_before_cap"] else "")
           if score["overall_score"] is not None else f"**No score**: {NO_SCORE.get(score['no_score_reason'], score['no_score_reason'])}")
    musts = [(sum(s["musts_done"] for s in score["stage_results"]), sum(s["musts_applied"] for s in score["stage_results"]))][0]
    goods = [(sum(s["goods_done"] for s in score["stage_results"]), sum(s["goods_applied"] for s in score["stage_results"]))][0]
    ended = "not known, the recording was cut" if score["recording_cut"] else ending_label.get(score["ended_at"], "not known")
    out += [
        f"- Old score: **{call.get('old_score', '—')}** (scorecard {call.get('old_scorecard_version', '?')})",
        f"- New score: {new}",
        f"- {KINDS[score['call_kind']]} · length {_mmss(res.audio_duration_s)} · ended: {ended}",
        f"- Must {musts[0]} of {musts[1]} · Good {goods[0]} of {goods[1]}",
        f"- Agent on the record: {call.get('agent_name') or '—'} · heard on the call: {score.get('agent_name') or '—'}",
        "", score["summary"], "", "## Work on next", "",
    ]
    for pick in score["work_on"] or []:
        out += [f"- **{by_id[pick]['label']}** (listen from {rows[pick]['timestamp']})"]
        if by_id[pick].get("try"):
            out += [f"  - Try: “{by_id[pick]['try']}”"]
    if not score["work_on"]:
        out += ["- Nothing: no must-do step was missed."]
    out += ["", "## Missed must-do steps", ""]
    missed = [m for m in card["moments"] if rows[m["id"]]["result"] == "missed"]
    for m in (x for x in missed if x["level"] == "must"):
        row = rows[m["id"]]
        where = f"at {row['timestamp']}" if row["pointed"] else f"not asked in this part of the call (listen from {row['timestamp']})"
        out += [f"- **{m['label']}**: {where}"]
        if row.get("note"):
            out += [f"  - Reviewer's note: {row['note']}"]
        if row["pointed"]:
            out += [f"  - {line}" for line in words_at(res, row["timestamp"], score.get("agent_speaker"))]
    if not any(m["level"] == "must" for m in missed):
        out += ["- None."]
    out += ["", "## Good-to-do steps that were not done (these cost nothing)", ""]
    out += [f"- {m['label']}" for m in missed if m["level"] == "good"] or ["- None."]
    out += ["", "## By stage", "", "| Stage | Starts | Must | Good |", "|---|---|---|---|"]
    for s in score["stage_results"]:
        if not s["started"] and not s["musts_applied"] and not s["goods_applied"] and not s["musts_done"] and not s["goods_done"]:
            out += [f"| {s['label']} | — | not reached | |"]
        else:
            out += [f"| {s['label']} | {s['start'] or '—'} | {s['musts_done']} of {s['musts_applied']} | {s['goods_done']} of {s['goods_applied']} |"]
    done = [m for m in card["moments"] if rows[m["id"]]["result"] == "done"]
    out += ["", "## Done", ""] + [f"- {rows[m['id']]['timestamp']} {m['label']}" for m in done]
    flags = [f for f in score["findings"] if f["kind"] == "flag"]
    out += ["", "## Flags for a manager", ""]
    for f in flags:
        out += [f"- **{f['label']}** ({f['severity']}) at {f['timestamp']}: {f['text']}"]
        out += [f"  - {line}" for line in words_at(res, f["timestamp"], score.get("agent_speaker"))]
    out += [] if flags else ["- None."]
    listening = score["listening"]
    share = listening["discovery_talk_share"]
    price = listening.get("first_price_s")
    out += ["", "## Beside the score, not part of it", "",
            f"- First price: {'none given' if price is None else _mmss(price) + ' after the agent first spoke'}",
            f"- A hesitation was let go without a question: {'yes' if listening.get('hesitation_let_go') else 'no'}",
            f"- Agent's share of the talking before the price: {'not measured' if share is None else f'{round(share * 100)}%'}",
            f"- Next question followed what the client said: {listening['followed_client']['answer']}"
            + (f" (for example at {', '.join(listening['followed_client']['timestamps'])})" if listening['followed_client']['timestamps'] else ""),
            f"- Callback set with a day and a time: {listening['callback_set']}", "",
            "## Your call", "", "- [ ] Agree   - [ ] Disagree, because:", ""]
    return "\n".join(out)


def agreement(a: dict[str, Any], b: dict[str, Any]) -> tuple[float, int | None]:
    """Share of moments with the same result across two runs, and the gap between the two scores."""
    first, second = ({m["id"]: m["result"] for m in s["moments"]} for s in (a, b))
    same = sum(1 for key, value in first.items() if second.get(key) == value)
    gap = None if a["overall_score"] is None or b["overall_score"] is None else abs(a["overall_score"] - b["overall_score"])
    return same / len(first), gap


def agreed_score(card: dict[str, Any], a: dict[str, Any], b: dict[str, Any]) -> tuple[int | None, int]:
    """The score counting only the moments two runs gave the same result, and how many they did
    not. A moment the runs disagree on counts neither for nor against the agent."""
    from scoring import moments as rules
    first, second = ({m["id"]: m["result"] for m in s["moments"]} for s in (a, b))
    merged = {key: (value if second.get(key) == value else "not_applicable") for key, value in first.items()}
    unsure = sum(1 for key, value in first.items() if second.get(key) != value)
    if a["score_before_cap"] is None or b["score_before_cap"] is None:
        return None, unsure
    return rules.before_cap(card, merged), unsure


def safe_name(external_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", external_id).strip("-") or "call"


def run(in_dir: Path, out_dir: Path, twice: list[str], scorer: Any) -> str:
    out_dir.mkdir(parents=True, exist_ok=True)
    table = ["| Call | Old | New | Before cap | Kind | Ended at | Must | Flags | Tokens in / out |", "|---|---|---|---|---|---|---|---|---|"]
    repeats, tokens = [], []
    for path in sorted(in_dir.glob("*.json")):
        call = json.loads(path.read_text())
        res = to_result(call)
        score = scorer.score(res)
        (out_dir / f"{safe_name(call['external_id'])}.md").write_text(page(call, res, score, scorer.card))
        (out_dir / f"{safe_name(call['external_id'])}.score.json").write_text(json.dumps(score, indent=2, ensure_ascii=False))
        if score.get("parse_error"):
            table.append(f"| {call['external_id']} | {call.get('old_score', '—')} | did not finish | | | | | | |")
            continue
        meta = score["_meta"]
        tokens.append((meta.get("input_tokens") or 0, meta.get("output_tokens") or 0))
        endings = {e["id"]: e["label"] for e in scorer.card.get("endings") or scorer.card["stages"]}
        musts = (sum(s["musts_done"] for s in score["stage_results"]), sum(s["musts_applied"] for s in score["stage_results"]))
        table.append(f"| {call['external_id']} | {call.get('old_score', '—')} | {'no score' if score['overall_score'] is None else score['overall_score']} "
                     f"| {'' if score['score_before_cap'] is None else score['score_before_cap']} | {KINDS[score['call_kind']]} "
                     f"| {'cut' if score['recording_cut'] else endings.get(score['ended_at'], '—')} | {musts[0]} of {musts[1]} "
                     f"| {sum(1 for f in score['findings'] if f['kind'] == 'flag')} | {tokens[-1][0]} / {tokens[-1][1]} |")
        if call["external_id"] in twice or "all" in twice:
            again = scorer.score(res)
            (out_dir / f"{safe_name(call['external_id'])}.repeat.score.json").write_text(json.dumps(again, indent=2, ensure_ascii=False))
            if not again.get("parse_error"):
                share, gap = agreement(score, again)
                both, unsure = agreed_score(scorer.card, score, again)
                repeats.append(f"- {call['external_id']}: {round(share * 100)}% of the {len(score['moments'])} answers the same; scores "
                               + ("not comparable" if gap is None else f"{score['overall_score']} and {again['overall_score']} ({gap} apart)")
                               + f"; counting only what both runs agree on: {'no score' if both is None else both} before any cap ({unsure} unsure)")
    summary = ["# Trial of the scorecard", "", f"Scorecard version {scorer.card['version']}, scorer {scorer.version}, model {scorer.model}.", "", *table, ""]
    if repeats:
        summary += ["## The same call scored twice", "", "Accepted at 95% of answers the same and scores within 3 points.", "", *repeats, ""]
    if tokens:
        summary += ["## Size of one review", "", f"- Average tokens in: {round(sum(t[0] for t in tokens) / len(tokens))}",
                    f"- Average tokens out: {round(sum(t[1] for t in tokens) / len(tokens))}", ""]
    text = "\n".join(summary)
    (out_dir / "summary.md").write_text(text)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--in", dest="in_dir", type=Path, required=True)
    parser.add_argument("--out", dest="out_dir", type=Path, required=True)
    parser.add_argument("--twice", default="", help="external ids to score a second time, comma separated")
    args = parser.parse_args()
    from api.config import ROOT  # noqa: F401  (loads .env before the scorer reads its key)
    from scoring.rate_call import CallScorer
    print(run(args.in_dir, args.out_dir, [x for x in args.twice.split(",") if x], CallScorer()))


if __name__ == "__main__":
    main()
