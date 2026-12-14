"""Evaluated outcomes, per-arm and per-task summaries, comparison eligibility and the trial trace
(#42; #29 items 5 to 8, C7, C9; R42-1, R42-3).

Every function here reads stored evidence and returns a value; none writes, and none
invokes an agent, so re-evaluating is agent-free (#42 AC6). Nothing here computes an
interval, a test or a non-inferiority decision: that analysis is deferred (R42-1).

Counting follows #29 D8:
- a ``failed`` trial (agent failure or timeout) is a quality failure;
- an ``infrastructure-failed`` trial is an attempt, and its replacement fills its slot;
- a cancelled, interrupted, unstarted or unevaluated trial, and an unknown verdict, is
  missing or unknown, with its reason, and never imputed.

A full quality pass needs every critical gate to pass (R42-3). The other dimensions are
reported and never change the outcome. A pending adjudication makes only the dimensions it
concerns unknown; every other verdict stands.
"""

from __future__ import annotations

import statistics
import uuid
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from thingamajig.definition import Allocation, Dimension, ExperimentDefinition, Strategy
from thingamajig.evaluation import Evaluation, Verdict
from thingamajig.evidence import EvidenceStore, EvidenceStoreError, TrialRecord, TrialState

__all__ = [
    "CONTRASTS",
    "Comparison",
    "GroupSummary",
    "Summary",
    "TrialOutcome",
    "TrialTrace",
    "comparison_eligibility",
    "summarize",
    "trace_trial",
    "trial_outcomes",
]

Outcome = Literal["pass", "fail", "unknown", "missing"]

# The predeclared contrasts (#29 D7): two primary, one secondary.
CONTRASTS: tuple[tuple[Strategy, Strategy], ...] = (
    (Strategy.AGENT_SELECTED, Strategy.FULL),
    (Strategy.RULE_BASED, Strategy.FULL),
    (Strategy.RULE_BASED, Strategy.AGENT_SELECTED),
)

WALL_CLOCK = "wall_clock_seconds"


@dataclass(frozen=True)
class TrialOutcome:
    """One trial's evaluated outcome. ``counted`` is true for the trial that fills its allocation slot."""

    trial_id: uuid.UUID
    allocation_order: int
    arm: str
    task: str
    state: TrialState
    counted: bool
    label: str | None
    gates: dict[Dimension, Verdict | None]
    reported: dict[Dimension, Verdict | None]
    full_pass: Outcome
    reasons: list[str]


@dataclass(frozen=True)
class GroupSummary:
    """Counts and per-trial values for one arm, or one arm and task (C9). Descriptive only."""

    arm: str
    strategy: Strategy
    task: str | None
    slots: int
    attempts: int
    states: dict[str, int]
    full_pass: dict[str, int]
    gates: dict[str, dict[str, int]]
    reported: dict[str, dict[str, int]]
    initial_bytes: list[int]
    delivered_bytes: list[int]
    wall_clock_seconds: list[float]
    missing: list[str]


@dataclass(frozen=True)
class Summary:
    """One experiment's summary. Stage A is exploratory; experiments are never combined (#29 D7)."""

    experiment_id: str
    stage: Literal["A", "B"]
    label: Literal["exploratory", "confirmatory"]
    unblinded: bool
    arms: list[GroupSummary]
    arm_tasks: list[GroupSummary]
    pooled_full_pass: dict[str, int]
    delivered_bytes_median: dict[str, float | None]


@dataclass(frozen=True)
class Comparison:
    """Whether one contrast may be reported, and if not, every reason it is withheld (#42 AC4)."""

    treatment: Strategy
    reference: Strategy
    label: Literal["exploratory", "confirmatory"]
    may_report: bool
    reasons: list[str]


@dataclass(frozen=True)
class TrialTrace:
    """One trial's evidence, from its definition to its evaluated outcome, with every gap stated (#42 AC7)."""

    experiment_id: str
    trial_id: uuid.UUID
    definition_sha256: str
    stage: str
    task: str
    arm: str
    allocation_order: int
    replaces: uuid.UUID | None
    replaced_by: list[uuid.UUID]
    states: list[str]
    deliveries: int
    initial_bytes: int
    delivered_bytes: int
    measurements: dict[str, int | float | str]
    output_patch_sha256: str | None
    checks: list[str]
    interventions: list[str] | None
    label: str | None
    packets: list[str]
    verdicts: list[str]
    audit: list[str]
    adjudications: list[str]
    unblinded: bool
    outcome: TrialOutcome
    gaps: list[str] = field(default_factory=list)


