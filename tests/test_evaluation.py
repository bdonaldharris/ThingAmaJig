"""Evaluation records (#42): plan, check results, packets, verdicts, audit, adjudication and unblinding."""

import hashlib
import itertools
import json
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from conftest import DefinitionFiles

from thingamajig.definition import Dimension
from thingamajig.evaluation import (
    Evaluation,
    EvaluationError,
    EvaluationPlan,
    EvaluatorRef,
    Observed,
    RedactionInput,
    Reviewer,
    Verdict,
)
from thingamajig.evidence import EvidenceClass, EvidenceStore, EvidenceStoreError, OutputRecord, TrialState

FC, TD, SI, ER = (
    Dimension.FUNCTIONAL_CORRECTNESS,
    Dimension.TESTS_AND_DOCUMENTATION,
    Dimension.SCOPE_AND_ISOLATION,
    Dimension.EVIDENCE_AND_ROLE_BOUNDARIES,
)
CHECKS = EvaluatorRef(role="checks", name="check-runner", version="1")
REVIEWER_EVALUATOR = {"role": "reviewer", "name": "review-agent", "version": "2"}
REVIEWER = Reviewer(
    evaluator=EvaluatorRef(**REVIEWER_EVALUATOR),
    identity="review-session-1",
    model="model-y",
    model_version="2026-01",
    instructions_sha256="c" * 64,
    access="the packet files only",
    dependencies="none on the implementer setup",
)
PATCH = b"diff --git a/app.py b/app.py\n+print('hello')\n"
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
ALL_PASS: dict[Dimension, Verdict] = {FC: "pass", TD: "pass", SI: "pass"}


class Harness:
    """A recorded experiment whose trials are written directly, without running anything."""

    def __init__(self, root: Path, files: DefinitionFiles, data: dict[str, Any] | None = None) -> None:
        data = data or files.data()
        data["evaluators"].append(dict(REVIEWER_EVALUATOR))
        self.store = EvidenceStore.create(root / "store")
        self.experiment = self.store.record_experiment(files.write(data)).experiment_id
        numbers = itertools.count(1)
        self.evaluation = Evaluation(self.store, self.experiment, new_label=lambda: f"pkt-{next(numbers):08x}")
        definition = self.store.definition(self.experiment).definition
        self.check_suite = definition.tasks[0].check_suite.sha256
        self.limits = {task.id: 600 for task in definition.tasks}
        self.arms = {slot.order: slot.arm for slot in definition.assignment.allocation}

    def trial(
        self,
        order: int,
        state: TrialState = TrialState.COMPLETED,
        *,
        output: bool = True,
        deliveries: bool = True,
        wall_clock: bool = True,
        patch: bytes = PATCH,
        replaces: uuid.UUID | None = None,
        snapshot: bytes | None = None,
    ) -> uuid.UUID:
        store, experiment = self.store, self.experiment
        trial_id = store.create_trial(experiment, order, replaces=replaces).trial_id
        if state is TrialState.PLANNED:
            return trial_id
        store.transition(experiment, trial_id, TrialState.RUNNING)
        if deliveries:
            store.record_delivery(experiment, trial_id, kind="delivery", trigger="initial", material="m", sha256="a" * 64, bytes=40)
            if self.arms[order] != "A":
                store.record_delivery(experiment, trial_id, kind="delivery", trigger="agent_request", request=1, material="plan", sha256="b" * 64, bytes=20)
        if wall_clock:
            store.record_measurement(
                experiment, trial_id, name="wall_clock_seconds", evidence_class=EvidenceClass.DIRECT_OBSERVATION, value=12.5, unit="s", source="test clock"
            )
        if output:
            snapshot = snapshot if snapshot is not None else b"workspace tar " + trial_id.bytes
            store.record_output(
                OutputRecord(
                    schema_version=1,
                    trial_id=trial_id,
                    evidence_class=EvidenceClass.DIRECT_OBSERVATION,
                    source="test",
                    baseline_fixture_sha256="d" * 64,
                    snapshot_sha256=hashlib.sha256(snapshot).hexdigest(),
                    snapshot_bytes=len(snapshot),
                    patch_sha256=hashlib.sha256(patch).hexdigest(),
                    patch_bytes=len(patch),
                    added=[],
                    modified=["app.py"],
                    deleted=[],
                    captured_at=NOW,
                ),
                experiment_id=experiment,
                snapshot=snapshot,
                patch=patch,
            )
        store.append_transcript(experiment, trial_id, b'{"tool": "get_module", "id": "plan"}')
        store.transition(experiment, trial_id, state)
        return trial_id

    def plan(self, audit_size: int = 1) -> EvaluationPlan:
        """The write-once evaluation plan, with a check time limit for every task (R49-2)."""
        return self.evaluation.create_plan(audit_size=audit_size, audit_seed=7, check_time_limits=self.limits, created_by="operator")

    def check(self, trial_id: uuid.UUID, outcome: str = "pass", name: str = "unit tests") -> None:
        self.evaluation.record_check(trial_id, **check_fields(self.check_suite, outcome, name))

    def prepare(self, trial_id: uuid.UUID, outcome: str = "pass") -> None:
        """Checks and an interventions report: the evidence a reviewed trial needs."""
        self.check(trial_id, outcome)
        self.prepare_interventions(trial_id)

    def prepare_interventions(self, trial_id: uuid.UUID) -> None:
        self.evaluation.record_interventions(trial_id, reported_by="operator", interventions=[])

    def review(self, label: str, verdicts: Mapping[Dimension, Verdict] | None = None) -> None:
        self.evaluation.build_packet(label, "blinded")
        self.evaluation.record_verdict(label, "blinded", reviewer=REVIEWER, verdicts=verdicts or ALL_PASS, rationale="judged", raw_output=b"raw")


