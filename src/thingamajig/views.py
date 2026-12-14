"""Read-only views of an evidence store, shared by the CLI and the Streamlit app (#31).

Both interfaces show these values and nothing else, so for one recorded run they report the same identity,
status, events, evidence and assessment (#31 AC1). Every value comes from the store or from the engine's own
read functions (``outcomes``, ``evaluation``); nothing here writes, takes the run lock, infers a missing value
or decides an outcome.

What these views state rather than hide:

- A run with no recorded finish has the status ``unknown``: the engine records no heartbeat, so a run still in
  progress and one whose owner ended without recording a finish look the same (R31-1).
- A stop request is shown apart from its outcome: the request is an event, the outcome is the trial's state.
- An unavailable measurement is shown as unavailable, with its reason, and every value keeps its evidence class.

Before unblinding is recorded, no trial-level or arm-level value depends on the packet label, the audit sample,
packets, verdicts, audits or adjudications: shown next to a trial or an arm, any of them would reveal which trial a
label stands for, or what its reviewer decided (#29 D9; R42-6). That covers the label, the verdict-derived results,
a trial's evaluation gaps and outcome reasons, the per-arm and per-task ``missing`` lists, and the comparison
reasons derived from verdict outcomes; each is withheld or reduced to a statement that it is withheld. Gaps that
come from the run's own evidence (a missing observation, a trial's state, no plan, no packet for an excluded
trial) stay. The evaluation view lists labels only, with their progress. The store, mapping included, stays readable by the operator; the
interfaces withhold, they do not protect.
"""

from __future__ import annotations

import dataclasses
import enum
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from thingamajig.definition import DefinitionError, Strategy, load_definition
from thingamajig.evaluation import Evaluation, PassKind
from thingamajig.evidence import EvidenceStore, EvidenceStoreError, RunEvent, TrialState
from thingamajig.outcomes import (
    CONTRASTS,
    TrialOutcome,
    comparison_eligibility,
    missing_observations,
    summarize,
    trace_trial,
    trial_outcomes,
)

__all__ = [
    "UNKNOWN_STATUS",
    "WITHHELD",
    "DefinitionCheck",
    "EvaluationView",
    "ExperimentView",
    "MeasurementRow",
    "RunRow",
    "RunView",
    "StoreView",
    "TrialRow",
    "TrialView",
    "check_definition",
    "evaluation_view",
    "experiment_view",
    "open_store",
    "run_view",
    "store_view",
    "to_data",
    "trial_view",
]

WITHHELD = "withheld until unblinding is recorded (#29 D9)"
UNKNOWN_STATUS = (
    "no finish is recorded: the run may still be in progress, or its owner process ended without recording one"
)


def open_store(path: Path) -> EvidenceStore:
    """Open an existing store, read-only in use. Raises ``EvidenceStoreError`` if it is not a store."""
    if not path.is_dir():
        raise EvidenceStoreError(f"no evidence store at {path}")
    return EvidenceStore.open(path)


# Definition validation


@dataclass(frozen=True)
class DefinitionCheck:
    """The engine's verdict on a definition file: valid, with its identity, or the problems it names."""

    path: str
    valid: bool
    experiment_id: str | None
    sha256: str | None
    problems: list[str]


def check_definition(path: Path) -> DefinitionCheck:
    """Validate a definition and its materials with the engine. Nothing is recorded."""
    try:
        loaded = load_definition(path)
    except DefinitionError as err:
        return DefinitionCheck(str(path), False, None, None, list(err.problems))
    except OSError as err:
        return DefinitionCheck(str(path), False, None, None, [f"cannot read {path}: {err.strerror or err}"])
    return DefinitionCheck(str(path), True, loaded.definition.experiment_id, loaded.sha256, [])


# The store


@dataclass(frozen=True)
class RunRow:
    run_id: uuid.UUID
    experiment_id: str
    plan_id: str
    created_at: datetime
    status: str
    reason: str | None
    stop_requested: bool
    last_event_at: datetime | None


@dataclass(frozen=True)
class ExperimentRow:
    experiment_id: str
    definition_sha256: str
    recorded_at: datetime
    trials: int


@dataclass(frozen=True)
class StoreView:
    root: str
    experiments: list[ExperimentRow]
    runs: list[RunRow]


def store_view(store: EvidenceStore) -> StoreView:
    experiments = [
        ExperimentRow(m.experiment_id, m.definition_sha256, m.recorded_at, len(store.trials(m.experiment_id)))
        for m in store.experiments()
    ]
    return StoreView(str(store.root), experiments, [_run_row(store, r.run_id) for r in store.runs()])


