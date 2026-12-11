"""Outcomes, summaries, comparison eligibility, the trace and agent-free re-evaluation (#42)."""

import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from conftest import DefinitionFiles
from test_evaluation import ALL_PASS, FC, SI, TD, Harness, label_of, planned

from thingamajig.definition import Dimension, Strategy
from thingamajig.evidence import EvidenceStoreError, TrialState
from thingamajig.outcomes import (
    _definition_reasons,
    comparison_eligibility,
    summarize,
    trace_trial,
    trial_outcomes,
)


@pytest.fixture
def harness(tmp_path: Path, definition_files: DefinitionFiles) -> Harness:
    return Harness(tmp_path, definition_files)


def outcome_of(harness: Harness, trial_id: uuid.UUID) -> Any:
    return next(o for o in trial_outcomes(harness.store, harness.experiment) if o.trial_id == trial_id)


def finished(harness: Harness, verdicts: dict[uuid.UUID, dict[Dimension, str]] | None = None) -> list[uuid.UUID]:
    """Three prepared, reviewed, audited and unblinded trials."""
    trials, _ = planned(harness)
    for trial in trials:
        harness.review(label_of(harness, trial), (verdicts or {}).get(trial))  # type: ignore[arg-type]
    for label in harness.evaluation.plan().audit_sample:
        reviewed = harness.evaluation.verdict(label, "blinded")
        assert reviewed is not None
        harness.evaluation.record_audit(label, auditor="auditor", verdicts=reviewed.verdicts, rationale="agrees")
    harness.evaluation.unblind(unblinded_by="maintainer", authority="analysis plan")
    return trials


# Outcomes (AC3; R42-3; #29 D8)


def test_a_full_pass_needs_only_the_critical_gates_and_each_gate_is_recorded(harness: Harness) -> None:
    trials, _ = planned(harness)
    reviewed = {trials[0]: {**ALL_PASS, TD: "fail"}, trials[1]: {**ALL_PASS, SI: "fail"}, trials[2]: ALL_PASS}
    for trial, verdicts in reviewed.items():
        harness.review(label_of(harness, trial), verdicts)  # type: ignore[arg-type]
    first, second, third = (outcome_of(harness, t) for t in trials)
    assert first.full_pass == "pass" and first.gates == {FC: "pass", SI: "pass"}
    assert first.reported[TD] == "fail" and first.reported[Dimension.EVIDENCE_AND_ROLE_BOUNDARIES] is None
    assert second.full_pass == "fail" and second.gates == {FC: "pass", SI: "fail"}
    assert third.full_pass == "pass"


def test_failed_trials_are_quality_failures_and_stopped_ones_are_missing(harness: Harness) -> None:
    failed = harness.trial(1, TrialState.FAILED)
    cancelled = harness.trial(2, TrialState.CANCELLED)
    unstarted = harness.trial(3, TrialState.PLANNED)
    assert outcome_of(harness, failed).full_pass == "fail"
    assert "#29 D8" in outcome_of(harness, failed).reasons[0]
    assert outcome_of(harness, cancelled).full_pass == "missing"
    assert outcome_of(harness, unstarted).full_pass == "missing"
    assert all(o.gates == {FC: None, SI: None} for o in trial_outcomes(harness.store, harness.experiment))


def test_a_pending_adjudication_leaves_the_outcome_unknown_until_it_is_resolved(harness: Harness) -> None:
    trial = harness.trial(1)
    harness.prepare(trial)
    harness.evaluation.create_plan(audit_size=1, audit_seed=7, created_by="operator")
    label = label_of(harness, trial)
    harness.review(label, {FC: "pass", TD: "pass", SI: "unknown"})
    pending = outcome_of(harness, trial)
    assert pending.full_pass == "unknown" and any("adjudication pending" in r for r in pending.reasons)
    harness.evaluation.record_adjudication(label, "blinded", adjudicator="m", dispositions={SI: "pass"}, rationale="r", evidence=["patch.diff"])
    assert outcome_of(harness, trial).full_pass == "pass"


# Re-runs (AC6): only an infrastructure-failed trial is re-run, as a new trial with lineage