def check_fields(check_suite: str, outcome: str = "pass", name: str = "unit tests") -> dict[str, Any]:
    """A check result's fields, as a check runner reports them."""
    return {
        "check": name,
        "command": ["/bin/sh", "check-suite"],
        "check_suite_sha256": check_suite,
        "engine_observed": {"python_version": Observed(value="3.12.1"), "shell_version": Observed(unavailable="the shell reports no version")},
        "elapsed_seconds": 1.5,
        "timed_out": False,
        "exit_status": {"pass": 0, "fail": 1, "error": None}[outcome],
        "outcome": outcome,
        "error": "the suite could not be started" if outcome == "error" else None,
        "output": f"{name}: {outcome}\n".encode(),
        "evaluator": CHECKS,
        "isolation_limits": ["Network access is not technically restricted under I-2."],
        "started_at": NOW,
        "finished_at": NOW,
    }


@pytest.fixture
def harness(tmp_path: Path, definition_files: DefinitionFiles) -> Harness:
    return Harness(tmp_path, definition_files)


def planned(harness: Harness, audit_size: int = 1) -> tuple[list[uuid.UUID], list[str]]:
    """Three completed, prepared trials (B, A, C) and a plan labelling them."""
    trials = [harness.trial(order) for order in (1, 2, 3)]
    labels = harness.plan(audit_size).labels
    for trial_id in trials:
        harness.prepare(trial_id)
    return trials, labels


def label_of(harness: Harness, trial_id: uuid.UUID) -> str:
    label = harness.evaluation.label_for(trial_id)
    assert label is not None
    return label


# The plan (R42-4)


def test_plan_labels_completed_trials_and_states_why_others_have_no_packet(harness: Harness) -> None:
    completed = harness.trial(1)
    failed = harness.trial(2, TrialState.FAILED)
    cancelled = harness.trial(3, TrialState.CANCELLED)
    plan = harness.plan()
    assert len(plan.labels) == 1
    assert harness.evaluation.label_for(completed) == plan.labels[0]
    reasons = {e.trial_id: e.reason for e in plan.excluded}
    assert "#29 D8" in reasons[failed] and "quality failure" in reasons[failed]
    assert "cancelled" in reasons[cancelled]
    assert plan.audit_sample == plan.labels