def trial_outcomes(store: EvidenceStore, experiment_id: str) -> list[TrialOutcome]:
    """Every trial's outcome, in allocation order and then creation order."""
    evaluation = Evaluation(store, experiment_id)
    definition = evaluation.definition
    trials = store.trials(experiment_id)
    counted = _counted_trials(store, experiment_id, trials)
    outcomes = [_outcome(store, evaluation, definition, t, t.trial_id in counted) for t in trials]
    return sorted(outcomes, key=lambda o: o.allocation_order)


def summarize(store: EvidenceStore, experiment_id: str) -> Summary:
    """Per-arm and per-arm-and-task counts and values for one experiment (C9).

    Refuses a trial whose stage differs from the experiment's, so Stage A and Stage B are never combined.
    """
    evaluation = Evaluation(store, experiment_id)
    definition = evaluation.definition
    trials = store.trials(experiment_id)
    for trial in trials:
        if trial.stage != definition.stage:
            raise EvidenceStoreError(f"trial {trial.trial_id} is stage {trial.stage}, not {definition.stage}")
    outcomes = trial_outcomes(store, experiment_id)
    slots = definition.assignment.allocation
    strategy = {a.id: a.strategy for a in definition.treatments}
    arms = [_group(store, experiment_id, arm.id, strategy[arm.id], None, outcomes, slots) for arm in definition.treatments]
    arm_tasks = [
        _group(store, experiment_id, arm.id, strategy[arm.id], task.id, outcomes, slots)
        for arm in definition.treatments
        for task in definition.tasks
        if any(s.arm == arm.id and s.task == task.id for s in slots)
    ]
    pooled = Counter(o.full_pass for o in outcomes if o.counted)
    missing_slots = len(slots) - sum(1 for o in outcomes if o.counted)
    return Summary(
        experiment_id=experiment_id,
        stage=definition.stage,
        label=_label(definition),
        unblinded=evaluation.unblinding() is not None,
        arms=arms,
        arm_tasks=arm_tasks,
        pooled_full_pass={k: pooled[k] + (missing_slots if k == "missing" else 0) for k in ("pass", "fail", "unknown", "missing")},
        delivered_bytes_median={g.arm: statistics.median(g.delivered_bytes) if g.delivered_bytes else None for g in arms},
    )


def comparison_eligibility(store: EvidenceStore, experiment_id: str) -> list[Comparison]:
    """For each predeclared contrast, whether it may be reported, with every reason it is withheld.

    A comparison is withheld when the stored definition lacks a margin or the decision rule, when unblinding
    is not recorded, when an arm has no evaluated outcome, or when a counted trial lacks a required
    observation (#29 item 5): initial bytes, mediated delivered bytes (arms B and C), check results (a pass or fail, not only errors),
    the patch, elapsed time and the interventions report.
    """
    evaluation = Evaluation(store, experiment_id)
    definition = evaluation.definition
    outcomes = trial_outcomes(store, experiment_id)
    shared = _definition_reasons(definition)
    if evaluation.unblinding() is None:
        shared.append("unblinding is not recorded: initial verdicts are incomplete or the mapping is still held")
    comparisons: list[Comparison] = []
    for treatment, reference in CONTRASTS:
        reasons = list(shared)
        for strategy in (treatment, reference):
            arm = definition.arm(strategy)
            counted = [o for o in outcomes if o.counted and o.arm == arm.id]
            if not any(o.full_pass in ("pass", "fail") for o in counted):
                reasons.append(f"arm {arm.id} ({strategy.value}) has no evaluated outcome")
            for o in counted:
                if o.state in (TrialState.COMPLETED, TrialState.FAILED):
                    reasons += [
                        f"trial {o.trial_id} (arm {arm.id}) lacks {gap}"
                        for gap in _missing_observations(store, evaluation, o, strategy)
                    ]
        comparisons.append(
            Comparison(
                treatment=treatment,
                reference=reference,
                label=_label(definition),
                may_report=not reasons,
                reasons=reasons,
            )
        )
    return comparisons


