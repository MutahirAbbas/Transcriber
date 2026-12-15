"""Settings from env. Import this before `pipeline` / `scoring`: they read env vars
at import time, so .env has to be loaded first."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from scoring.scorecard import load_card, load_frozen

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Scorecard:
    """One version of the scorecard, as the API and the screens use it. Version 7 scores a call
    by how our best calls go; version 6 scored it against the written script, and version 5 and
    earlier scored six weighted categories. The earlier ones are kept only to label the reviews
    they made."""
    categories: list[str]          # v5: scorecard order — tie-break for "weakest". v6: none
    required_phrases: list[str]
    version: int = 2
    target_score: int = 60
    labels: dict[str, str] = field(default_factory=dict)     # v5: category key → label
    phases: list[dict] = field(default_factory=list)         # {id, label, category}, in bar order
    weights: dict[str, int] = field(default_factory=dict)    # v5: category key → weight
    flag_types: list[dict] = field(default_factory=list)     # {id, label, severity}
    coach_types: list[dict] = field(default_factory=list)    # {id, category, label, try?, try_es?}
    compliance_cap: dict = field(default_factory=dict)
    retention_signals: list[dict] = field(default_factory=list)   # {id, label}
    stages: list[dict] = field(default_factory=list)         # v6: {id, label}, in script order
    moments: list[dict] = field(default_factory=list)        # v6: {id, n, stage, level, when, label, try?, try_es?}
    scoring: dict = field(default_factory=dict)              # v6: the numbers the score is made with
    endings: list[dict] = field(default_factory=list)        # v7: {id, label}, where a call can end
    facts: list[dict] = field(default_factory=list)          # v7: {id, label}, what the model reports about the call

    def copy_for_review(self) -> dict:
        """The names in force when a review was scored, sent with it so the sender never needs
        this service to label them."""
        out = {
            "version": self.version, "target_score": self.target_score,
            "categories": [{"id": key, "label": self.labels.get(key, key), "weight": self.weights.get(key)}
                           for key in self.categories],
            "phases": self.phases, "required_phrases": self.required_phrases,
            "flag_types": self.flag_types, "coach_types": self.coach_types, "compliance_cap": self.compliance_cap,
            "retention_signals": self.retention_signals,
        }
        if self.moments:
            out.update(stages=self.stages, moments=self.moments, scoring=self.scoring)
        if self.endings:
            out.update(endings=self.endings, facts=self.facts)
        return out


WORKER_MODES = ("local", "remote")


@dataclass(frozen=True)
class Settings:
    db_path: Path
    uploads_dir: Path              # web uploads; data/calls stays the benchmark's reference set
    provider: str                  # active transcriber, e.g. "whisper_local"
    scorecard_path: Path
    # local: the in-process worker transcribes and scores.
    # remote: never transcribes here — a Mac worker claims calls over /api/worker; we only score.
    worker_mode: str = "local"
    worker_token: str | None = None          # bearer token for /api/worker/*; unset = worker API refuses all
    ingest_token: str | None = None          # bearer token for /api/ingest/*; unset = that door refuses all
    keywords_path: Path = ROOT / "data" / "keywords.txt"   # sent to the worker with each claim
    session_secret: str | None = None        # signs the login cookie; required whenever auth is on
    auth_disabled: bool = False              # AUTH_DISABLED=1: honoured in local mode only
    # LOGIN_USER / LOGIN_PASS: a sign-in account kept in step with .env at startup (not USER:
    # that's already the OS account name, and .env never overrides a variable that's set)
    login_user: str | None = None
    login_pass: str | None = None

    @property
    def remote(self) -> bool:
        return self.worker_mode == "remote"

    @property
    def auth_enabled(self) -> bool:
        # never off on the server: AUTH_DISABLED is ignored in remote mode
        return not (self.auth_disabled and not self.remote)


def load_settings() -> Settings:
    mode = os.environ.get("WORKER_MODE", "local").strip().lower()
    if mode not in WORKER_MODES:
        raise ValueError(f"WORKER_MODE must be one of {WORKER_MODES}, not {mode!r}")
    return Settings(
        db_path=Path(os.environ.get("CALLBENCH_DB", ROOT / "data" / "call-bench.db")),
        uploads_dir=Path(os.environ.get("CALLBENCH_UPLOADS_DIR", ROOT / "data" / "uploads")),
        provider=os.environ.get("TRANSCRIBER", "whisper_local"),
        scorecard_path=ROOT / "scoring" / "scorecard.yaml",
        worker_mode=mode,
        worker_token=os.environ.get("WORKER_TOKEN") or None,
        ingest_token=os.environ.get("INGEST_TOKEN") or None,
        keywords_path=Path(os.environ.get("CALLBENCH_KEYWORDS", ROOT / "data" / "keywords.txt")),
        session_secret=os.environ.get("SESSION_SECRET") or None,
        auth_disabled=os.environ.get("AUTH_DISABLED", "").strip().lower() in ("1", "true", "yes"),
        login_user=os.environ.get("LOGIN_USER", "").strip() or None,
        login_pass=os.environ.get("LOGIN_PASS") or None,
    )


def load_scorecard(path: Path) -> Scorecard:
    """The scorecard calls are scored with. Its moments stand where the coaching habits stood, in
    the same shape, so whatever counts habits by id counts moments."""
    return _moments_scorecard(load_card(path))


def load_frozen_moments_scorecard(path: Path) -> Scorecard:
    """A version that scored by moments (6 on) and no longer scores anything: read as it was written."""
    return _moments_scorecard(load_frozen(path))


def _moments_scorecard(card: dict) -> Scorecard:
    return Scorecard(
        categories=[],
        required_phrases=[r["phrase"] for r in card["required_phrases"]],
        version=card["version"],
        target_score=card["target_score"],
        phases=[{"id": s["id"], "label": s["label"], "category": s["id"]} for s in card["stages"]],
        flag_types=card["flag_types"],
        coach_types=[{"id": m["id"], "category": m["stage"], "label": m["label"],
                      **{key: m[key] for key in ("try", "try_es") if m.get(key)}} for m in card["moments"]],
        retention_signals=card.get("retention_signals") or [],
        stages=card["stages"],
        moments=card["moments"],
        scoring=card["scoring"],
        endings=card.get("endings") or [],
        facts=card.get("facts") or [],
    )


def load_frozen_scorecard(path: Path) -> Scorecard:
    """A version that scored six weighted categories. Read-only: nothing is scored with it again."""
    card = load_frozen(path)
    return Scorecard(
        categories=list(card["categories"]),
        required_phrases=[r["phrase"] for r in card["required_phrases"]],
        version=card["version"],
        target_score=card["target_score"],
        labels={key: c["label"] for key, c in card["categories"].items()},
        phases=card["phases"],
        weights={key: c["weight"] for key, c in card["categories"].items()},
        flag_types=card["flag_types"],
        coach_types=card.get("coach_types") or [],
        compliance_cap=card["compliance_cap"],
        retention_signals=card.get("retention_signals") or [],
    )


FROZEN_VERSION = 5
FROZEN_MOMENTS_VERSIONS = (6,)


def load_scorecards(path: Path) -> dict[int, Scorecard]:
    """Every version a stored review may have been scored with: the live one, and the frozen ones."""
    live = load_scorecard(path)
    frozen = load_frozen_scorecard(ROOT / "scoring" / f"scorecard.v{FROZEN_VERSION}.yaml")
    earlier = [load_frozen_moments_scorecard(ROOT / "scoring" / f"scorecard.v{v}.yaml") for v in FROZEN_MOMENTS_VERSIONS]
    return {frozen.version: frozen, **{card.version: card for card in earlier}, live.version: live}


def card_for(cards: dict[int, Scorecard], scorer_version: str | None) -> Scorecard:
    """The scorecard that made a score. `scorer_version` is "<card version>.<prompt hash>"; a score
    from before versions were recorded, or from one we no longer hold, reads with the frozen one."""
    head = (scorer_version or "").split(".", 1)[0]
    return cards.get(int(head) if head.isdigit() else FROZEN_VERSION) or cards[FROZEN_VERSION]
