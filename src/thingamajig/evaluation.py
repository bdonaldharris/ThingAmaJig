"""Evaluation records for the reference flow (#42; #29 items 6 and 8, C6, C7).

Everything here reads and writes the evidence store only. It never launches, invokes
or contacts an agent, a reviewer or a check runner: evaluating stored evidence, or
re-evaluating it, is agent-free (#42 AC6). Check results arrive from a check runner,
such as ``thingamajig.checks`` (R42-2; #49); reviewer verdicts, audit findings and
adjudications are entered by people.

Layout, under ``experiments/<experiment_id>/evaluation/``::

    plan.json                     the evaluation plan: labels, exclusions, audit sample (R42-4), check time limits (R49-2)
    blinding/mapping.json         label -> trial, held apart from the packets
    checks/<trial_id>.jsonl       deterministic check results: direct observations (#29 C6)
    interventions/<trial_id>.json reported interventions: a human report
    packets/<label>/<pass>.json   a review packet: its files, cue findings and redactions (R42-6)
    verdicts.jsonl                reviewer verdicts: assertions (#29 D9)
    audit.jsonl                   human audit findings on the pre-selected sample
    adjudications.jsonl           human adjudications (R42-5)
    unblinding.json               written only after every initial verdict
    blobs/<sha256>                packet files, check output and reviewer output

Records are written once or appended; nothing is replaced. A later record never
alters an earlier one: an adjudication adds a disposition, and every original check
result, verdict and audit finding stays as recorded (R42-5).

Blinding protects the reviewer, who sees only a packet. The store, including the
mapping, stays readable by the operator; that limit is documented, not removed.
"""

from __future__ import annotations

import hashlib
import json
import random
import secrets
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from thingamajig.blinding import CueFinding, find_cues, known_cues
from thingamajig.definition import SCHEMA_VERSION, Dimension, ExperimentDefinition, Task
from thingamajig.evidence import EvidenceClass, EvidenceStore, EvidenceStoreError, TrialRecord, TrialState

__all__ = [
    "PASS_DIMENSIONS",
    "SUITE_REPORTED",
    "Adjudication",
    "AuditFinding",
    "CheckAdmission",
    "CheckResult",
    "Evaluation",
    "EvaluationError",
    "EvaluationPlan",
    "EvaluatorRef",
    "Exclusion",
    "InterventionReport",
    "Observed",
    "Packet",
    "PacketPreview",
    "PassKind",
    "RedactionInput",
    "Reviewer",
    "ReviewerVerdict",
    "Unblinding",
    "Verdict",
]

Text = Annotated[str, StringConstraints(min_length=1)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Label = Annotated[str, StringConstraints(pattern=r"^pkt-[0-9a-f]{8}$")]
FileName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")]
Verdict = Literal["pass", "fail", "unknown"]
PassKind = Literal["blinded", "evidence_role"]
LabelFactory = Callable[[], str]

# The blinded pass judges every dimension but evidence and role boundaries, which a
# separately labelled, partially unblinded pass judges from the transcript (#29 D9).
PASS_DIMENSIONS: dict[PassKind, frozenset[Dimension]] = {
    "blinded": frozenset(
        {Dimension.FUNCTIONAL_CORRECTNESS, Dimension.TESTS_AND_DOCUMENTATION, Dimension.SCOPE_AND_ISOLATION}
    ),
    "evidence_role": frozenset({Dimension.EVIDENCE_AND_ROLE_BOUNDARIES}),
}


class EvaluationError(Exception):
    """An evaluation step was refused: out of order, inconsistent with the record, or unattributed."""


class _Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, allow_inf_nan=False)


class _Logged(_Record):
    seq: Annotated[int, Field(ge=1)]
    recorded_at: AwareDatetime


class EvaluatorRef(_Record):
    """An evaluator the experiment definition declares: its role, name and version."""

    role: Text
    name: Text
    version: Text


class Exclusion(_Record):
    """A trial with no review packet, and why (#29 D8)."""

    trial_id: uuid.UUID
    state: TrialState
    reason: Text


class EvaluationPlan(_Record):
    """Fixed before any verdict: which trials are reviewed under which labels, and the audit sample (R42-4)."""

    schema_version: Literal[1]
    experiment_id: Text
    definition_sha256: Sha256
    stage: Literal["A", "B"]
    labels: list[Label]
    excluded: list[Exclusion]
    audit_size: Annotated[int, Field(ge=1)]
    audit_seed: int
    audit_sample: list[Label]
    check_time_limits: dict[Text, Annotated[int, Field(ge=1)]]
    created_by: Text
    created_at: AwareDatetime

    @model_validator(mode="after")
    def _sample_is_planned(self) -> EvaluationPlan:
        if len(set(self.labels)) != len(self.labels):
            raise ValueError("labels must be unique")
        if len(self.audit_sample) != self.audit_size or not set(self.audit_sample) <= set(self.labels):
            raise ValueError("the audit sample must be audit_size planned labels")
        return self