def _run_status(events: list[RunEvent]) -> tuple[str, str | None]:
    for event in reversed(events):
        if event.kind == "run_finished":
            reason = event.detail.get("reason")
            return str(event.detail.get("status")), None if reason is None else str(reason)
        if event.kind == "run_refused":
            return "refused", str(event.detail.get("reason"))
    return "unknown", UNKNOWN_STATUS


def _run_row(store: EvidenceStore, run_id: uuid.UUID) -> RunRow:
    record = store.run(run_id)
    events = store.run_events(run_id)
    status, reason = _run_status(events)
    stop = any(e.kind == "cancel_requested" for e in events) or any(
        r.kind == "stop_requested" and r.detail.get("reason") == "cancelled"
        for trial_id in _run_trial_ids(events)
        for r in store.runtime_events(record.experiment_id, trial_id)
    )
    return RunRow(
        run_id=record.run_id,
        experiment_id=record.experiment_id,
        plan_id=record.plan_id,
        created_at=record.created_at,
        status=status,
        reason=reason,
        stop_requested=stop,
        last_event_at=events[-1].recorded_at if events else None,
    )


def _run_trial_ids(events: list[RunEvent]) -> list[uuid.UUID]:
    seen: list[uuid.UUID] = []
    for event in events:
        if event.trial_id is not None and event.trial_id not in seen:
            seen.append(event.trial_id)
    return seen


# One run


@dataclass(frozen=True)
class StateChange:
    at: datetime
    from_state: str | None
    to_state: str
    note: str | None


@dataclass(frozen=True)
class TrialRow:
    trial_id: uuid.UUID
    allocation_order: int
    task: str
    arm: str
    state: str
    replaces: uuid.UUID | None
    history: list[StateChange]


@dataclass(frozen=True)
class EventRow:
    seq: int
    at: datetime
    kind: str
    trial_id: uuid.UUID | None
    detail: dict[str, Any]


@dataclass(frozen=True)
class StopRequest:
    """A stop request as recorded. Its outcome is the trial's state, shown apart."""

    at: datetime
    trial_id: uuid.UUID | None
    detail: str


@dataclass(frozen=True)
class RunView:
    run: RunRow
    plan_sha256: str
    authorization: str
    authorization_basis: str
    isolation: dict[str, Any]
    adapter: dict[str, Any]
    events: list[EventRow]
    stop_requests: list[StopRequest]
    trials: list[TrialRow]


def _trial_row(store: EvidenceStore, experiment_id: str, trial_id: uuid.UUID) -> TrialRow:
    trial = store.trial(experiment_id, trial_id)
    events = store.events(experiment_id, trial_id)
    return TrialRow(
        trial_id=trial.trial_id,
        allocation_order=trial.allocation_order,
        task=trial.task,
        arm=trial.arm,
        state=store.state(experiment_id, trial_id).value,
        replaces=trial.lineage.replaces,
        history=[
            StateChange(e.recorded_at, None if e.from_state is None else e.from_state.value, e.to_state.value, e.note)
            for e in events
        ],
    )


def run_view(store: EvidenceStore, run_id: uuid.UUID) -> RunView:
    record = store.run(run_id)
    events = store.run_events(run_id)
    trial_ids = _run_trial_ids(events)
    stops = [
        StopRequest(e.recorded_at, e.trial_id, f"run: {e.detail.get('when', 'requested')}")
        for e in events
        if e.kind == "cancel_requested"
    ]
    for trial_id in trial_ids:
        for r in store.runtime_events(record.experiment_id, trial_id):
            if r.kind == "stop_requested":
                stops.append(StopRequest(r.recorded_at, trial_id, f"trial: {r.detail.get('reason', 'requested')}"))
            elif r.kind == "stop_escalated":
                stops.append(StopRequest(r.recorded_at, trial_id, f"trial escalation: {r.detail.get('action', '')}"))
    return RunView(
        run=_run_row(store, run_id),
        plan_sha256=record.plan_sha256,
        authorization=record.authorization,
        authorization_basis=record.authorization_basis,
        isolation=record.isolation.model_dump(mode="json"),
        adapter=dict(record.adapter),
        events=[EventRow(e.seq, e.recorded_at, e.kind, e.trial_id, dict(e.detail)) for e in events],
        stop_requests=sorted(stops, key=lambda s: s.at),
        trials=[_trial_row(store, record.experiment_id, t) for t in trial_ids],
    )


# One trial


@dataclass(frozen=True)
class MeasurementRow:
    name: str
    evidence_class: str
    value: int | float | str | None
    unit: str | None
    source: str
    unavailable_reason: str | None