def trace_trial(store: EvidenceStore, experiment_id: str, trial_id: uuid.UUID) -> TrialTrace:
    """Trace one trial from its definition to its evaluated outcome, stating every gap."""
    evaluation = Evaluation(store, experiment_id)
    loaded = store.definition(experiment_id)
    trial = store.trial(experiment_id, trial_id)
    outcome = next(o for o in trial_outcomes(store, experiment_id) if o.trial_id == trial_id)
    gaps: list[str] = []
    deliveries = store.deliveries(experiment_id, trial_id)
    initial = sum(e.bytes or 0 for e in deliveries if e.kind == "delivery" and e.trigger == "initial")
    measurements = {m.name: (m.value if m.value is not None else f"unavailable: {m.unavailable_reason}") for m in store.measurements(experiment_id, trial_id)}
    output = store.output(experiment_id, trial_id)
    checks = evaluation.checks(trial_id)
    interventions = evaluation.interventions(trial_id)
    label = evaluation.label_for(trial_id)
    packets = [k for k in ("blinded", "evidence_role") if label is not None and evaluation.packet(label, k) is not None]
    verdicts = [f"{v.pass_kind}: {_verdict_text(v.verdicts)}" for v in evaluation.verdicts() if v.label == label]
    audits = [f"{a.auditor}: {_verdict_text(a.verdicts)}" for a in evaluation.audits() if a.label == label]
    adjudications = [
        f"{a.pass_kind} by {a.adjudicator}: {_verdict_text(a.dispositions)}" for a in evaluation.adjudications() if a.label == label
    ]
    replaced_by = [t.trial_id for t in store.trials(experiment_id) if t.lineage.replaces == trial_id]

    if outcome.state in (TrialState.COMPLETED, TrialState.FAILED):
        strategy = next(a.strategy for a in loaded.definition.treatments if a.id == trial.arm)
        gaps += _missing_observations(store, evaluation, outcome, strategy)
    if not evaluation.has_plan():
        gaps.append("no evaluation plan is recorded")
    elif label is None:
        exclusion = next((e for e in evaluation.plan().excluded if e.trial_id == trial_id), None)
        gaps.append(f"no review packet: {exclusion.reason if exclusion else 'the trial postdates the evaluation plan'}")
    else:
        if "blinded" not in packets:
            gaps.append("the blinded packet is not built")
        if not any(v.startswith("blinded:") for v in verdicts):
            gaps.append("no initial blinded verdict")
        if label in evaluation.plan().audit_sample and not audits:
            gaps.append("selected for audit, but not yet audited")
        for kind in ("blinded", "evidence_role"):
            pending = evaluation.pending_triggers(label, kind)
            if pending:
                gaps.append(f"{kind} adjudication pending: {'; '.join(pending)}")
    if evaluation.unblinding() is None:
        gaps.append("unblinding is not recorded")
    gaps += [r for r in outcome.reasons if r not in gaps]
    return TrialTrace(
        experiment_id=experiment_id,
        trial_id=trial_id,
        definition_sha256=trial.definition_sha256,
        stage=trial.stage,
        task=trial.task,
        arm=trial.arm,
        allocation_order=trial.allocation_order,
        replaces=trial.lineage.replaces,
        replaced_by=replaced_by,
        states=[e.to_state.value for e in store.events(experiment_id, trial_id)],
        deliveries=len(deliveries),
        initial_bytes=initial,
        delivered_bytes=store.delivered_bytes(experiment_id, trial_id),
        measurements=measurements,
        output_patch_sha256=output.patch_sha256 if output else None,
        checks=[f"{c.check}: {c.outcome} (exit {c.exit_status})" + (f": {c.error}" if c.error else "") for c in checks],
        interventions=list(interventions.interventions) if interventions else None,
        label=label,
        packets=packets,
        verdicts=verdicts,
        audit=audits,
        adjudications=adjudications,
        unblinded=evaluation.unblinding() is not None,
        outcome=outcome,
        gaps=gaps,
    )


# Internals


def _label(definition: ExperimentDefinition) -> Literal["exploratory", "confirmatory"]:
    return "exploratory" if definition.stage == "A" else "confirmatory"