class LabelMapping(_Record):
    """Label to trial. Held apart from the packets, and never part of one."""

    schema_version: Literal[1]
    trials: dict[Label, uuid.UUID]


SUITE_REPORTED = "the raw output: tool versions the suite reports itself, not verified by the engine (R49-3)"
"""Where a check result's suite-reported metadata is, kept apart from what the engine observes."""


class Observed(_Record):
    """A value the engine observed, or why it could not be observed. A value is never inferred (R49-3)."""

    value: Text | None = None
    unavailable: Text | None = None

    @model_validator(mode="after")
    def _value_or_reason(self) -> Observed:
        if (self.value is None) == (self.unavailable is None):
            raise ValueError("an observation has either a value or the reason it is unavailable")
        return self


class CheckResult(_Logged):
    """One deterministic check's result for one trial: a direct observation (#29 C6; R42-2; R49-1 to R49-4).

    ``engine_observed`` holds what the engine itself observed. Versions the suite reports are in its raw
    output, kept apart as ``suite_reported`` says. A check that could not run, or that exceeded its time limit,
    is an ``error``: missing evidence, never a functional failure (R49-2).
    """

    trial_id: uuid.UUID
    check: Text
    command: Annotated[list[Text], Field(min_length=1)]
    check_suite_sha256: Sha256
    engine_observed: dict[Text, Observed]
    suite_reported: Literal["the raw output: tool versions the suite reports itself, not verified by the engine (R49-3)"]
    time_limit_seconds: Annotated[int, Field(ge=1)]
    elapsed_seconds: Annotated[float, Field(ge=0)]
    timed_out: bool
    exit_status: int | None
    outcome: Literal["pass", "fail", "error"]
    error: Text | None
    output_sha256: Sha256
    output_bytes: Annotated[int, Field(ge=0)]
    evaluator: EvaluatorRef
    isolation_limits: Annotated[list[Text], Field(min_length=1)]
    evidence_class: Literal[EvidenceClass.DIRECT_OBSERVATION]
    started_at: AwareDatetime
    finished_at: AwareDatetime

    @model_validator(mode="after")
    def _outcome_matches_status(self) -> CheckResult:
        if self.outcome == "pass" and self.exit_status != 0:
            raise ValueError("a passing check exits 0")
        if self.outcome == "fail" and (self.exit_status is None or self.exit_status == 0):
            raise ValueError("a failing check has a non-zero exit status; a check that could not run is an error")
        if (self.outcome == "error") != (self.error is not None):
            raise ValueError("an error, and only an error, states why the check gave no result")
        if self.timed_out and (self.outcome != "error" or self.exit_status is not None):
            raise ValueError("a check stopped at its time limit is an error with no exit status (R49-2)")
        if self.finished_at < self.started_at:
            raise ValueError("a check cannot finish before it starts")
        return self


@dataclass(frozen=True)
class CheckAdmission:
    """What a check run for one trial must use: the task, its frozen suite and the plan's time limit (R49-2)."""

    trial_id: uuid.UUID
    task_id: str
    check_suite_sha256: str
    time_limit_seconds: int


class InterventionReport(_Record):
    """Interventions during a trial, as a person reports them. An empty list reports none (#29 item 5)."""

    schema_version: Literal[1]
    trial_id: uuid.UUID
    evidence_class: Literal[EvidenceClass.ASSERTION]
    reported_by: Text
    interventions: list[Text]
    recorded_at: AwareDatetime


class PacketFile(_Record):
    name: FileName
    sha256: Sha256
    bytes: Annotated[int, Field(ge=0)]


class Redaction(_Record):
    """A person's redaction of one packet file. The original stays in the store."""

    file: FileName
    original_sha256: Sha256
    redacted_sha256: Sha256
    redacted_by: Text
    note: Text


class CueRecord(_Record):
    file: FileName
    cue: Text
    kind: Text
    count: Annotated[int, Field(ge=1)]


class Packet(_Record):
    """A review packet. It names no trial and no arm; its cue findings are the leakage that remains."""

    schema_version: Literal[1]
    label: Label
    pass_kind: PassKind
    task_id: Text
    rubric_sha256: Sha256
    files: Annotated[list[PacketFile], Field(min_length=1)]
    redactions: list[Redaction]
    cue_findings: list[CueRecord]
    created_at: AwareDatetime


class Reviewer(_Record):
    """The independent reviewer, as #29 D9 requires it to be recorded."""

    evaluator: EvaluatorRef
    identity: Text
    model: Text
    model_version: Text
    instructions_sha256: Sha256
    access: Text
    dependencies: Text