@dataclass(frozen=True)
class CheckRow:
    check: str
    outcome: str
    exit_status: int | None
    timed_out: bool
    error: str | None
    elapsed_seconds: float
    time_limit_seconds: int
    evaluator: str
    engine_observed: dict[str, str]
    suite_reported: str
    evidence_class: str


@dataclass(frozen=True)
class TrialView:
    experiment_id: str
    trial: TrialRow
    definition_sha256: str
    stage: str
    replaced_by: list[uuid.UUID]
    deliveries: int
    initial_bytes: int
    delivered_bytes: int
    measurements: list[MeasurementRow]
    runtime_events: list[EventRow]
    output: dict[str, Any] | None
    checks: list[CheckRow]
    interventions: list[str] | str
    unblinded: bool
    label: str
    packets: list[str] | str
    verdicts: list[str] | str
    audit: list[str] | str
    adjudications: list[str] | str
    counted: bool
    gates: dict[str, str | None] | str
    reported: dict[str, str | None] | str
    full_pass: str
    outcome_reasons: list[str] | str
    gaps: list[str]


def trial_view(store: EvidenceStore, experiment_id: str, trial_id: uuid.UUID) -> TrialView:
    trace = trace_trial(store, experiment_id, trial_id)
    evaluation = Evaluation(store, experiment_id)
    unblinded = trace.unblinded

    def held[T](value: T) -> T | str:
        return value if unblinded else WITHHELD

    outcome = trace.outcome
    output = store.output(experiment_id, trial_id)
    report = evaluation.interventions(trial_id)
    return TrialView(
        experiment_id=experiment_id,
        trial=_trial_row(store, experiment_id, trial_id),
        definition_sha256=trace.definition_sha256,
        stage=trace.stage,
        replaced_by=trace.replaced_by,
        deliveries=trace.deliveries,
        initial_bytes=trace.initial_bytes,
        delivered_bytes=trace.delivered_bytes,
        measurements=[
            MeasurementRow(m.name, m.evidence_class.value, m.value, m.unit, m.source, m.unavailable_reason)
            for m in store.measurements(experiment_id, trial_id)
        ],
        runtime_events=[
            EventRow(r.seq, r.recorded_at, r.kind, trial_id, dict(r.detail)) for r in store.runtime_events(experiment_id, trial_id)
        ],
        output=None if output is None else output.model_dump(mode="json"),
        checks=[
            CheckRow(
                check=c.check,
                outcome=c.outcome,
                exit_status=c.exit_status,
                timed_out=c.timed_out,
                error=c.error,
                elapsed_seconds=c.elapsed_seconds,
                time_limit_seconds=c.time_limit_seconds,
                evaluator=f"{c.evaluator.role}/{c.evaluator.name}/{c.evaluator.version}",
                engine_observed={k: v.value if v.value is not None else f"unavailable: {v.unavailable}" for k, v in c.engine_observed.items()},
                suite_reported=c.suite_reported,
                evidence_class=c.evidence_class.value,
            )
            for c in evaluation.checks(trial_id)
        ],
        interventions="not reported" if report is None else (list(report.interventions) or ["none reported"]),
        unblinded=unblinded,
        label=(trace.label or "no packet label") if unblinded else WITHHELD,
        packets=held(trace.packets),
        verdicts=held(trace.verdicts),
        audit=held(trace.audit),
        adjudications=held(trace.adjudications),
        counted=outcome.counted,
        gates=held({d.value: v for d, v in outcome.gates.items()}),
        reported=held({d.value: v for d, v in outcome.reported.items()}),
        full_pass=_full_pass(outcome.full_pass, outcome.state, unblinded),
        outcome_reasons=held(outcome.reasons),
        gaps=trace.gaps if unblinded else _blind_gaps(store, evaluation, outcome),
    )


def _evaluated(outcome: TrialOutcome) -> bool:
    """Whether an outcome's full pass and its reasons come from the label's packets, verdicts and adjudications.

    Only a completed trial with a packet label is evaluated from verdicts; every other outcome follows from the
    trial's state alone (#29 D8), which both interfaces show anyway.
    """
    return outcome.state is TrialState.COMPLETED and outcome.label is not None