def test_plan_holds_the_mapping_apart_and_fixes_the_audit_sample_by_seed(harness: Harness) -> None:
    trials, labels = planned(harness, audit_size=2)
    raw = (harness.evaluation.root / "plan.json").read_text()
    assert not any(str(t) in raw for t in trials)
    mapping = json.loads((harness.evaluation.root / "blinding" / "mapping.json").read_text())
    assert sorted(mapping["trials"]) == labels
    plan = harness.evaluation.plan()
    import random

    assert plan.audit_sample == sorted(random.Random(7).sample(labels, 2))


def test_plan_is_refused_while_a_trial_runs_twice_or_with_a_bad_audit_size(harness: Harness) -> None:
    trial = harness.store.create_trial(harness.experiment, 1).trial_id
    harness.store.transition(harness.experiment, trial, TrialState.RUNNING)
    with pytest.raises(EvaluationError, match="still running"):
        harness.plan()
    harness.store.transition(harness.experiment, trial, TrialState.CANCELLED)
    with pytest.raises(EvaluationError, match="no completed trial"):
        harness.plan()
    harness.trial(2)
    with pytest.raises(EvaluationError, match="audit size"):
        harness.plan(2)
    harness.plan()
    with pytest.raises(EvaluationError, match="already recorded"):
        harness.plan()


# Deterministic checks are stored apart from reviewer judgments (AC1)


def test_check_results_and_reviewer_verdicts_are_stored_apart_each_attributed(harness: Harness) -> None:
    trials, _ = planned(harness)
    trial = trials[0]
    harness.review(label_of(harness, trial))
    ev = harness.evaluation
    [check] = ev.checks(trial)
    assert check.evidence_class is EvidenceClass.DIRECT_OBSERVATION
    assert check.evaluator == CHECKS and check.command == ["/bin/sh", "check-suite"]
    assert check.engine_observed["python_version"] == Observed(value="3.12.1") and check.time_limit_seconds == 600
    assert ev.blob(check.output_sha256) == b"unit tests: pass\n"
    [verdict] = ev.verdicts()
    assert verdict.evidence_class is EvidenceClass.ASSERTION
    assert verdict.reviewer == REVIEWER
    assert (ev.root / "checks" / f"{trial}.jsonl").exists() and (ev.root / "verdicts.jsonl").exists()
    assert "verdict" not in (ev.root / "checks" / f"{trial}.jsonl").read_text()


def test_a_check_is_refused_without_output_attribution_or_the_frozen_suite(harness: Harness) -> None:
    no_output = harness.trial(1, output=False)
    trial = harness.trial(2)
    with pytest.raises(EvaluationError, match="no evaluation plan"):
        harness.check(trial)
    harness.plan()
    with pytest.raises(EvaluationError, match="no captured output"):
        harness.check(no_output)
    record = harness.evaluation.record_check
    with pytest.raises(EvaluationError, match="not declared"):
        record(trial, **{**check_fields(harness.check_suite), "evaluator": EvaluatorRef(role="checks", name="other", version="1")})
    with pytest.raises(EvaluationError, match="frozen check suite"):
        record(trial, **check_fields("e" * 64))
    with pytest.raises(EvaluationError, match="exits 0"):
        record(trial, **{**check_fields(harness.check_suite), "exit_status": 3})
    with pytest.raises(EvaluationError, match="only an error"):
        record(trial, **{**check_fields(harness.check_suite), "error": "late"})
    with pytest.raises(EvaluationError, match="time limit"):
        record(trial, **{**check_fields(harness.check_suite, "fail"), "timed_out": True})
    assert harness.evaluation.checks(trial) == []
    assert not (harness.evaluation.root / "blobs").exists()