class ReviewerVerdict(_Logged):
    """A reviewer's initial verdict on one packet: an assertion, kept apart from check results."""

    label: Label
    pass_kind: PassKind
    reviewer: Reviewer
    verdicts: dict[Dimension, Verdict]
    rationale: Text
    rubric_sha256: Sha256
    raw_output_sha256: Sha256
    blinding: Literal["blinded", "partial"]
    blinding_limits: list[Text]
    evidence_class: Literal[EvidenceClass.ASSERTION]


class AuditFinding(_Logged):
    """A human auditor's verdicts on a label in the pre-selected audit sample (#29 D9)."""

    label: Label
    auditor: Text
    verdicts: dict[Dimension, Verdict]
    rationale: Text
    evidence_class: Literal[EvidenceClass.ASSERTION]


class Adjudication(_Logged):
    """A human adjudication of the triggers it names (R42-5). It changes no earlier record."""

    label: Label
    pass_kind: PassKind
    adjudicator: Text
    resolves: Annotated[list[Text], Field(min_length=1)]
    dispositions: Annotated[dict[Dimension, Verdict], Field(min_length=1)]
    rationale: Text
    evidence: Annotated[list[Text], Field(min_length=1)]
    blinding: Literal["blinded", "unblinded"]
    leakage: list[Text]
    evidence_class: Literal[EvidenceClass.ASSERTION]


class Unblinding(_Record):
    """The moment the mapping is revealed for analysis: only after every initial verdict (#29 D9)."""

    schema_version: Literal[1]
    unblinded_by: Text
    authority: Text
    labels: Annotated[int, Field(ge=1)]
    recorded_at: AwareDatetime


@dataclass(frozen=True)
class RedactionInput:
    """A person's redacted replacement for one packet file."""

    content: bytes
    redacted_by: str
    note: str


@dataclass(frozen=True)
class PacketPreview:
    """A packet's files and cue findings before it is written, for a person to decide on redactions."""

    files: dict[str, bytes]
    cue_findings: list[CueFinding]


def _random_label() -> str:
    return f"pkt-{secrets.token_hex(4)}"


