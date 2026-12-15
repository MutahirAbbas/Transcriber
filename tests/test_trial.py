"""The trial writes pages from stored transcripts and touches nothing else."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scoring.output import normalize_score
from scripts import trial
from tests.test_scorer import CARD, answer, moment_answers


class FakeScorer:
    card, version, model = CARD, "7.test", "claude-test"

    def __init__(self, scores: list[dict[str, Any]]) -> None:
        self.scores, self.seen = scores, []

    def score(self, res: Any) -> dict[str, Any]:
        self.seen.append((res.call_id, res.known_sale, res.plan_type, res.audio_duration_s, len(res.segments)))
        return self.scores[min(len(self.seen) - 1, len(self.scores) - 1)]


def scored(**over: Any) -> dict[str, Any]:
    out = normalize_score(answer(**over), CARD, speakers={"SPEAKER_0"})
    out["_meta"] = {**out["_meta"], "input_tokens": 9000, "output_tokens": 2500}
    return out


def call_file(folder: Path, external_id: str, **over: Any) -> None:
    data = {"external_id": external_id, "old_score": 34, "old_scorecard_version": 5, "plan_type": "fe_graded", "known_sale": True,
            "duration_s": 300.0, "agent_name": "Josh",
            "transcript": {"segments": [{"start": 0.0, "end": 2.0, "speaker": "SPEAKER_0", "text": "Hi this is Josh with Open Care."},
                                        {"start": 2.0, "end": 4.0, "speaker": "SPEAKER_1", "text": "That is too much for me."},
                                        {"start": 4.0, "end": 5.0, "speaker": None, "text": "  "}]}, **over}
    (folder / f"{trial.safe_name(external_id)}.json").write_text(json.dumps(data))


def test_a_page_is_written_per_call_with_old_beside_new(tmp_path: Path) -> None:
    src, out = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    call_file(src, "opp1:rec1")
    missed = scored(moments=moment_answers(price_objection_answered={"answer": "no", "timestamp": "00:02", "note": "Moved on."}, read_back="no", who_for="no"),
                    findings=[{"kind": "flag", "flag_type": "approval_before_uw", "timestamp": "00:01", "text": "Promised approval."}])
    scorer = FakeScorer([missed])
    summary = trial.run(src, out, [], scorer)
    assert scorer.seen == [("opp1:rec1", True, "fe_graded", 300.0, 2)]       # the blank line is not a line of the call
    page = (out / "opp1-rec1.md").read_text()
    assert "Old score: **34** (scorecard 5)" in page and "**50 of 100** (held at the cap; 94 before it)" in page    # 11 of 13 is 84.6, plus 8 of 9 goods
    assert "ended: Application completed" in page and "Must 11 of 13 · Good 8 of 9" in page
    assert "at 00:02" in page and "[00:02] Client: That is too much for me." in page and "Reviewer's note: Moved on." in page
    assert "- **Before the call ends, read back the carrier, the amount, the monthly price and the first payment date**: at 09:00" in page    # where the application was finished
    assert "- Ask who the coverage is for" in page.split("these cost nothing")[1].split("## By stage")[0]
    assert "| When the caller pushes back | 03:00 | 2 of 3 | 0 of 0 |" in page
    assert "- First price: 02:00 after the agent first spoke" in page and "A hesitation was let go without a question: no" in page
    assert "Approval promised before the carrier decided" in page and "- [ ] Agree" in page
    assert "| opp1:rec1 | 34 | 50 | 94 | First conversation | Application completed | 11 of 13 | 1 | 9000 / 2500 |" in summary
    assert sorted(p.name for p in out.iterdir()) == ["opp1-rec1.md", "opp1-rec1.score.json", "summary.md"]
    assert sorted(p.name for p in src.iterdir()) == ["opp1-rec1.json"]


def test_a_call_scored_twice_reports_how_far_the_two_runs_agree(tmp_path: Path) -> None:
    src = tmp_path / "in"
    src.mkdir()
    call_file(src, "a")
    scorer = FakeScorer([scored(), scored(moments=moment_answers(read_back="no", who_for="no", price_fits="no"))])
    summary = trial.run(src, tmp_path / "out", ["a"], scorer)
    assert len(scorer.seen) == 2
    # the two answers the runs disagree on count neither way: every must-do step they agree on was done
    assert "- a: 86% of the 22 answers the same; scores 100 and 94 (6 apart); counting only what both runs agree on: 100 before any cap (3 unsure)" in summary
    assert (tmp_path / "out" / "a.repeat.score.json").exists()


def test_a_call_with_no_score_or_no_finish_still_gets_its_page(tmp_path: Path) -> None:
    src, out = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    call_file(src, "a")
    call_file(src, "b")
    trial.run(src, out, [], FakeScorer([scored(call_kind="not_insurance", call_outcome="wrong_number", sale=None),
                                           {"parse_error": True, "reason": "invalid JSON"}]))
    assert "**No score**: the call was not about life insurance" in (out / "a.md").read_text()
    assert "The review did not finish" in (out / "b.md").read_text()
