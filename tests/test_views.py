"""The shared views withhold, before unblinding, everything that depends on the evaluation records (#31; #29 D9).

The trial and experiment views must not change as packets, verdicts, audits and adjudication triggers are
recorded, and must never name a label or the audit sample. Label-level progress belongs to the evaluation view.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pytest
from conftest import DefinitionFiles
from test_evaluation import ALL_PASS, FC, SI, TD, Harness, label_of, planned

from thingamajig.evidence import TrialState
from thingamajig.outcomes import comparison_eligibility, summarize, trace_trial
from thingamajig.views import WITHHELD, evaluation_view, experiment_view, to_data, trial_view

# The engine's evaluation-derived gaps and reasons, each of which ties a trial or an arm to a label or a verdict.
EVALUATION_TEXTS = (
    "selected for audit",
    "adjudication pending",
    "unknown verdict",
    "audit disagreement",
    "critical gates without a pass or fail",
    "no initial blinded verdict",
    "packet is not built",
    "has no evaluated outcome",
    "pkt-",
)


def shown(harness: Harness, trials: list[uuid.UUID]) -> str:
    """Everything the CLI's trial and compare views, and the workbench's, would show."""
    views: list[Any] = [trial_view(harness.store, harness.experiment, t) for t in trials]
    views.append(experiment_view(harness.store, harness.experiment))
    return json.dumps(to_data(views), sort_keys=True)


def review_with_triggers(harness: Harness, trials: list[uuid.UUID]) -> None:
    """Every label reviewed; one has an unknown critical gate, one an unknown reported dimension; the sample is audited."""
    labels = [label_of(harness, t) for t in trials]
    harness.review(labels[0], {FC: "unknown", TD: "pass", SI: "pass"})
    harness.review(labels[1], {FC: "pass", TD: "unknown", SI: "pass"})
    harness.review(labels[2], ALL_PASS)
    sample = harness.evaluation.plan().audit_sample[0]
    harness.evaluation.record_audit(sample, auditor="auditor-1", verdicts={FC: "fail", TD: "pass", SI: "pass"}, rationale="disagrees")


@pytest.fixture
def harness(tmp_path: Path, definition_files: DefinitionFiles) -> Harness:
    return Harness(tmp_path, definition_files)


def test_recording_evaluation_records_changes_no_trial_or_arm_value_before_unblinding(harness: Harness) -> None:
    trials, _ = planned(harness)
    before = shown(harness, trials)
    review_with_triggers(harness, trials)
    assert any(harness.evaluation.pending_triggers(label_of(harness, t), "blinded") for t in trials)
    assert shown(harness, trials) == before


def test_no_label_or_evaluation_progress_is_named_next_to_a_trial_or_arm(harness: Harness) -> None:
    trials, labels = planned(harness)
    review_with_triggers(harness, trials)
    text = shown(harness, trials)
    for label in labels:
        assert label not in text
    for evaluation_text in EVALUATION_TEXTS:
        assert evaluation_text not in text, evaluation_text
    view = trial_view(harness.store, harness.experiment, trials[0])
    assert f"evaluation progress (audit, packets, verdicts, adjudication): {WITHHELD}" in view.gaps
    assert "unblinding is not recorded" in view.gaps
    experiment = experiment_view(harness.store, harness.experiment)
    assert all(f"slots evaluated from verdicts: {WITHHELD}" in g.missing for g in experiment.arms)
    for comparison in experiment.comparisons:
        assert not comparison.may_report
        assert not any("has no evaluated outcome" in r for r in comparison.reasons)
        assert sum("whether it has an evaluated outcome is" in r for r in comparison.reasons) == 2


def test_label_level_progress_stays_in_the_evaluation_view(harness: Harness) -> None:
    trials, labels = planned(harness)
    review_with_triggers(harness, trials)
    rows = {r.label: r for r in evaluation_view(harness.store, harness.experiment).labels}
    assert sorted(rows) == sorted(labels)
    assert any(t.startswith("blinded: unknown verdict") for r in rows.values() for t in r.pending_triggers)
    assert json.dumps(to_data(rows)).count(str(trials[0])) == 0


def test_gaps_from_the_runs_own_evidence_stay_visible(harness: Harness) -> None:
    complete = harness.trial(1, wall_clock=False)
    cancelled = harness.trial(2, TrialState.CANCELLED)
    harness.plan()
    gaps = trial_view(harness.store, harness.experiment, complete).gaps
    assert "check results: none recorded" in gaps and "elapsed time: no wall_clock_seconds measurement with a value" in gaps
    cancelled_gaps = trial_view(harness.store, harness.experiment, cancelled).gaps
    assert any(g.startswith("no review packet: ") for g in cancelled_gaps)
    assert "the trial is cancelled: a missing outcome, not imputed (#29 D8)" in cancelled_gaps
    arm = next(g for g in experiment_view(harness.store, harness.experiment).arms if g.arm == harness.arms[2])
    assert "slot 2: the trial is cancelled: a missing outcome, not imputed (#29 D8)" in arm.missing
    assert any(m.endswith("no trial fills it") for g in experiment_view(harness.store, harness.experiment).arms for m in g.missing)


def test_after_unblinding_the_engines_full_gaps_and_reasons_are_shown(harness: Harness) -> None:
    trials, _ = planned(harness)
    review_with_triggers(harness, trials)
    for trial_id in trials:
        label = label_of(harness, trial_id)
        for dimension in (FC, TD):
            if dimension.value in " ".join(harness.evaluation.pending_triggers(label, "blinded")):
                harness.evaluation.record_adjudication(
                    label, "blinded", adjudicator="lead", dispositions={dimension: "pass"}, rationale="checked", evidence=["patch.diff"]
                )
    harness.evaluation.unblind(unblinded_by="lead", authority="https://example.invalid/decision")
    view = trial_view(harness.store, harness.experiment, trials[0])
    assert view.label == label_of(harness, trials[0])
    experiment = experiment_view(harness.store, harness.experiment)
    assert experiment.pooled_full_pass != WITHHELD
    assert not any(WITHHELD in m for g in experiment.arms for m in g.missing)
    for trial_id in trials:
        assert trial_view(harness.store, harness.experiment, trial_id).gaps == trace_trial(harness.store, harness.experiment, trial_id).gaps
    summary = summarize(harness.store, harness.experiment)
    assert [g.missing for g in experiment.arms] == [g.missing for g in summary.arms]
    assert [c.reasons for c in experiment.comparisons] == [c.reasons for c in comparison_eligibility(harness.store, harness.experiment)]