def _definition_reasons(definition: ExperimentDefinition) -> list[str]:
    criteria = definition.quality_criteria
    reasons: list[str] = []
    margins = getattr(criteria, "margins", None)
    if margins is None or getattr(margins, "failure_ratio", None) is None:
        reasons.append("the failure-ratio margin is missing from the definition")
    if margins is None or getattr(margins, "absolute_ceiling", None) is None:
        reasons.append("the absolute-ceiling margin is missing from the definition")
    if not getattr(criteria, "decision_rule", None):
        reasons.append("the decision rule is missing from the definition")
    if not getattr(criteria, "critical_gates", None):
        reasons.append("no critical gate is declared")
    return reasons


def _counted_trials(store: EvidenceStore, experiment_id: str, trials: list[TrialRecord]) -> set[uuid.UUID]:
    """For each allocation slot, the latest trial that is not an infrastructure failure (#29 D8, D15)."""
    counted: set[uuid.UUID] = set()
    by_order: dict[int, list[TrialRecord]] = {}
    for trial in trials:
        by_order.setdefault(trial.allocation_order, []).append(trial)
    for attempts in by_order.values():
        outcomes = [t for t in attempts if store.state(experiment_id, t.trial_id) is not TrialState.INFRASTRUCTURE_FAILED]
        if outcomes:
            counted.add(max(outcomes, key=lambda t: (t.created_at, str(t.trial_id))).trial_id)
    return counted


def _outcome(
    store: EvidenceStore, evaluation: Evaluation, definition: ExperimentDefinition, trial: TrialRecord, counted: bool
) -> TrialOutcome:
    state = store.state(trial.experiment_id, trial.trial_id)
    gates_declared = list(definition.quality_criteria.critical_gates)
    reported_declared = [d for d in definition.quality_criteria.dimensions if d not in gates_declared]
    label = evaluation.label_for(trial.trial_id)
    gates: dict[Dimension, Verdict | None] = dict.fromkeys(gates_declared)
    reported: dict[Dimension, Verdict | None] = dict.fromkeys(reported_declared)
    reasons: list[str] = []
    full: Outcome
    if state is TrialState.INFRASTRUCTURE_FAILED:
        full = "missing"
        reasons.append("an infrastructure-failed attempt; its slot is filled by a replacement or left missing (#29 D8)")
    elif state is TrialState.FAILED:
        full = "fail"
        reasons.append("agent failure or timeout counts as a quality failure (#29 D8)")
    elif state is not TrialState.COMPLETED:
        full = "missing"
        reasons.append(f"the trial is {state.value}: a missing outcome, not imputed (#29 D8)")
    elif label is None:
        full = "missing"
        reasons.append("the completed trial has no review packet" if evaluation.has_plan() else "no evaluation plan is recorded")
    else:
        final: dict[Dimension, Verdict] = {}
        for kind in ("blinded", "evidence_role"):
            verdicts = evaluation.final_verdicts(label, kind)
            pending = evaluation.pending_triggers(label, kind)
            if verdicts is None:
                continue
            if pending:
                reasons.append(f"{kind} adjudication pending: {'; '.join(pending)}")
                awaiting = evaluation.pending_dimensions(label, kind)
                verdicts = {d: ("unknown" if d in awaiting else v) for d, v in verdicts.items()}
            final.update(verdicts)
        gates = {d: final.get(d) for d in gates_declared}
        reported = {d: final.get(d) for d in reported_declared}
        if any(v == "fail" for v in gates.values()):
            full = "fail"
        elif all(v == "pass" for v in gates.values()):
            full = "pass"
        else:
            full = "unknown"
            unresolved = sorted(d.value for d, v in gates.items() if v != "pass")
            reasons.append(f"critical gates without a pass or fail: {', '.join(unresolved)}; not imputed (#29 D8)")
    if not counted and state is not TrialState.INFRASTRUCTURE_FAILED:
        reasons.append("not counted: another trial fills this allocation slot")
    return TrialOutcome(
        trial_id=trial.trial_id,
        allocation_order=trial.allocation_order,
        arm=trial.arm,
        task=trial.task,
        state=state,
        counted=counted,
        label=label,
        gates=gates,
        reported=reported,
        full_pass=full,
        reasons=reasons,
    )