def test_a_rerun_is_a_new_trial_with_lineage_that_fills_the_slot(harness: Harness) -> None:
    original = harness.trial(1, TrialState.INFRASTRUCTURE_FAILED, output=False)
    replacement = harness.trial(1, replaces=original)
    assert replacement != original
    assert outcome_of(harness, original).counted is False and outcome_of(harness, original).full_pass == "missing"
    assert outcome_of(harness, replacement).counted is True
    trace = trace_trial(harness.store, harness.experiment, original)
    assert trace.replaced_by == [replacement]
    assert trace_trial(harness.store, harness.experiment, replacement).replaces == original
    arm = next(g for g in summarize(harness.store, harness.experiment).arms if g.arm == "B")
    assert arm.slots == 1 and arm.attempts == 2 and arm.states == {"completed": 1, "infrastructure-failed": 1}
    with pytest.raises(EvidenceStoreError, match="only an infrastructure-failed trial can be replaced"):
        harness.store.create_trial(harness.experiment, 1, replaces=replacement)


# Summaries (C9) and stages (AC5)


def test_summaries_count_each_arm_and_task_and_list_per_trial_values(harness: Harness) -> None:
    trials = finished(harness, {})
    summary = summarize(harness.store, harness.experiment)
    assert summary.stage == "A" and summary.label == "exploratory" and summary.unblinded
    by_arm = {g.arm: g for g in summary.arms}
    assert by_arm["A"].strategy is Strategy.FULL and by_arm["A"].full_pass == {"pass": 1, "fail": 0, "unknown": 0, "missing": 0}
    assert by_arm["A"].gates["functional_correctness"]["pass"] == 1
    assert by_arm["A"].reported["evidence_and_role_boundaries"]["not_assessed"] == 1
    assert by_arm["A"].delivered_bytes == [40] and by_arm["B"].delivered_bytes == [60] and by_arm["B"].initial_bytes == [40]
    assert by_arm["C"].wall_clock_seconds == [12.5]
    assert [(g.arm, g.task) for g in summary.arm_tasks] == [("A", "testbed-14"), ("B", "testbed-14"), ("C", "testbed-14")]
    assert summary.pooled_full_pass == {"pass": 3, "fail": 0, "unknown": 0, "missing": 0}
    assert len(trials) == 3


def test_an_unfilled_slot_is_counted_missing(harness: Harness) -> None:
    harness.trial(1)
    summary = summarize(harness.store, harness.experiment)
    assert summary.pooled_full_pass["missing"] == 3
    assert next(g for g in summary.arms if g.arm == "A").missing == ["slot 2: no trial fills it"]


def test_stage_b_is_labelled_confirmatory(tmp_path: Path, definition_files: DefinitionFiles) -> None:
    data = definition_files.data()
    data["stage"] = "B"
    harness = Harness(tmp_path, definition_files, data)
    assert summarize(harness.store, harness.experiment).label == "confirmatory"
    assert {c.label for c in comparison_eligibility(harness.store, harness.experiment)} == {"confirmatory"}