def test_a_check_after_the_packet_is_built_is_refused(harness: Harness) -> None:
    trials, _ = planned(harness)
    harness.evaluation.build_packet(label_of(harness, trials[0]), "blinded")
    with pytest.raises(EvaluationError, match="already built"):
        harness.check(trials[0], name="late")


# Packets and blinding (AC2; R42-6)


def test_the_blinded_packet_names_no_trial_or_arm_and_holds_the_review_evidence(harness: Harness) -> None:
    trials, _ = planned(harness)
    label = label_of(harness, trials[0])
    packet = harness.evaluation.build_packet(label, "blinded")
    files = harness.evaluation.packet_files(label, "blinded")
    assert set(files) == {"task.md", "acceptance_criteria.md", "patch.diff", "checks.json", "check-1.out"}
    assert files["patch.diff"] == PATCH
    assert json.loads(files["checks.json"])[0]["outcome"] == "pass"
    record = (harness.evaluation.root / "packets" / label / "blinded.json").read_text()
    assert str(trials[0]) not in record and '"arm"' not in record
    assert not any(str(trials[0]).encode() in content for content in files.values())
    assert packet.rubric_sha256 == harness.store.definition(harness.experiment).definition.tasks[0].rubric.sha256
    with pytest.raises(EvaluationError, match="already built"):
        harness.evaluation.build_packet(label, "blinded")


def test_a_packet_needs_check_results(harness: Harness) -> None:
    trial = harness.trial(1)
    harness.plan()
    with pytest.raises(EvaluationError, match="no check results"):
        harness.evaluation.build_packet(label_of(harness, trial), "blinded")


def test_cues_are_detected_and_a_manual_redaction_is_recorded_with_the_original(harness: Harness) -> None:
    trial = harness.trial(1, patch=b"+# loaded the plan module via get_module\n")
    harness.plan()
    harness.prepare(trial)
    label = label_of(harness, trial)
    preview = harness.evaluation.preview_packet(label, "blinded")
    found = {(f.file, f.cue) for f in preview.cue_findings}
    assert ("patch.diff", "plan") in found and ("patch.diff", "get_module") in found
    assert not (harness.evaluation.root / "packets").exists()
    packet = harness.evaluation.build_packet(
        label, "blinded", redactions={"patch.diff": RedactionInput(b"+# loaded the [redacted] module\n", "operator", "module name")}
    )
    [redaction] = packet.redactions
    assert harness.evaluation.blob(redaction.original_sha256) == b"+# loaded the plan module via get_module\n"
    assert harness.evaluation.packet_files(label, "blinded")["patch.diff"] == b"+# loaded the [redacted] module\n"
    assert not any(f.file == "patch.diff" for f in packet.cue_findings)


def test_remaining_leakage_is_kept_with_the_verdict_and_the_evidence_role_pass_is_partial(harness: Harness) -> None:
    trial = harness.trial(1, patch=b"+# used get_module\n")
    harness.plan()
    harness.prepare(trial)
    label = label_of(harness, trial)
    harness.review(label)
    verdict = harness.evaluation.verdict(label, "blinded")
    assert verdict is not None and verdict.blinding == "blinded"
    assert any("get_module" in limit for limit in verdict.blinding_limits)
    assert verdict.rubric_sha256 and harness.evaluation.blob(verdict.raw_output_sha256) == b"raw"
    harness.evaluation.build_packet(label, "evidence_role")
    assert "transcript.jsonl" in harness.evaluation.packet_files(label, "evidence_role")
    role = harness.evaluation.record_verdict(label, "evidence_role", reviewer=REVIEWER, verdicts={ER: "pass"}, rationale="r", raw_output=b"r")
    assert role.blinding == "partial" and "partially unblinded" in role.blinding_limits[0]


