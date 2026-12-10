"""Run-plan contract (schema version 1), bound to a maintainer authorization by SHA-256 (#41 R41-9).

A run plan names exactly which trials of a recorded experiment may run, with their budgets and the protected
history that must not change. The operator supplies the plan file and, separately, the SHA-256 digest of the plan
the maintainer authorized. The engine refuses the plan unless its exact bytes have that digest.

The digest proves which plan is being run. It does not prove that anyone authorized it: the authorization
reference recorded with a run is the operator's assertion (R41-9). Plans are validated like experiment
definitions: safe YAML that refuses repeated keys, then a strict Pydantic model in JSON mode.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from thingamajig.definition import (
    CommitId,
    ExperimentDefinition,
    Identifier,
    Sha256,
    Text,
    _describe,
    _non_json_values,
    _StrictSafeLoader,
)

__all__ = [
    "MAX_STAGE_A_REPLACEMENTS",
    "LoadedRunPlan",
    "RunPlan",
    "RunPlanError",
    "load_run_plan",
    "parse_run_plan",
    "plan_problems",
]

# #29 D15: at most 12 replacement attempts across Stage A, and at most one per planned trial.
MAX_STAGE_A_REPLACEMENTS = 12

HttpsUrl = Annotated[str, StringConstraints(pattern=r"^https://[^\s]+$")]
RefName = Annotated[str, StringConstraints(pattern=r"^(HEAD|refs/[^\s]+)$")]


class RunPlanError(Exception):
    """A run plan was refused. ``problems`` names each reason."""

    def __init__(self, problems: list[str] | tuple[str, ...]) -> None:
        self.problems = tuple(problems)
        super().__init__("run plan refused:\n" + "\n".join(f"- {p}" for p in self.problems))


class _Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class PlanExperiment(_Contract):
    """The recorded experiment the plan runs, identified by its digests."""

    experiment_id: Identifier
    definition_sha256: Sha256
    materials: dict[Text, Sha256]


class PlanSlot(_Contract):
    """One authorized trial slot: an allocation order of the experiment, with its task and arm."""

    order: Annotated[int, Field(ge=1)]
    task: Identifier
    arm: Identifier


class Subject(_Contract):
    repository: Text
    baseline_commit: CommitId


class Budgets(_Contract):
    """Execution and retry budgets. Each is a ceiling the runner enforces."""

    trial_time_seconds: Annotated[int, Field(ge=1)]
    max_turns: Annotated[int, Field(ge=1)] | None
    max_attempts: Annotated[int, Field(ge=1)]
    max_replacements: Annotated[int, Field(ge=0, le=MAX_STAGE_A_REPLACEMENTS)]


class ProtectedRepository(_Contract):
    """A protected repository and the commit each listed ref must point at.

    With ``exact``, the remote must list exactly these refs, so an added branch or tag is also a change.
    """

    url: Text
    exact: bool
    refs: Annotated[dict[RefName, CommitId], Field(min_length=1)]


class ProtectedArchive(_Contract):
    url: HttpsUrl
    sha256: Sha256


class Protected(_Contract):
    repositories: Annotated[tuple[ProtectedRepository, ...], Field(min_length=1)]
    archives: Annotated[tuple[ProtectedArchive, ...], Field(min_length=1)]


class RunPlan(_Contract):
    """The trials a maintainer authorized, with their budgets and protected history."""

    schema_version: Literal[1]
    plan_id: Identifier
    authorization: Text
    experiment: PlanExperiment
    slots: Annotated[tuple[PlanSlot, ...], Field(min_length=1)]
    subject: Subject
    budgets: Budgets
    protected: Protected

    @model_validator(mode="after")
    def _consistent(self) -> RunPlan:
        problems: list[str] = []
        orders = [s.order for s in self.slots]
        if len(set(orders)) != len(orders):
            problems.append("slot orders must not repeat")
        if self.budgets.max_attempts < len(self.slots):
            problems.append(f"budgets.max_attempts ({self.budgets.max_attempts}) is less than the {len(self.slots)} slots")
        urls = [r.url for r in self.protected.repositories]
        if len(set(urls)) != len(urls):
            problems.append("protected repositories must not repeat")
        if problems:
            raise ValueError("; ".join(problems))
        return self


@dataclass(frozen=True)
class LoadedRunPlan:
    """A validated plan with the exact bytes it was parsed from."""

    plan: RunPlan
    raw: bytes
    sha256: str


def parse_run_plan(raw: bytes, expected_sha256: str) -> LoadedRunPlan:
    """Validate a plan from its exact bytes, refusing it unless they have the authorized digest.

    The digest is checked first, so a modified plan is refused before its content is read.
    """
    actual = hashlib.sha256(raw).hexdigest()
    if not hmac.compare_digest(actual, expected_sha256.strip().lower()):
        raise RunPlanError([f"plan digest {actual} does not match the authorized digest {expected_sha256!r}"])
    try:
        data = yaml.load(raw, Loader=_StrictSafeLoader)  # a SafeLoader subclass: plain data only
    except yaml.YAMLError as err:
        raise RunPlanError([f"not safe, valid YAML: {err}"]) from err
    if not isinstance(data, dict):
        raise RunPlanError(["the run plan must be a YAML mapping"])
    problems = _non_json_values(data, "")
    if problems:
        raise RunPlanError(problems)
    try:
        plan = RunPlan.model_validate_json(json.dumps(data, allow_nan=False))
    except ValidationError as err:
        raise RunPlanError(_describe(err)) from err
    return LoadedRunPlan(plan=plan, raw=raw, sha256=actual)


def load_run_plan(path: Path, expected_sha256: str) -> LoadedRunPlan:
    """Read and validate the plan at ``path`` against the operator-supplied authorized digest."""
    return parse_run_plan(path.read_bytes(), expected_sha256)


def plan_problems(
    plan: RunPlan,
    *,
    definition: ExperimentDefinition,
    definition_sha256: str,
    materials: dict[str, str],
) -> list[str]:
    """Name every way the plan disagrees with the recorded experiment it claims to run."""
    problems: list[str] = []
    if plan.experiment.experiment_id != definition.experiment_id:
        problems.append(f"plan names experiment {plan.experiment.experiment_id!r}, not {definition.experiment_id!r}")
    if plan.experiment.definition_sha256 != definition_sha256:
        problems.append("plan definition digest does not match the recorded definition")
    if plan.experiment.materials != materials:
        differing = sorted(set(plan.experiment.materials.items()) ^ set(materials.items()))
        problems.append(f"plan material digests do not match the recorded manifest: {', '.join(k for k, _ in differing)}")
    allocation = {slot.order: slot for slot in definition.assignment.allocation}
    for slot in plan.slots:
        recorded = allocation.get(slot.order)
        if recorded is None:
            problems.append(f"slot {slot.order} is not an allocation order of the experiment")
        elif (recorded.task, recorded.arm) != (slot.task, slot.arm):
            problems.append(
                f"slot {slot.order} names task {slot.task!r} and arm {slot.arm!r}; "
                f"the allocation has task {recorded.task!r} and arm {recorded.arm!r}"
            )
    baseline = definition.baseline
    if (plan.subject.repository, plan.subject.baseline_commit) != (baseline.repository, baseline.commit):
        problems.append("plan subject and baseline do not match the experiment's pinned baseline")
    if definition.stage != "A" and plan.budgets.max_replacements:
        problems.append("replacement budgets are defined only for Stage A (#29 D15)")
    return problems