def test_a_trial_from_another_stage_is_never_combined(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    trial = harness.store.trial(harness.experiment, harness.trial(1))
    monkeypatch.setattr(harness.store, "trials", lambda _: [trial.model_copy(update={"stage": "B"})])
    with pytest.raises(EvidenceStoreError, match="is stage B, not A"):
        summarize(harness.store, harness.experiment)


# Comparison eligibility (AC4)


def test_every_comparison_may_be_reported_when_its_preconditions_hold(harness: Harness) -> None:
    finished(harness)
    comparisons = comparison_eligibility(harness.store, harness.experiment)
    assert [(c.treatment, c.reference) for c in comparisons] == [
        (Strategy.AGENT_SELECTED, Strategy.FULL),
        (Strategy.RULE_BASED, Strategy.FULL),
        (Strategy.RULE_BASED, Strategy.AGENT_SELECTED),
    ]
    assert all(c.may_report and c.reasons == [] and c.label == "exploratory" for c in comparisons)


def test_a_comparison_is_withheld_before_unblinding(harness: Harness) -> None:
    trials, _ = planned(harness)
    for trial in trials:
        harness.review(label_of(harness, trial))
    [first, *_] = comparison_eligibility(harness.store, harness.experiment)
    assert not first.may_report and first.reasons == [
        "unblinding is not recorded: initial verdicts are incomplete or the mapping is still held"
    ]


@pytest.mark.parametrize(
    ("order", "trial_options", "expected"),
    [
        (2, {"deliveries": False}, "initial bytes: no initial delivery is logged"),
        (1, {"deliveries": False}, "mediated delivered bytes: no delivery log"),
        (2, {"wall_clock": False}, "elapsed time: no wall_clock_seconds measurement with a value"),
        (2, {"state": TrialState.FAILED, "output": False}, "the patch: no output was captured"),
    ],
)
def test_a_comparison_is_withheld_for_each_missing_observation(
    harness: Harness, order: int, trial_options: dict[str, Any], expected: str
) -> None:
    trials = [harness.trial(o, **trial_options) if o == order else harness.trial(o) for o in (1, 2, 3)]
    for trial in trials:
        if harness.store.output(harness.experiment, trial) is not None:
            harness.prepare(trial)
        else:
            harness.evaluation.record_interventions(trial, reported_by="operator", interventions=[])
    harness.evaluation.create_plan(audit_size=1, audit_seed=7, created_by="operator")
    for trial in trials:
        label = harness.evaluation.label_for(trial)
        if label is not None:
            harness.review(label)
    harness.evaluation.unblind(unblinded_by="maintainer", authority="analysis plan")
    arm = harness.arms[order]
    reasons = [r for c in comparison_eligibility(harness.store, harness.experiment) for r in c.reasons]
    assert f"trial {trials[order - 1]} (arm {arm}) lacks {expected}" in reasons


def test_a_comparison_is_withheld_without_check_results_or_an_interventions_report(harness: Harness) -> None:
    trials = [harness.trial(o) for o in (1, 2, 3)]
    harness.evaluation.create_plan(audit_size=1, audit_seed=7, created_by="operator")
    reasons = comparison_eligibility(harness.store, harness.experiment)[0].reasons
    assert f"trial {trials[1]} (arm A) lacks check results: none recorded" in reasons
    assert f"trial {trials[1]} (arm A) lacks interventions: no report recorded" in reasons


def test_a_comparison_is_withheld_when_an_arm_has_no_evaluated_outcome(harness: Harness) -> None:
    harness.trial(1)
    harness.trial(2)
    harness.trial(3, TrialState.CANCELLED)
    reasons = comparison_eligibility(harness.store, harness.experiment)[1].reasons
    assert "arm C (rule_based) has no evaluated outcome" in reasons


@pytest.mark.parametrize(
    ("update", "expected"),
    [
        ({"margins": None}, "the failure-ratio margin is missing from the definition"),
        ({"margins": None}, "the absolute-ceiling margin is missing from the definition"),
        ({"decision_rule": ""}, "the decision rule is missing from the definition"),
    ],
)
def test_a_comparison_is_withheld_when_a_margin_or_the_decision_rule_is_missing(
    harness: Harness, update: dict[str, Any], expected: str
) -> None:
    definition = harness.store.definition(harness.experiment).definition
    criteria = definition.quality_criteria.model_copy(update=update)
    assert expected in _definition_reasons(definition.model_copy(update={"quality_criteria": criteria}))
    assert _definition_reasons(definition) == []


# The trace (AC7)


def test_a_complete_trial_traces_from_definition_to_outcome_without_gaps(harness: Harness) -> None:
    trials = finished(harness)
    trace = trace_trial(harness.store, harness.experiment, trials[1])
    assert trace.definition_sha256 == harness.store.manifest(harness.experiment).definition_sha256
    assert (trace.arm, trace.task, trace.allocation_order) == ("A", "testbed-14", 2)
    assert trace.states == ["planned", "running", "completed"]
    assert trace.checks == ["unit tests: pass (exit 0)"] and trace.interventions == []
    assert trace.packets == ["blinded"] and trace.verdicts[0].startswith("blinded:")
    assert trace.outcome.full_pass == "pass" and trace.unblinded
    assert trace.gaps == []


def test_a_trace_states_every_gap(harness: Harness) -> None:
    trial = harness.trial(2, wall_clock=False)
    gaps = trace_trial(harness.store, harness.experiment, trial).gaps
    assert "elapsed time: no wall_clock_seconds measurement with a value" in gaps
    assert "check results: none recorded" in gaps
    assert "interventions: no report recorded" in gaps
    assert "no evaluation plan is recorded" in gaps and "unblinding is not recorded" in gaps
    harness.prepare(trial)
    harness.evaluation.create_plan(audit_size=1, audit_seed=7, created_by="operator")
    gaps = trace_trial(harness.store, harness.experiment, trial).gaps
    assert "the blinded packet is not built" in gaps and "no initial blinded verdict" in gaps
    assert "selected for audit, but not yet audited" in gaps


# Agent-free re-evaluation (AC6)


def test_evaluating_stored_evidence_starts_no_process(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("evaluation tried to start a process")

    for name in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, name, refuse)
    for name in ("fork", "execv", "execve", "posix_spawn", "system"):
        monkeypatch.setattr(os, name, refuse)
    trials = finished(harness)
    for _ in range(2):  # re-evaluation gives the same answers
        assert [o.full_pass for o in trial_outcomes(harness.store, harness.experiment)] == ["pass", "pass", "pass"]
        assert all(c.may_report for c in comparison_eligibility(harness.store, harness.experiment))
        summarize(harness.store, harness.experiment)
        trace_trial(harness.store, harness.experiment, trials[0])


def test_the_evaluation_modules_load_no_runner_launcher_or_adapter() -> None:
    code = (
        "import sys, thingamajig.evaluation, thingamajig.outcomes, thingamajig.blinding\n"
        "bad = [m for m in ('thingamajig.runner', 'thingamajig.isolation', 'thingamajig.claude_code',"
        " 'thingamajig.adapter', 'thingamajig.agent_launcher', 'thingamajig.mcp_relay') if m in sys.modules]\n"
        "print(','.join(bad))"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == ""


# A pending trigger masks only its own dimensions (PR #48 review)


@pytest.mark.parametrize(
    ("verdicts", "audit", "full_pass", "gates"),
    [
        ({FC: "pass", TD: "unknown", SI: "pass"}, None, "pass", {FC: "pass", SI: "pass"}),
        ({FC: "fail", TD: "unknown", SI: "pass"}, None, "fail", {FC: "fail", SI: "pass"}),
        (ALL_PASS, {**ALL_PASS, TD: "fail"}, "pass", {FC: "pass", SI: "pass"}),
        ({FC: "pass", TD: "pass", SI: "unknown"}, None, "unknown", {FC: "pass", SI: "unknown"}),
        (ALL_PASS, {**ALL_PASS, SI: "fail"}, "unknown", {FC: "pass", SI: "unknown"}),
    ],
)
def test_a_pending_trigger_makes_only_its_own_dimensions_unknown(
    harness: Harness,
    verdicts: dict[Dimension, str],
    audit: dict[Dimension, str] | None,
    full_pass: str,
    gates: dict[Dimension, str],
) -> None:
    trial = harness.trial(1)
    harness.prepare(trial)
    harness.evaluation.create_plan(audit_size=1, audit_seed=7, created_by="operator")
    label = label_of(harness, trial)
    harness.review(label, verdicts)  # type: ignore[arg-type]
    if audit is not None:
        harness.evaluation.record_audit(label, auditor="auditor", verdicts=audit, rationale="r")  # type: ignore[arg-type]
    outcome = outcome_of(harness, trial)
    assert harness.evaluation.pending_triggers(label, "blinded")
    assert outcome.full_pass == full_pass and outcome.gates == gates


def test_a_disposition_on_another_dimension_never_clears_a_gate_contradiction(harness: Harness) -> None:
    trial = harness.trial(1)
    harness.prepare(trial, outcome="fail")
    harness.evaluation.create_plan(audit_size=1, audit_seed=7, created_by="operator")
    label = label_of(harness, trial)
    harness.review(label, {FC: "pass", TD: "unknown", SI: "pass"})
    harness.evaluation.record_adjudication(label, "blinded", adjudicator="m", dispositions={TD: "pass"}, rationale="r", evidence=["e"])
    outcome = outcome_of(harness, trial)
    assert outcome.full_pass == "unknown" and outcome.gates[FC] == "unknown" and outcome.reported[TD] == "pass"
    arm = next(g for g in summarize(harness.store, harness.experiment).arms if g.arm == "B")
    assert arm.full_pass["unknown"] == 1 and arm.full_pass["pass"] == 0
