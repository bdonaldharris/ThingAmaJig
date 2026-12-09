"""Reference experiment definition contract (schema version 1).

The contract captures the conditions that the accepted #29 methodology freezes
before launch (revised R1), using Pydantic models in strict mode (#30 R30-2).
Every field is required: an absent condition is written explicitly as ``null``
or as an ``unavailable`` value, never left out and never defaulted.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

__all__ = [
    "SCHEMA_VERSION",
    "Arm",
    "DefinitionError",
    "Dimension",
    "ExperimentDefinition",
    "LoadedDefinition",
    "MaterialRef",
    "Strategy",
    "Unavailable",
    "load_definition",
    "parse_definition",
]

SCHEMA_VERSION: Literal[1] = 1

Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
CommitId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}([0-9a-f]{24})?$")]
Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
Text = Annotated[str, StringConstraints(min_length=1)]


class DefinitionError(Exception):
    """A definition, or a material it references, failed validation.

    ``problems`` names each gap or mismatch found.
    """

    def __init__(self, problems: list[str] | tuple[str, ...]) -> None:
        self.problems = tuple(problems)
        super().__init__("invalid experiment definition:\n" + "\n".join(f"- {p}" for p in self.problems))


class _Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Unavailable(_Contract):
    """A condition that cannot be observed, with the reason (#29 item 5)."""

    unavailable: Text


class MaterialRef(_Contract):
    """A file, relative to the definition's directory, frozen by its SHA-256."""

    path: Text
    sha256: Sha256


class Strategy(StrEnum):
    """The three loading strategies (#29 D2)."""

    FULL = "full"
    AGENT_SELECTED = "agent_selected"
    RULE_BASED = "rule_based"


class Dimension(StrEnum):
    """The four rubric dimensions (#29 item 6, from Issue #6)."""

    FUNCTIONAL_CORRECTNESS = "functional_correctness"
    TESTS_AND_DOCUMENTATION = "tests_and_documentation"
    SCOPE_AND_ISOLATION = "scope_and_isolation"
    EVIDENCE_AND_ROLE_BOUNDARIES = "evidence_and_role_boundaries"


class Estimand(_Contract):
    id: Identifier
    role: Literal["primary", "key_secondary", "secondary"]
    description: Text


class AnalysisPlan(_Contract):
    reference: Text


class SkillSource(_Contract):
    """The one pinned skill revision all materials derive from (#29 D3)."""

    repository: Text
    revision: CommitId


class Baseline(_Contract):
    """The pinned baseline commit and its immutable snapshot fixture (#29 D4)."""

    repository: Text
    commit: CommitId
    fixture: MaterialRef


class Module(_Contract):
    id: Identifier
    material: MaterialRef


class Phase(_Contract):
    name: Identifier
    modules: Annotated[tuple[Identifier, ...], Field(min_length=1)]


class PhaseRule(_Contract):
    """The Arm C phase-gated delivery rule (#29 D14), frozen with the materials."""

    phases: Annotated[tuple[Phase, ...], Field(min_length=1)]
    trigger: MaterialRef


class Arm(_Contract):
    """One treatment arm and its frozen materials (#29 item 2)."""

    id: Identifier
    strategy: Strategy
    full_text: MaterialRef | None
    foundation: MaterialRef | None
    index: MaterialRef | None
    modules: tuple[Module, ...] | None
    phase_rule: PhaseRule | None

    @model_validator(mode="after")
    def _materials_match_strategy(self) -> Arm:
        problems: list[str] = []
        progressive = ("foundation", "index", "modules")
        if self.strategy is Strategy.FULL:
            if self.full_text is None:
                problems.append("full_text is required for the full strategy")
            problems += [f"{name} must be null for the full strategy" for name in (*progressive, "phase_rule") if getattr(self, name) is not None]
        else:
            if self.full_text is not None:
                problems.append("full_text must be null for a progressive strategy")
            problems += [f"{name} is required for a progressive strategy" for name in progressive if getattr(self, name) is None]
            if self.modules is not None and not self.modules:
                problems.append("modules must not be empty")
            if self.strategy is Strategy.RULE_BASED and self.phase_rule is None:
                problems.append("phase_rule is required for the rule_based strategy")
            if self.strategy is Strategy.AGENT_SELECTED and self.phase_rule is not None:
                problems.append("phase_rule must be null for the agent_selected strategy")
        if problems:
            raise ValueError("; ".join(problems))
        return self


class Task(_Contract):
    """One frozen task (#29 item 3)."""

    id: Identifier
    source: Text
    task_text: MaterialRef
    acceptance_criteria: MaterialRef
    clarifications: MaterialRef | None
    check_suite: MaterialRef
    rubric: MaterialRef


class NonInferiorityMargins(_Contract):
    """Both margins apply to each progressive arm (#29 D6)."""

    failure_ratio: Annotated[float, Field(gt=1)]
    absolute_ceiling: Annotated[float, Field(gt=0, lt=1)]


class Multiplicity(_Contract):
    method: Literal["bonferroni"]
    alpha_one_sided: Annotated[float, Field(gt=0, lt=0.5)]


class QualityCriteria(_Contract):
    """The quality criteria recorded before the first comparative trial (#29 R3a)."""

    dimensions: Annotated[tuple[Dimension, ...], Field(min_length=1)]
    critical_gates: Annotated[tuple[Dimension, ...], Field(min_length=1)]
    margins: NonInferiorityMargins
    multiplicity: Multiplicity
    decision_rule: Text

    @model_validator(mode="after")
    def _gates_are_dimensions(self) -> QualityCriteria:
        if len(set(self.dimensions)) != len(self.dimensions):
            raise ValueError("dimensions must not repeat")
        unknown = [g.value for g in self.critical_gates if g not in self.dimensions]
        if unknown:
            raise ValueError(f"critical gates are not rubric dimensions: {', '.join(unknown)}")
        return self


class Allocation(_Contract):
    order: Annotated[int, Field(ge=1)]
    task: Identifier
    arm: Identifier


class Assignment(_Contract):
    """The randomized allocation, its seed and its planned order (#29 item 4)."""

    method: Literal["randomized_within_task_block"]
    seed: int
    allocation: Annotated[tuple[Allocation, ...], Field(min_length=1)]


class AgentRuntime(_Contract):
    name: Text
    version: Text


class Model(_Contract):
    identifier: Text
    revision: Text | Unavailable


class Budget(_Contract):
    time_seconds: Annotated[int, Field(ge=1)] | None
    turns: Annotated[int, Field(ge=1)] | None

    @model_validator(mode="after")
    def _has_a_limit(self) -> Budget:
        if self.time_seconds is None and self.turns is None:
            raise ValueError("a time or turn budget is required")
        return self


class Environment(_Contract):
    operating_system: Text
    dependencies: dict[Text, Text]


class Conditions(_Contract):
    """Conditions frozen and recorded per trial (#29 item 4)."""

    agent_runtime: AgentRuntime
    model: Model
    settings: dict[Text, Text]
    budget: Budget
    tool_permissions: tuple[Text, ...]
    environment: Environment


class Evaluator(_Contract):
    role: Text
    name: Text
    version: Text


class ExperimentDefinition(_Contract):
    """A reference skill-loading experiment, as frozen before launch."""

    schema_version: Literal[1]
    experiment_id: Identifier
    stage: Literal["A", "B"]
    question: Text
    estimands: Annotated[tuple[Estimand, ...], Field(min_length=1)]
    analysis_plan: AnalysisPlan
    source: SkillSource
    baseline: Baseline
    treatments: tuple[Arm, ...]
    tasks: Annotated[tuple[Task, ...], Field(min_length=1)]
    quality_criteria: QualityCriteria
    assignment: Assignment
    conditions: Conditions
    evaluators: Annotated[tuple[Evaluator, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _cross_references(self) -> ExperimentDefinition:
        problems = _treatment_problems(self.treatments)
        problems += _assignment_problems(self)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def arm(self, strategy: Strategy) -> Arm:
        """The one arm with ``strategy``."""
        return next(a for a in self.treatments if a.strategy is strategy)

    def material_refs(self) -> dict[str, MaterialRef]:
        """Every material the definition references, keyed by where it is used."""
        refs: dict[str, MaterialRef] = {"baseline.fixture": self.baseline.fixture}
        for arm in self.treatments:
            for name in ("full_text", "foundation", "index"):
                ref = getattr(arm, name)
                if ref is not None:
                    refs[f"treatments.{arm.id}.{name}"] = ref
            for module in arm.modules or ():
                refs[f"treatments.{arm.id}.modules.{module.id}"] = module.material
            if arm.phase_rule is not None:
                refs[f"treatments.{arm.id}.phase_rule.trigger"] = arm.phase_rule.trigger
        for task in self.tasks:
            for name in ("task_text", "acceptance_criteria", "clarifications", "check_suite", "rubric"):
                ref = getattr(task, name)
                if ref is not None:
                    refs[f"tasks.{task.id}.{name}"] = ref
        return refs


def _treatment_problems(arms: tuple[Arm, ...]) -> list[str]:
    problems: list[str] = []
    if len({a.id for a in arms}) != len(arms):
        problems.append("treatment arm ids must be unique")
    for strategy in Strategy:
        count = sum(a.strategy is strategy for a in arms)
        if count != 1:
            problems.append(f"treatments must include exactly one {strategy.value} arm (found {count})")
    if problems:
        return problems
    progressive = [a for a in arms if a.strategy is not Strategy.FULL]
    agent, rule = progressive if progressive[0].strategy is Strategy.AGENT_SELECTED else reversed(progressive)
    for name in ("foundation", "index"):
        if getattr(agent, name) != getattr(rule, name):
            problems.append(f"progressive arms must share the same {name} (#29 item 2)")
    for arm in progressive:
        ids = [m.id for m in arm.modules or ()]
        if len(set(ids)) != len(ids):
            problems.append(f"arm {arm.id}: module ids must be unique")
    if rule.phase_rule is not None:
        grouped = [m for phase in rule.phase_rule.phases for m in phase.modules]
        module_ids = {m.id for m in rule.modules or ()}
        unknown = sorted(set(grouped) - module_ids)
        if unknown:
            problems.append(f"arm {rule.id}: phase rule names unknown modules: {', '.join(unknown)}")
        repeated = sorted({m for m in grouped if grouped.count(m) > 1})
        if repeated:
            problems.append(f"arm {rule.id}: modules appear in more than one phase: {', '.join(repeated)}")
        ungrouped = sorted(module_ids - set(grouped))
        if ungrouped:
            problems.append(f"arm {rule.id}: modules are in no phase: {', '.join(ungrouped)}")
    return problems


def _assignment_problems(definition: ExperimentDefinition) -> list[str]:
    problems: list[str] = []
    task_ids = [t.id for t in definition.tasks]
    if len(set(task_ids)) != len(task_ids):
        problems.append("task ids must be unique")
    arm_ids = {a.id for a in definition.treatments}
    allocation = definition.assignment.allocation
    for slot in allocation:
        if slot.task not in task_ids:
            problems.append(f"allocation order {slot.order} names unknown task {slot.task!r}")
        if slot.arm not in arm_ids:
            problems.append(f"allocation order {slot.order} names unknown arm {slot.arm!r}")
    orders = sorted(slot.order for slot in allocation)
    if orders != list(range(1, len(allocation) + 1)):
        problems.append("allocation orders must run 1, 2, 3, ... without gaps or repeats")
    return problems


@dataclass(frozen=True)
class LoadedDefinition:
    """A validated definition with the exact bytes it was parsed from."""

    definition: ExperimentDefinition
    raw: bytes
    sha256: str
    base_dir: Path


# Top-level fields whose absence #30 requires naming as a missing condition.
_CONDITION_NAMES = {
    "baseline": "baseline",
    "treatments": "treatment",
    "assignment": "assignment",
    "quality_criteria": "quality criterion",
}


def parse_definition(raw: bytes, base_dir: Path) -> LoadedDefinition:
    """Validate a YAML definition from its exact bytes.

    YAML is parsed with safe loading only, and a repeated mapping key is refused. Raises ``DefinitionError`` naming
    every gap found.
    """
    try:
        data = yaml.load(raw, Loader=_StrictSafeLoader)  # a SafeLoader subclass: plain data only
    except yaml.YAMLError as err:
        raise DefinitionError([f"not safe, valid YAML: {err}"]) from err
    if not isinstance(data, dict):
        raise DefinitionError(["the definition must be a YAML mapping"])
    problems = _non_json_values(data, "")
    if problems:
        raise DefinitionError(problems)
    try:
        # Validate in JSON mode: YAML sequences become tuples and strings become
        # enum members, while strict mode still refuses every other conversion.
        definition = ExperimentDefinition.model_validate_json(json.dumps(data, allow_nan=False))
    except ValidationError as err:
        raise DefinitionError(_describe(err)) from err
    return LoadedDefinition(
        definition=definition,
        raw=raw,
        sha256=hashlib.sha256(raw).hexdigest(),
        base_dir=base_dir,
    )


class _StrictSafeLoader(yaml.SafeLoader):
    """Safe loading that refuses a repeated mapping key instead of keeping the last value."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[object, object]:
        self.flatten_mapping(node)
        seen: set[str] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if isinstance(key, str):
                if key in seen:
                    raise yaml.constructor.ConstructorError(
                        "while constructing a mapping", node.start_mark, f"found duplicate key {key!r}", key_node.start_mark
                    )
                seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_definition(path: Path) -> LoadedDefinition:
    """Read and validate the definition at ``path``, keeping its exact bytes."""
    return parse_definition(path.read_bytes(), path.parent)


def _non_json_values(value: object, loc: str) -> list[str]:
    """Name values YAML produced that JSON cannot carry unchanged, such as dates."""
    where = loc or "definition"
    if isinstance(value, dict):
        problems: list[str] = []
        for key, item in value.items():
            if not isinstance(key, str):
                problems.append(f"{where}: mapping keys must be strings, found {key!r}")
            else:
                problems += _non_json_values(item, f"{loc}.{key}" if loc else key)
        return problems
    if isinstance(value, list):
        return [p for i, item in enumerate(value) for p in _non_json_values(item, f"{loc}.{i}")]
    if value is None or isinstance(value, (str, bool, int)):
        return []
    if isinstance(value, float):
        return [] if math.isfinite(value) else [f"{where}: must be a finite number"]
    return [f"{where}: {type(value).__name__} values are not allowed; quote the value as a string"]


def _describe(err: ValidationError) -> list[str]:
    problems: list[str] = []
    for item in err.errors():
        loc = ".".join(str(part) for part in item["loc"])
        if item["type"] == "missing":
            name = _CONDITION_NAMES.get(loc)
            if name is not None:
                problems.append(f"missing required {name}: {loc}")
            else:
                problems.append(f"missing required field: {loc}")
        else:
            problems.append(f"{loc or 'definition'}: {item['msg'].removeprefix('Value error, ')}")
    return problems
