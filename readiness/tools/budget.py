"""The #32 session cap and retry allowance, counted from durable evidence.

R32-2 caps the readiness verification at nine agent sessions: two for the adapter demonstration, three trials,
three reviewer sessions and one retry for an infrastructure failure. R32-7 keeps the single retry. Both counts
come from records, never from memory:

- a trial session is a trial of a readiness experiment whose runtime events include ``agent_launched``;
- a reviewer session is the ``session.json`` record ``review.py`` writes before it launches Claude Code for a
  label's blinded pass. The evidence/role pass continues that same session (R32-7), so it adds none;
- a retry is a readiness trial that replaces another (its lineage names the trial it replaces).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from thingamajig.evidence import EvidenceStore

SESSION_CAP = 9
RETRY_ALLOWANCE = 1
READINESS_EXPERIMENTS = ("readiness-adapter-demo", "readiness-end-to-end")


@dataclass(frozen=True)
class Usage:
    trial_sessions: int
    reviewer_sessions: int
    retries: int

    @property
    def sessions(self) -> int:
        return self.trial_sessions + self.reviewer_sessions

    def describe(self) -> str:
        return (
            f"{self.sessions} of {SESSION_CAP} agent sessions used ({self.trial_sessions} trial, {self.reviewer_sessions} reviewer); "
            f"{self.retries} of {RETRY_ALLOWANCE} retry used"
        )


def usage(store: EvidenceStore, reviews: Path | None) -> Usage:
    """Count the sessions and retries recorded so far."""
    recorded = {m.experiment_id for m in store.experiments()}
    trial_sessions = retries = 0
    for experiment_id in READINESS_EXPERIMENTS:
        if experiment_id not in recorded:
            continue
        for trial in store.trials(experiment_id):
            if trial.lineage.replaces is not None:
                retries += 1
            if any(e.kind == "agent_launched" for e in store.runtime_events(experiment_id, trial.trial_id)):
                trial_sessions += 1
    return Usage(trial_sessions, reviewer_session_count(reviews), retries)


def reviewer_session_count(reviews: Path | None) -> int:
    """Reviewer sessions started: one per label's session record, whatever its outcome."""
    if reviews is None or not reviews.is_dir():
        return 0
    count = 0
    for record in sorted(reviews.glob("*/session.json")):
        data = json.loads(record.read_text())
        if data.get("launched"):
            count += 1
    return count