def test_a_verdict_needs_its_packet_every_pass_dimension_and_is_recorded_once(harness: Harness) -> None:
    _, labels = planned(harness)
    ev = harness.evaluation
    with pytest.raises(EvaluationError, match="not built"):
        ev.record_verdict(labels[0], "blinded", reviewer=REVIEWER, verdicts=ALL_PASS, rationale="r", raw_output=b"r")
    ev.build_packet(labels[0], "blinded")
    with pytest.raises(EvaluationError, match="missing for"):
        ev.record_verdict(labels[0], "blinded", reviewer=REVIEWER, verdicts={FC: "pass"}, rationale="r", raw_output=b"r")
    with pytest.raises(EvaluationError, match="does not judge"):
        ev.record_verdict(labels[0], "blinded", reviewer=REVIEWER, verdicts={**ALL_PASS, ER: "pass"}, rationale="r", raw_output=b"r")
    undeclared = REVIEWER.model_copy(update={"evaluator": EvaluatorRef(role="reviewer", name="x", version="1")})
    with pytest.raises(EvaluationError, match="not declared"):
        ev.record_verdict(labels[0], "blinded", reviewer=undeclared, verdicts=ALL_PASS, rationale="r", raw_output=b"r")
    ev.record_verdict(labels[0], "blinded", reviewer=REVIEWER, verdicts=ALL_PASS, rationale="r", raw_output=b"r")
    with pytest.raises(EvaluationError, match="already recorded"):
        ev.record_verdict(labels[0], "blinded", reviewer=REVIEWER, verdicts=ALL_PASS, rationale="r", raw_output=b"r")


def test_unblinding_waits_for_every_initial_verdict(harness: Harness) -> None:
    _, labels = planned(harness)
    ev = harness.evaluation
    with pytest.raises(EvaluationError, match="only after unblinding"):
        ev.revealed_mapping()
    for label in labels[:-1]:
        harness.review(label)
    with pytest.raises(EvaluationError, match=f"missing: {labels[-1]}"):
        ev.unblind(unblinded_by="maintainer", authority="analysis plan")
    harness.review(labels[-1])
    record = ev.unblind(unblinded_by="maintainer", authority="analysis plan")
    assert record.labels == 3
    assert sorted(ev.revealed_mapping()) == labels
    with pytest.raises(EvaluationError, match="already recorded"):
        ev.unblind(unblinded_by="maintainer", authority="analysis plan")


# Audit and adjudication (R42-5)


def test_audit_is_limited_to_the_preselected_sample_and_a_disagreement_triggers_adjudication(harness: Harness) -> None:
    _, labels = planned(harness)
    ev = harness.evaluation
    sampled = ev.plan().audit_sample[0]
    other = next(label for label in labels if label != sampled)
    harness.review(sampled)
    with pytest.raises(EvaluationError, match="not in the pre-selected audit sample"):
        ev.record_audit(other, auditor="auditor", verdicts=ALL_PASS, rationale="r")
    ev.record_audit(sampled, auditor="auditor", verdicts={**ALL_PASS, TD: "fail"}, rationale="missed a boundary test")
    assert ev.adjudication_triggers(sampled, "blinded") == ["audit disagreement: tests_and_documentation"]
    with pytest.raises(EvaluationError, match="already audited"):
        ev.record_audit(sampled, auditor="auditor", verdicts=ALL_PASS, rationale="r")


def test_a_passing_verdict_against_a_failing_check_and_an_unknown_verdict_trigger_adjudication(harness: Harness) -> None:
    trials = [harness.trial(order) for order in (1, 2)]
    harness.plan()
    harness.prepare(trials[0], outcome="fail")
    harness.prepare(trials[1])
    contradicted, unknown = (label_of(harness, t) for t in trials)
    harness.review(contradicted)
    harness.review(unknown, {FC: "pass", TD: "pass", SI: "unknown"})
    assert harness.evaluation.adjudication_triggers(contradicted, "blinded") == [
        "check contradiction: the reviewer passed functional_correctness, but check 'unit tests' failed"
    ]
    assert harness.evaluation.adjudication_triggers(unknown, "blinded") == ["unknown verdict: scope_and_isolation"]