def _blind_gaps(store: EvidenceStore, evaluation: Evaluation, outcome: TrialOutcome) -> list[str]:
    """A trial's gaps before unblinding: those from its own evidence, and one statement for the rest (#29 D9)."""
    gaps: list[str] = []
    if outcome.state in (TrialState.COMPLETED, TrialState.FAILED):
        strategy = next(a.strategy for a in evaluation.definition.treatments if a.id == outcome.arm)
        gaps += missing_observations(store, evaluation, outcome, strategy)
    if not evaluation.has_plan():
        gaps.append("no evaluation plan is recorded")
    elif outcome.label is None:
        # Exclusions name trials in the evaluation view already; they hold no label and no verdict.
        exclusion = next((e for e in evaluation.plan().excluded if e.trial_id == outcome.trial_id), None)
        gaps.append(f"no review packet: {exclusion.reason if exclusion else 'the trial postdates the evaluation plan'}")
    else:
        gaps.append(f"evaluation progress (audit, packets, verdicts, adjudication): {WITHHELD}")
    gaps.append("unblinding is not recorded")
    if not _evaluated(outcome):
        gaps += [r for r in outcome.reasons if r not in gaps]
    return gaps


def _full_pass(value: str, state: TrialState, unblinded: bool) -> str:
    # A trial that never produced an evaluable result is missing whatever the verdicts; only verdict-derived values are held.
    if unblinded or value == "missing" or state not in (TrialState.COMPLETED, TrialState.FAILED):
        return value
    return WITHHELD


# One experiment


@dataclass(frozen=True)
class GroupRow:
    arm: str
    strategy: str
    task: str | None
    slots: int
    attempts: int
    states: dict[str, int]
    full_pass: dict[str, int] | str
    gates: dict[str, dict[str, int]] | str
    reported: dict[str, dict[str, int]] | str
    initial_bytes: list[int]
    delivered_bytes: list[int]
    wall_clock_seconds: list[float]
    missing: list[str]


@dataclass(frozen=True)
class ComparisonRow:
    treatment: str
    reference: str
    label: str
    may_report: bool
    reasons: list[str]


@dataclass(frozen=True)
class OutcomeRow:
    trial_id: uuid.UUID
    allocation_order: int
    arm: str
    task: str
    state: str
    counted: bool
    full_pass: str


@dataclass(frozen=True)
class ExperimentView:
    experiment_id: str
    definition_sha256: str
    stage: str
    label: str
    unblinded: bool
    trials: list[TrialRow]
    outcomes: list[OutcomeRow]
    arms: list[GroupRow]
    arm_tasks: list[GroupRow]
    pooled_full_pass: dict[str, int] | str
    delivered_bytes_median: dict[str, float | None]
    comparisons: list[ComparisonRow]
    contrasts: list[str]


def experiment_view(store: EvidenceStore, experiment_id: str) -> ExperimentView:
    summary = summarize(store, experiment_id)
    unblinded = summary.unblinded

    outcomes = trial_outcomes(store, experiment_id)
    allocation = store.definition(experiment_id).definition.assignment.allocation

    def blind_missing(arm: str, task: str | None) -> list[str]:
        # The engine's list names each unresolved slot with its outcome reasons; before unblinding, a slot whose
        # outcome comes from verdicts is reduced to one statement (#29 D9). Slots no trial fills, and outcomes that
        # follow from a trial's state, are not verdict-derived.
        def matches(arm_id: str, task_id: str) -> bool:
            return arm_id == arm and (task is None or task_id == task)

        counted = [o for o in outcomes if o.counted and matches(o.arm, o.task)]
        filled = {o.allocation_order for o in counted}
        missing = [f"slot {s.order}: no trial fills it" for s in allocation if matches(s.arm, s.task) and s.order not in filled]
        missing += [f"slot {o.allocation_order}: {'; '.join(o.reasons)}" for o in counted if not _evaluated(o) and o.full_pass == "missing"]
        if any(_evaluated(o) for o in counted):
            missing.append(f"slots evaluated from verdicts: {WITHHELD}")
        return missing

    def group(g: Any) -> GroupRow:
        return GroupRow(
            arm=g.arm,
            strategy=g.strategy.value,
            task=g.task,
            slots=g.slots,
            attempts=g.attempts,
            states=dict(g.states),
            full_pass=dict(g.full_pass) if unblinded else WITHHELD,
            gates=dict(g.gates) if unblinded else WITHHELD,
            reported=dict(g.reported) if unblinded else WITHHELD,
            initial_bytes=list(g.initial_bytes),
            delivered_bytes=list(g.delivered_bytes),
            wall_clock_seconds=list(g.wall_clock_seconds),
            missing=list(g.missing) if unblinded else blind_missing(g.arm, g.task),
        )

    manifest = store.manifest(experiment_id)
    return ExperimentView(
        experiment_id=experiment_id,
        definition_sha256=manifest.definition_sha256,
        stage=summary.stage,
        label=summary.label,
        unblinded=unblinded,
        trials=[_trial_row(store, experiment_id, t.trial_id) for t in store.trials(experiment_id)],
        outcomes=[
            OutcomeRow(o.trial_id, o.allocation_order, o.arm, o.task, o.state.value, o.counted, _full_pass(o.full_pass, o.state, unblinded))
            for o in outcomes
        ],
        arms=[group(g) for g in summary.arms],
        arm_tasks=[group(g) for g in summary.arm_tasks],
        pooled_full_pass=dict(summary.pooled_full_pass) if unblinded else WITHHELD,
        delivered_bytes_median=dict(summary.delivered_bytes_median),
        comparisons=[
            ComparisonRow(
                c.treatment.value,
                c.reference.value,
                c.label,
                c.may_report,
                list(c.reasons) if unblinded else _blind_reasons(store, experiment_id, outcomes, c.treatment, c.reference, c.reasons),
            )
            for c in comparison_eligibility(store, experiment_id)
        ],
        contrasts=[f"{t.value} vs {r.value}" for t, r in CONTRASTS],
    )