def _group(
    store: EvidenceStore,
    experiment_id: str,
    arm: str,
    strategy: Strategy,
    task: str | None,
    outcomes: list[TrialOutcome],
    slots: tuple[Allocation, ...],
) -> GroupSummary:
    def matches(arm_id: str, task_id: str) -> bool:
        return arm_id == arm and (task is None or task_id == task)

    planned = [s for s in slots if matches(s.arm, s.task)]
    mine = [o for o in outcomes if matches(o.arm, o.task)]
    counted = [o for o in mine if o.counted]
    full = Counter(o.full_pass for o in counted)
    full["missing"] += len(planned) - len(counted)
    gates: dict[str, dict[str, int]] = {}
    reported: dict[str, dict[str, int]] = {}
    for target, attr in ((gates, "gates"), (reported, "reported")):
        for o in counted:
            for dimension, verdict in getattr(o, attr).items():
                bucket = target.setdefault(dimension.value, {"pass": 0, "fail": 0, "unknown": 0, "not_assessed": 0})
                bucket[verdict or "not_assessed"] += 1
    measured = [o for o in counted if o.state in (TrialState.COMPLETED, TrialState.FAILED)]
    initial = [_initial_bytes(store, experiment_id, o.trial_id) for o in measured]
    delivered = [store.delivered_bytes(experiment_id, o.trial_id) for o in measured]
    wall = [v for o in measured if (v := _wall_clock(store, experiment_id, o.trial_id)) is not None]
    filled = {o.allocation_order for o in counted}
    missing = [f"slot {s.order}: no trial fills it" for s in planned if s.order not in filled]
    missing += [f"slot {o.allocation_order}: {'; '.join(o.reasons)}" for o in counted if o.full_pass in ("missing", "unknown")]
    return GroupSummary(
        arm=arm,
        strategy=strategy,
        task=task,
        slots=len(planned),
        attempts=len(mine),
        states=dict(sorted(Counter(o.state.value for o in mine).items())),
        full_pass={k: full[k] for k in ("pass", "fail", "unknown", "missing")},
        gates=gates,
        reported=reported,
        initial_bytes=initial,
        delivered_bytes=delivered,
        wall_clock_seconds=wall,
        missing=missing,
    )


def _initial_bytes(store: EvidenceStore, experiment_id: str, trial_id: uuid.UUID) -> int:
    return sum(e.bytes or 0 for e in store.deliveries(experiment_id, trial_id) if e.kind == "delivery" and e.trigger == "initial")


def _wall_clock(store: EvidenceStore, experiment_id: str, trial_id: uuid.UUID) -> float | None:
    for m in store.measurements(experiment_id, trial_id):
        if m.name == WALL_CLOCK and isinstance(m.value, int | float):
            return float(m.value)
    return None


def _missing_observations(store: EvidenceStore, evaluation: Evaluation, outcome: TrialOutcome, strategy: Strategy) -> list[str]:
    """The required observations (#29 item 5) a completed or failed trial lacks."""
    experiment_id, trial_id = evaluation.experiment_id, outcome.trial_id
    deliveries = [e for e in store.deliveries(experiment_id, trial_id) if e.kind == "delivery"]
    gaps: list[str] = []
    if not any(e.trigger == "initial" for e in deliveries):
        gaps.append("initial bytes: no initial delivery is logged")
    if strategy is not Strategy.FULL and not deliveries:
        gaps.append("mediated delivered bytes: no delivery log")
    if store.output(experiment_id, trial_id) is None:
        gaps.append("the patch: no output was captured")
    if outcome.state is TrialState.COMPLETED:
        checks = evaluation.checks(trial_id)
        if not checks:
            gaps.append("check results: none recorded")
        elif all(c.outcome == "error" for c in checks):
            # R49-2; #29 D8: a check that could not run, or timed out, is missing evidence, never imputed.
            gaps.append("check results: only errors; the suite gave no pass or fail result")
    if _wall_clock(store, experiment_id, trial_id) is None:
        gaps.append(f"elapsed time: no {WALL_CLOCK} measurement with a value")
    if evaluation.interventions(trial_id) is None:
        gaps.append("interventions: no report recorded")
    return gaps


def _verdict_text(verdicts: dict[Dimension, Verdict]) -> str:
    return ", ".join(f"{d.value}={v}" for d, v in sorted(verdicts.items()))