def test_adjudication_resolves_triggers_without_changing_any_earlier_record(harness: Harness) -> None:
    trial = harness.trial(1)
    harness.plan()
    harness.prepare(trial, outcome="fail")
    label = label_of(harness, trial)
    harness.review(label)
    ev = harness.evaluation
    checks_before = (ev.root / "checks" / f"{trial}.jsonl").read_bytes()
    verdicts_before = (ev.root / "verdicts.jsonl").read_bytes()
    record = ev.record_adjudication(
        label, "blinded", adjudicator="maintainer", dispositions={FC: "fail"}, rationale="the failing check applies", evidence=["check-1.out"]
    )
    assert record.resolves == ev.adjudication_triggers(label, "blinded") and record.blinding == "blinded"
    assert ev.pending_triggers(label, "blinded") == []
    assert (ev.root / "checks" / f"{trial}.jsonl").read_bytes() == checks_before
    assert (ev.root / "verdicts.jsonl").read_bytes() == verdicts_before
    assert ev.final_verdicts(label, "blinded") == {FC: "fail", TD: "pass", SI: "pass"}
    with pytest.raises(EvaluationError, match="no pending adjudication trigger"):
        ev.record_adjudication(label, "blinded", adjudicator="maintainer", dispositions={FC: "fail"}, rationale="r", evidence=["e"])


def test_adjudication_needs_a_trigger_and_evidence_and_may_leave_an_outcome_unknown(harness: Harness) -> None:
    _, labels = planned(harness)
    ev = harness.evaluation
    harness.review(labels[0])
    with pytest.raises(EvaluationError, match="no pending adjudication trigger"):
        ev.record_adjudication(labels[0], "blinded", adjudicator="m", dispositions={FC: "pass"}, rationale="r", evidence=["e"])
    harness.review(labels[1], {FC: "unknown", TD: "pass", SI: "pass"})
    with pytest.raises(EvaluationError, match="Adjudication"):
        ev.record_adjudication(labels[1], "blinded", adjudicator="m", dispositions={FC: "pass"}, rationale="r", evidence=[])
    ev.record_adjudication(labels[1], "blinded", adjudicator="m", dispositions={FC: "unknown"}, rationale="insufficient evidence", evidence=["patch.diff"])
    assert ev.final_verdicts(labels[1], "blinded") == {FC: "unknown", TD: "pass", SI: "pass"}


def test_an_adjudication_after_unblinding_is_labelled_unblinded(harness: Harness) -> None:
    _, labels = planned(harness)
    for label in labels:
        harness.review(label, {FC: "pass", TD: "unknown", SI: "pass"})
    harness.evaluation.unblind(unblinded_by="maintainer", authority="analysis plan")
    record = harness.evaluation.record_adjudication(
        labels[0], "blinded", adjudicator="m", dispositions={TD: "fail"}, rationale="r", evidence=["e"], leakage=["arm known"]
    )
    assert record.blinding == "unblinded" and record.leakage == ["arm known"]


# Integrity


def test_interventions_are_reported_once(harness: Harness) -> None:
    trial = harness.trial(1)
    report = harness.evaluation.record_interventions(trial, reported_by="operator", interventions=["paused the host"])
    assert report.evidence_class is EvidenceClass.ASSERTION and harness.evaluation.interventions(trial) == report
    with pytest.raises(EvaluationError, match="already reported"):
        harness.evaluation.record_interventions(trial, reported_by="operator", interventions=[])