def _blind_reasons(
    store: EvidenceStore, experiment_id: str, outcomes: list[TrialOutcome], treatment: Strategy, reference: Strategy, reasons: list[str]
) -> list[str]:
    """A comparison's reasons before unblinding, without the arm results that verdicts decide (#29 D9).

    Whether an arm "has no evaluated outcome" depends on its trials' verdicts when any of them is evaluated from
    verdicts; that reason is then reduced to a statement that it is withheld. Every other reason (the definition's
    margins, unblinding, a missing observation) comes from the definition and the run's own evidence, and stays.
    """
    definition = store.definition(experiment_id).definition
    blind = list(reasons)
    statements = []
    for strategy in (treatment, reference):
        arm = definition.arm(strategy)
        if any(_evaluated(o) for o in outcomes if o.counted and o.arm == arm.id):
            # Removed whether or not it is present, and stated at the end either way: its presence would tell.
            blind = [r for r in blind if r != f"arm {arm.id} ({strategy.value}) has no evaluated outcome"]
            statements.append(f"arm {arm.id} ({strategy.value}): whether it has an evaluated outcome is {WITHHELD}")
    return blind + statements


# Evaluation status


@dataclass(frozen=True)
class LabelRow:
    label: str
    in_audit_sample: bool
    packets: list[str]
    verdicts: list[str]
    audited: bool
    pending_triggers: list[str]


@dataclass(frozen=True)
class EvaluationView:
    experiment_id: str
    planned: bool
    created_by: str | None
    audit_size: int | None
    check_time_limits: dict[str, int]
    excluded: list[str]
    labels: list[LabelRow]
    unblinded: bool
    unblinding: str | None


def evaluation_view(store: EvidenceStore, experiment_id: str) -> EvaluationView:
    evaluation = Evaluation(store, experiment_id)
    unblinding = evaluation.unblinding()
    if not evaluation.has_plan():
        return EvaluationView(experiment_id, False, None, None, {}, [], [], unblinding is not None, None)
    plan = evaluation.plan()
    audited = {a.label for a in evaluation.audits()}
    rows = []
    for label in plan.labels:
        kinds: tuple[PassKind, ...] = ("blinded", "evidence_role")
        rows.append(
            LabelRow(
                label=label,
                in_audit_sample=label in plan.audit_sample,
                packets=[k for k in kinds if evaluation.packet(label, k) is not None],
                verdicts=[k for k in kinds if evaluation.verdict(label, k) is not None],
                audited=label in audited,
                pending_triggers=[f"{k}: {t}" for k in kinds for t in evaluation.pending_triggers(label, k)],
            )
        )
    return EvaluationView(
        experiment_id=experiment_id,
        planned=True,
        created_by=plan.created_by,
        audit_size=plan.audit_size,
        check_time_limits=dict(plan.check_time_limits),
        excluded=[f"{e.trial_id} ({e.state.value}): {e.reason}" for e in plan.excluded],
        labels=rows,
        unblinded=unblinding is not None,
        unblinding=None
        if unblinding is None
        else f"by {unblinding.unblinded_by} at {unblinding.recorded_at.isoformat()} under {unblinding.authority}",
    )


# Serialization


def to_data(value: Any) -> Any:
    """A view as plain JSON data: identities, times and enumerations as strings."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_data(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {str(to_data(k)): to_data(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_data(v) for v in value]
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, enum.Enum):
        return value.value
    return value