class Evaluation:
    """The evaluation records of one recorded experiment."""

    def __init__(self, store: EvidenceStore, experiment_id: str, *, new_label: LabelFactory = _random_label) -> None:
        self.store = store
        self.experiment_id = experiment_id
        self.root = store.evaluation_dir(experiment_id)
        self._new_label = new_label

    @property
    def definition(self) -> ExperimentDefinition:
        return self.store.definition(self.experiment_id).definition

    # The plan (R42-4)

    def create_plan(
        self, *, audit_size: int, audit_seed: int, check_time_limits: Mapping[str, int], created_by: str
    ) -> EvaluationPlan:
        """Label every completed trial with captured output, record why each other trial has no packet,
        and select the audit sample with ``audit_seed``. Refused while any trial is still running.

        ``check_time_limits`` fixes each task's check time limit, in seconds, before any check runs (R49-2).
        One limit per task applies to every arm; every task with a trial in the experiment needs one, and
        the plan admits no later or per-trial override.
        """
        if (self.root / "plan.json").exists():
            raise EvaluationError(f"an evaluation plan is already recorded for {self.experiment_id}")
        loaded = self.store.definition(self.experiment_id)
        evaluable: list[uuid.UUID] = []
        excluded: list[Exclusion] = []
        for trial in self.store.trials(self.experiment_id):
            state = self.store.state(self.experiment_id, trial.trial_id)
            if state is TrialState.RUNNING:
                raise EvaluationError(f"trial {trial.trial_id} is still running; plan the evaluation after the run")
            reason = _exclusion_reason(state)
            if reason is None and self.store.output(self.experiment_id, trial.trial_id) is None:
                reason = "no output was captured"
            if reason is None:
                evaluable.append(trial.trial_id)
            else:
                excluded.append(Exclusion(trial_id=trial.trial_id, state=state, reason=reason))
        if not evaluable:
            raise EvaluationError("no completed trial with captured output to evaluate")
        if not 1 <= audit_size <= len(evaluable):
            raise EvaluationError(f"the audit size must be between 1 and {len(evaluable)}")
        tasks = {task.id for task in loaded.definition.tasks}
        unknown = sorted(set(check_time_limits) - tasks)
        if unknown:
            raise EvaluationError(f"check time limits name tasks the definition does not: {', '.join(unknown)}")
        needed = {trial.task for trial in self.store.trials(self.experiment_id)}
        missing = sorted(needed - set(check_time_limits))
        if missing:
            raise EvaluationError(f"no check time limit for task: {', '.join(missing)} (R49-2)")
        mapping: dict[str, uuid.UUID] = {}
        for trial_id in evaluable:
            label = self._new_label()
            while label in mapping:
                label = self._new_label()
            mapping[label] = trial_id
        labels = sorted(mapping)
        sample = sorted(random.Random(audit_seed).sample(labels, audit_size))
        try:
            plan = EvaluationPlan(
                schema_version=SCHEMA_VERSION,
                experiment_id=self.experiment_id,
                definition_sha256=loaded.sha256,
                stage=loaded.definition.stage,
                labels=labels,
                excluded=excluded,
                audit_size=audit_size,
                audit_seed=audit_seed,
                audit_sample=sample,
                check_time_limits=dict(check_time_limits),
                created_by=created_by,
                created_at=self.store.now(),
            )
            held = LabelMapping(schema_version=SCHEMA_VERSION, trials=mapping)
        except ValidationError as err:
            raise EvaluationError(f"invalid evaluation plan: {err}") from err
        self.store.write_record(self.root / "blinding" / "mapping.json", held)
        self.store.write_record(self.root / "plan.json", plan)
        return plan

    def plan(self) -> EvaluationPlan:
        if not (self.root / "plan.json").exists():
            raise EvaluationError(f"no evaluation plan is recorded for {self.experiment_id}")
        return self.store.read_record(self.root / "plan.json", EvaluationPlan)

    def has_plan(self) -> bool:
        return (self.root / "plan.json").exists()

    def label_for(self, trial_id: uuid.UUID) -> str | None:
        """The trial's packet label, if it has one. For the operator's records, never for a reviewer."""
        if not self.has_plan():
            return None
        return next((label for label, tid in self._mapping().items() if tid == trial_id), None)

    def revealed_mapping(self) -> dict[str, uuid.UUID]:
        """Label to trial, once unblinding is recorded. Refused before then."""
        if self.unblinding() is None:
            raise EvaluationError("the arm mapping is revealed only after unblinding is recorded")
        return self._mapping()

    def _mapping(self) -> dict[str, uuid.UUID]:
        held = self.store.read_record(self.root / "blinding" / "mapping.json", LabelMapping)
        if sorted(held.trials) != self.plan().labels:
            raise EvidenceStoreError("the held mapping does not match the evaluation plan's labels")
        return dict(held.trials)

    def _trial_for(self, label: str) -> TrialRecord:
        trial_id = self._mapping().get(label)
        if trial_id is None:
            raise EvaluationError(f"label {label} is not in the evaluation plan")
        return self.store.trial(self.experiment_id, trial_id)

    # Deterministic check results (#29 C6; R42-2)

    def check_admission(self, trial_id: uuid.UUID, evaluator: EvaluatorRef) -> CheckAdmission:
        """Whether a check result may be recorded for the trial, and with which suite and time limit.

        Refused when the trial has no captured output, when no evaluation plan is recorded (the plan fixes
        the time limit, R49-2), for an evaluator the definition does not declare, when the trial already has
        a pass or fail result (one check per suite, R49-1; only an ``error`` may be followed by another run),
        and once the trial's blinded packet is built, because its reviewer would never see a later result.
        """
        trial = self.store.trial(self.experiment_id, trial_id)
        if self.store.output(self.experiment_id, trial_id) is None:
            raise EvaluationError(f"trial {trial_id} has no captured output to check")
        plan = self.plan()
        self._require_declared(evaluator)
        task = self._task(trial.task)
        limit = plan.check_time_limits.get(task.id)
        if limit is None:
            raise EvaluationError(f"the evaluation plan fixes no check time limit for task {task.id} (R49-2)")
        label = self.label_for(trial_id)
        if label is not None and self.packet(label, "blinded") is not None:
            raise EvaluationError(f"trial {trial_id}'s blinded packet is already built; a later check would not reach its reviewer")
        settled = [c for c in self.checks(trial_id) if c.outcome != "error"]
        if settled:
            raise EvaluationError(f"trial {trial_id} already has a {settled[0].outcome} check result; its suite is not run again")
        return CheckAdmission(trial_id=trial_id, task_id=task.id, check_suite_sha256=task.check_suite.sha256, time_limit_seconds=limit)

    def record_check(
        self,
        trial_id: uuid.UUID,
        *,
        check: str,
        command: list[str],
        check_suite_sha256: str,
        engine_observed: Mapping[str, Observed],
        elapsed_seconds: float,
        timed_out: bool,
        exit_status: int | None,
        outcome: Literal["pass", "fail", "error"],
        error: str | None,
        output: bytes,
        evaluator: EvaluatorRef,
        isolation_limits: list[str],
        started_at: datetime,
        finished_at: datetime,
    ) -> CheckResult:
        """Record one check's result against the trial's captured output, with its raw output.

        The time limit is the plan's, never the caller's (R49-2). See ``check_admission`` for the refusals.
        """
        admission = self.check_admission(trial_id, evaluator)
        if check_suite_sha256 != admission.check_suite_sha256:
            raise EvaluationError(f"check suite {check_suite_sha256} is not task {admission.task_id}'s frozen check suite")
        fields: dict[str, object] = {
            "trial_id": trial_id,
            "check": check,
            "command": list(command),
            "check_suite_sha256": check_suite_sha256,
            "engine_observed": dict(engine_observed),
            "suite_reported": SUITE_REPORTED,
            "time_limit_seconds": admission.time_limit_seconds,
            "elapsed_seconds": float(elapsed_seconds),
            "timed_out": timed_out,
            "exit_status": exit_status,
            "outcome": outcome,
            "error": error,
            "output_sha256": hashlib.sha256(output).hexdigest(),
            "output_bytes": len(output),
            "evaluator": evaluator,
            "isolation_limits": list(isolation_limits),
            "evidence_class": EvidenceClass.DIRECT_OBSERVATION,
            "started_at": started_at,
            "finished_at": finished_at,
        }
        try:
            CheckResult.model_validate({"seq": 1, "recorded_at": self.store.now(), **fields})
        except ValidationError as err:
            raise EvaluationError(f"invalid check result: {err}") from err
        self.store.write_blob(self.root / "blobs", output)
        return self._append(self.root / "checks" / f"{trial_id}.jsonl", CheckResult, **fields)

    def checks(self, trial_id: uuid.UUID) -> list[CheckResult]:
        return self.store.read_records(self.root / "checks" / f"{trial_id}.jsonl", CheckResult)

    def blob(self, sha256: str) -> bytes:
        """Stored raw content, such as a check's or a reviewer's output, checked against its digest."""
        return self.store.read_blob(self.root / "blobs", sha256)

    # Interventions (#29 item 5)

    def record_interventions(self, trial_id: uuid.UUID, *, reported_by: str, interventions: list[str]) -> InterventionReport:
        """Record the interventions a person reports for a trial; an empty list reports none."""
        self.store.trial(self.experiment_id, trial_id)
        path = self.root / "interventions" / f"{trial_id}.json"
        if path.exists():
            raise EvaluationError(f"interventions are already reported for trial {trial_id}")
        record = _build(
            InterventionReport,
            schema_version=SCHEMA_VERSION,
            trial_id=trial_id,
            evidence_class=EvidenceClass.ASSERTION,
            reported_by=reported_by,
            interventions=list(interventions),
            recorded_at=self.store.now(),
        )
        self.store.write_record(path, record)
        return record

    def interventions(self, trial_id: uuid.UUID) -> InterventionReport | None:
        path = self.root / "interventions" / f"{trial_id}.json"
        return self.store.read_record(path, InterventionReport) if path.exists() else None

    # Packets (#29 D9; R42-6)

    def preview_packet(self, label: str, pass_kind: PassKind) -> PacketPreview:
        """The packet's files and the cues found in them, without writing anything."""
        files = self._packet_files(label, pass_kind)
        return PacketPreview(files=files, cue_findings=self._cue_findings(files))

    def build_packet(
        self, label: str, pass_kind: PassKind, *, redactions: Mapping[str, RedactionInput] | None = None
    ) -> Packet:
        """Write the packet once, applying a person's redactions and recording the cues that remain."""
        if self.packet(label, pass_kind) is not None:
            raise EvaluationError(f"the {pass_kind} packet for {label} is already built")
        trial = self._trial_for(label)
        files = self._packet_files(label, pass_kind)
        recorded: list[Redaction] = []
        for name, redaction in sorted((redactions or {}).items()):
            if name not in files:
                raise EvaluationError(f"packet {label} has no file {name} to redact")
            original = self.store.write_blob(self.root / "blobs", files[name])
            files[name] = redaction.content
            recorded.append(
                _build(
                    Redaction,
                    file=name,
                    original_sha256=original,
                    redacted_sha256=self.store.write_blob(self.root / "blobs", redaction.content),
                    redacted_by=redaction.redacted_by,
                    note=redaction.note,
                )
            )
        entries = [
            PacketFile(name=name, sha256=self.store.write_blob(self.root / "blobs", content), bytes=len(content))
            for name, content in sorted(files.items())
        ]
        findings = [
            CueRecord(file=f.file, cue=f.cue, kind=f.kind, count=f.count) for f in self._cue_findings(files)
        ]
        packet = _build(
            Packet,
            schema_version=SCHEMA_VERSION,
            label=label,
            pass_kind=pass_kind,
            task_id=trial.task,
            rubric_sha256=self._task(trial.task).rubric.sha256,
            files=entries,
            redactions=recorded,
            cue_findings=findings,
            created_at=self.store.now(),
        )
        self.store.write_record(self._packet_path(label, pass_kind), packet)
        return packet

    def packet(self, label: str, pass_kind: PassKind) -> Packet | None:
        path = self._packet_path(label, pass_kind)
        return self.store.read_record(path, Packet) if path.exists() else None

    def packet_files(self, label: str, pass_kind: PassKind) -> dict[str, bytes]:
        """The exact files a reviewer receives for the packet, each checked against its digest."""
        packet = self.packet(label, pass_kind)
        if packet is None:
            raise EvaluationError(f"the {pass_kind} packet for {label} is not built")
        return {f.name: self.blob(f.sha256) for f in packet.files}

    def _packet_path(self, label: str, pass_kind: PassKind) -> Path:
        if label not in self.plan().labels:
            raise EvaluationError(f"label {label} is not in the evaluation plan")
        return self.root / "packets" / label / f"{pass_kind}.json"

    def _packet_files(self, label: str, pass_kind: PassKind) -> dict[str, bytes]:
        trial = self._trial_for(label)
        definition = self.definition
        if not PASS_DIMENSIONS[pass_kind] & set(definition.quality_criteria.dimensions):
            raise EvaluationError(f"the definition has no dimension the {pass_kind} pass judges")
        task = self._task(trial.task)
        material = self.store.material
        files: dict[str, bytes] = {
            "task.md": material(self.experiment_id, task.task_text.sha256),
            "acceptance_criteria.md": material(self.experiment_id, task.acceptance_criteria.sha256),
            "patch.diff": self.store.output_file(self.experiment_id, trial.trial_id, "patch.diff"),
        }
        if task.clarifications is not None:
            files["clarifications.md"] = material(self.experiment_id, task.clarifications.sha256)
        checks = self.checks(trial.trial_id)
        if not checks:
            raise EvaluationError(f"label {label} has no check results; record them before building its packet")
        summary: list[dict[str, object]] = []
        for number, result in enumerate(checks, start=1):
            name = f"check-{number}.out"
            files[name] = self.blob(result.output_sha256)
            summary.append(
                {
                    "check": result.check,
                    "command": result.command,
                    "engine_observed": {k: o.value if o.value is not None else f"unavailable: {o.unavailable}" for k, o in result.engine_observed.items()},
                    "suite_reported": result.suite_reported,
                    "time_limit_seconds": result.time_limit_seconds,
                    "elapsed_seconds": result.elapsed_seconds,
                    "timed_out": result.timed_out,
                    "exit_status": result.exit_status,
                    "outcome": result.outcome,
                    "error": result.error,
                    "isolation_limits": result.isolation_limits,
                    "output": name,
                }
            )
        files["checks.json"] = _json_bytes(summary)
        if pass_kind == "evidence_role":
            files["transcript.jsonl"] = self.store.transcript(self.experiment_id, trial.trial_id)
        return files

    def _cue_findings(self, files: Mapping[str, bytes]) -> list[CueFinding]:
        cues = known_cues(self.definition)
        return [finding for name, content in sorted(files.items()) for finding in find_cues(name, content, cues)]

    # Reviewer verdicts (#29 D9)

    def record_verdict(
        self,
        label: str,
        pass_kind: PassKind,
        *,
        reviewer: Reviewer,
        verdicts: Mapping[Dimension, Verdict],
        rationale: str,
        raw_output: bytes,
        blinding_limits: list[str] | None = None,
    ) -> ReviewerVerdict:
        """Record the reviewer's one initial verdict on a packet, with its raw output and blinding limits."""
        packet = self.packet(label, pass_kind)
        if packet is None:
            raise EvaluationError(f"the {pass_kind} packet for {label} is not built")
        if self.verdict(label, pass_kind) is not None:
            raise EvaluationError(f"an initial {pass_kind} verdict for {label} is already recorded")
        if pass_kind == "blinded" and self.unblinding() is not None:
            raise EvaluationError("a blinded verdict cannot be recorded after unblinding")
        self._require_declared(reviewer.evaluator)
        given = self._dimensions(verdicts, self._pass_dimensions(pass_kind))
        limits = [f"{f.file} mentions {f.kind} cue {f.cue!r} ({f.count}x)" for f in packet.cue_findings]
        if pass_kind == "evidence_role":
            limits.insert(0, "partially unblinded: the transcript can reveal the arm (#29 D9)")
        limits.extend(blinding_limits or [])
        return self._append(
            self.root / "verdicts.jsonl",
            ReviewerVerdict,
            label=label,
            pass_kind=pass_kind,
            reviewer=reviewer,
            verdicts=given,
            rationale=rationale,
            rubric_sha256=packet.rubric_sha256,
            raw_output_sha256=self.store.write_blob(self.root / "blobs", raw_output),
            blinding="blinded" if pass_kind == "blinded" else "partial",
            blinding_limits=limits,
            evidence_class=EvidenceClass.ASSERTION,
        )

    def verdicts(self) -> list[ReviewerVerdict]:
        return self.store.read_records(self.root / "verdicts.jsonl", ReviewerVerdict)

    def verdict(self, label: str, pass_kind: PassKind) -> ReviewerVerdict | None:
        return next((v for v in self.verdicts() if v.label == label and v.pass_kind == pass_kind), None)

    # Audit (#29 D9; R42-4)

    def record_audit(
        self, label: str, *, auditor: str, verdicts: Mapping[Dimension, Verdict], rationale: str
    ) -> AuditFinding:
        """Record a human audit of a label in the pre-selected sample, after its initial blinded verdict."""
        if label not in self.plan().audit_sample:
            raise EvaluationError(f"label {label} is not in the pre-selected audit sample")
        if self.verdict(label, "blinded") is None:
            raise EvaluationError(f"label {label} has no initial blinded verdict to audit")
        if any(a.label == label for a in self.audits()):
            raise EvaluationError(f"label {label} is already audited")
        given = self._dimensions(verdicts, self._pass_dimensions("blinded"))
        return self._append(
            self.root / "audit.jsonl",
            AuditFinding,
            label=label,
            auditor=auditor,
            verdicts=given,
            rationale=rationale,
            evidence_class=EvidenceClass.ASSERTION,
        )

    def audits(self) -> list[AuditFinding]:
        return self.store.read_records(self.root / "audit.jsonl", AuditFinding)

    # Adjudication (R42-5)

    def adjudication_triggers(self, label: str, pass_kind: PassKind) -> list[str]:
        """Why the label's verdict needs a human adjudicator, if it does (R42-5). Each trigger concerns one dimension."""
        return [trigger for trigger, _ in self._triggers(label, pass_kind)]

    def pending_triggers(self, label: str, pass_kind: PassKind) -> list[str]:
        """Triggers that no recorded adjudication has resolved."""
        return [trigger for trigger, _ in self._pending(label, pass_kind)]

    def pending_dimensions(self, label: str, pass_kind: PassKind) -> frozenset[Dimension]:
        """The dimensions whose verdicts await adjudication. Every other verdict of the pass stands."""
        return frozenset(dimension for _, dimension in self._pending(label, pass_kind))

    def record_adjudication(
        self,
        label: str,
        pass_kind: PassKind,
        *,
        adjudicator: str,
        dispositions: Mapping[Dimension, Verdict],
        rationale: str,
        evidence: list[str],
        leakage: list[str] | None = None,
    ) -> Adjudication:
        """Record a human adjudication of pending triggers.

        Each disposition must be for a dimension with a pending trigger, and the adjudication resolves only the
        triggers of the dimensions it gives dispositions for; any other trigger stays pending. It adds final
        dispositions under the frozen rubric; it never changes a check result, a verdict or an audit finding,
        and a disposition may stay ``unknown`` when the evidence is insufficient (R42-5).
        """
        pending = self._pending(label, pass_kind)
        if not pending:
            raise EvaluationError(f"the {pass_kind} verdict for {label} has no pending adjudication trigger")
        given = self._dimensions(dispositions, self._pass_dimensions(pass_kind), partial=True)
        triggered = {dimension for _, dimension in pending}
        untriggered = sorted(d.value for d in given if d not in triggered)
        if untriggered:
            raise EvaluationError(f"no pending adjudication trigger concerns: {', '.join(untriggered)}")
        return self._append(
            self.root / "adjudications.jsonl",
            Adjudication,
            label=label,
            pass_kind=pass_kind,
            adjudicator=adjudicator,
            resolves=[trigger for trigger, dimension in pending if dimension in given],
            dispositions=given,
            rationale=rationale,
            evidence=list(evidence),
            blinding="unblinded" if self.unblinding() is not None else "blinded",
            leakage=list(leakage or []),
            evidence_class=EvidenceClass.ASSERTION,
        )

    def _triggers(self, label: str, pass_kind: PassKind) -> list[tuple[str, Dimension]]:
        verdict = self.verdict(label, pass_kind)
        if verdict is None:
            return []
        triggers: list[tuple[str, Dimension]] = []
        if verdict.verdicts.get(Dimension.FUNCTIONAL_CORRECTNESS) == "pass":
            trial = self._trial_for(label)
            triggers += [
                (
                    f"check contradiction: the reviewer passed functional_correctness, but check {c.check!r} failed",
                    Dimension.FUNCTIONAL_CORRECTNESS,
                )
                for c in self.checks(trial.trial_id)
                if c.outcome == "fail"
            ]
        triggers += [(f"unknown verdict: {d.value}", d) for d, v in sorted(verdict.verdicts.items()) if v == "unknown"]
        if pass_kind == "blinded":
            for audit in self.audits():
                if audit.label == label:
                    triggers += [
                        (f"audit disagreement: {d.value}", d)
                        for d, v in sorted(audit.verdicts.items())
                        if verdict.verdicts.get(d) != v
                    ]
        return triggers

    def _pending(self, label: str, pass_kind: PassKind) -> list[tuple[str, Dimension]]:
        resolved = {t for a in self.adjudications() if a.label == label and a.pass_kind == pass_kind for t in a.resolves}
        return [(trigger, dimension) for trigger, dimension in self._triggers(label, pass_kind) if trigger not in resolved]

    def adjudications(self) -> list[Adjudication]:
        return self.store.read_records(self.root / "adjudications.jsonl", Adjudication)

    def final_verdicts(self, label: str, pass_kind: PassKind) -> dict[Dimension, Verdict] | None:
        """The reviewer's verdicts with the latest adjudicated disposition of each dimension, if any."""
        verdict = self.verdict(label, pass_kind)
        if verdict is None:
            return None
        final = dict(verdict.verdicts)
        for adjudication in self.adjudications():
            if adjudication.label == label and adjudication.pass_kind == pass_kind:
                final.update(adjudication.dispositions)
        return final

    # Unblinding (#29 D9)

    def unblind(self, *, unblinded_by: str, authority: str) -> Unblinding:
        """Record unblinding. Refused until every planned label has its initial blinded verdict."""
        path = self.root / "unblinding.json"
        if path.exists():
            raise EvaluationError("unblinding is already recorded")
        labels = self.plan().labels
        missing = [label for label in labels if self.verdict(label, "blinded") is None]
        if missing:
            raise EvaluationError(f"unblinding needs every initial verdict first; missing: {', '.join(missing)}")
        record = _build(
            Unblinding,
            schema_version=SCHEMA_VERSION,
            unblinded_by=unblinded_by,
            authority=authority,
            labels=len(labels),
            recorded_at=self.store.now(),
        )
        self.store.write_record(path, record)
        return record

    def unblinding(self) -> Unblinding | None:
        path = self.root / "unblinding.json"
        return self.store.read_record(path, Unblinding) if path.exists() else None

    # Internals

    def _task(self, task_id: str) -> Task:
        return next(t for t in self.definition.tasks if t.id == task_id)

    def _require_declared(self, evaluator: EvaluatorRef) -> None:
        declared = {(e.role, e.name, e.version) for e in self.definition.evaluators}
        if (evaluator.role, evaluator.name, evaluator.version) not in declared:
            raise EvaluationError(
                f"evaluator {evaluator.role}/{evaluator.name} {evaluator.version} is not declared in the definition"
            )

    def _pass_dimensions(self, pass_kind: PassKind) -> frozenset[Dimension]:
        return PASS_DIMENSIONS[pass_kind] & frozenset(self.definition.quality_criteria.dimensions)

    @staticmethod
    def _dimensions(
        given: Mapping[Dimension, Verdict], expected: frozenset[Dimension], *, partial: bool = False
    ) -> dict[Dimension, Verdict]:
        verdicts = {Dimension(d): v for d, v in given.items()}
        unexpected = sorted(d.value for d in verdicts if d not in expected)
        missing = sorted(d.value for d in expected if d not in verdicts)
        if unexpected:
            raise EvaluationError(f"verdicts for dimensions this pass does not judge: {', '.join(unexpected)}")
        if missing and not partial:
            raise EvaluationError(f"verdicts missing for: {', '.join(missing)}")
        if not verdicts:
            raise EvaluationError("at least one dimension is required")
        bad = sorted(v for v in verdicts.values() if v not in ("pass", "fail", "unknown"))
        if bad:
            raise EvaluationError(f"a verdict is pass, fail or unknown, not: {', '.join(bad)}")
        return verdicts

    def _append[M: BaseModel](self, path: Path, model: type[M], **fields: object) -> M:
        try:
            return self.store.append_record(path, model, **fields)
        except EvidenceStoreError as err:
            raise EvaluationError(str(err)) from err


def _exclusion_reason(state: TrialState) -> str | None:
    return {
        TrialState.PLANNED: "never started",
        TrialState.FAILED: "agent failure or timeout: counted as a quality failure without review (#29 D8)",
        TrialState.INTERRUPTED: "stopped without a confirmed stop: a missing outcome (#29 D8)",
        TrialState.CANCELLED: "cancelled: a missing outcome (#29 D8)",
        TrialState.INFRASTRUCTURE_FAILED: "infrastructure failure: an attempt, not an outcome (#29 D8, D15)",
    }.get(state)


def _build[M: BaseModel](model: type[M], **fields: object) -> M:
    try:
        return model.model_validate(fields)
    except ValidationError as err:
        raise EvaluationError(f"invalid {model.__name__}: {err}") from err


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