def test_a_tampered_packet_file_or_mapping_is_detected(harness: Harness) -> None:
    trials, labels = planned(harness)
    harness.evaluation.build_packet(labels[0], "blinded")
    packet = harness.evaluation.packet(labels[0], "blinded")
    assert packet is not None
    blob = harness.evaluation.root / "blobs" / packet.files[0].sha256
    blob.chmod(0o600)
    blob.write_bytes(b"tampered")
    with pytest.raises(EvidenceStoreError, match="does not match its digest"):
        harness.evaluation.packet_files(labels[0], "blinded")
    mapping = harness.evaluation.root / "blinding" / "mapping.json"
    data = json.loads(mapping.read_text())
    data["trials"].pop(labels[1])
    mapping.chmod(0o600)
    mapping.write_text(json.dumps(data))
    with pytest.raises(EvidenceStoreError, match="does not match the evaluation plan"):
        harness.evaluation.label_for(trials[0])


def test_evaluation_records_are_write_once(harness: Harness) -> None:
    planned(harness)
    path = harness.evaluation.root / "plan.json"
    with pytest.raises(EvidenceStoreError, match="refusing to overwrite"):
        harness.store.write_record(path, harness.evaluation.plan())


# Triggers concern dimensions (PR #48 review: an adjudication resolves only what it disposes of)


def test_an_audit_disagreement_gives_one_trigger_for_each_dimension_that_differs(harness: Harness) -> None:
    planned(harness)
    sampled = harness.evaluation.plan().audit_sample[0]
    harness.review(sampled)
    harness.evaluation.record_audit(sampled, auditor="auditor", verdicts={FC: "pass", TD: "fail", SI: "unknown"}, rationale="r")
    assert harness.evaluation.adjudication_triggers(sampled, "blinded") == [
        "audit disagreement: scope_and_isolation",
        "audit disagreement: tests_and_documentation",
    ]
    assert harness.evaluation.pending_dimensions(sampled, "blinded") == {SI, TD}


def test_an_adjudication_resolves_only_the_triggers_its_dispositions_concern(harness: Harness) -> None:
    trial = harness.trial(1)
    harness.plan()
    harness.prepare(trial, outcome="fail")
    label = label_of(harness, trial)
    harness.review(label, {FC: "pass", TD: "unknown", SI: "pass"})
    ev = harness.evaluation
    contradiction = "check contradiction: the reviewer passed functional_correctness, but check 'unit tests' failed"
    assert ev.pending_triggers(label, "blinded") == [contradiction, "unknown verdict: tests_and_documentation"]
    record = ev.record_adjudication(label, "blinded", adjudicator="m", dispositions={TD: "pass"}, rationale="r", evidence=["e"])
    assert record.resolves == ["unknown verdict: tests_and_documentation"]
    assert ev.pending_triggers(label, "blinded") == [contradiction]
    assert ev.pending_dimensions(label, "blinded") == {FC}
    ev.record_adjudication(label, "blinded", adjudicator="m", dispositions={FC: "fail"}, rationale="the check applies", evidence=["check-1.out"])
    assert ev.pending_triggers(label, "blinded") == []
    assert ev.final_verdicts(label, "blinded") == {FC: "fail", TD: "pass", SI: "pass"}


def test_a_disposition_for_a_dimension_without_a_pending_trigger_is_refused(harness: Harness) -> None:
    trial = harness.trial(1)
    harness.plan()
    harness.prepare(trial, outcome="fail")
    label = label_of(harness, trial)
    harness.review(label)
    ev = harness.evaluation
    with pytest.raises(EvaluationError, match="no pending adjudication trigger concerns: tests_and_documentation"):
        ev.record_adjudication(label, "blinded", adjudicator="m", dispositions={TD: "pass"}, rationale="r", evidence=["e"])
    with pytest.raises(EvaluationError, match="concerns: scope_and_isolation"):
        ev.record_adjudication(label, "blinded", adjudicator="m", dispositions={FC: "fail", SI: "pass"}, rationale="r", evidence=["e"])
    assert ev.adjudications() == []
    assert ev.pending_dimensions(label, "blinded") == {FC}
