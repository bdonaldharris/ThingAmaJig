"""Portable local evidence store (schema version 1).

The store lives at an explicit directory outside any Git working tree (#30
R30-3). It never overwrites a file: records are created exclusively, and logs
are only appended to. Layout::

    <root>/store.json
    <root>/experiments/<experiment_id>/definition.yaml   exact approved bytes
    <root>/experiments/<experiment_id>/manifest.json     SHA-256 digests
    <root>/experiments/<experiment_id>/materials/<sha256>
    <root>/experiments/<experiment_id>/trials/<uuid>/trial.json
    <root>/experiments/<experiment_id>/trials/<uuid>/events.jsonl
    <root>/experiments/<experiment_id>/trials/<uuid>/measurements.jsonl
    <root>/experiments/<experiment_id>/trials/<uuid>/deliveries.jsonl     (#41)
    <root>/experiments/<experiment_id>/trials/<uuid>/runtime.jsonl        (#41)
    <root>/experiments/<experiment_id>/trials/<uuid>/transcript.jsonl     (#41)
    <root>/experiments/<experiment_id>/trials/<uuid>/output/output.json    (#41)
    <root>/experiments/<experiment_id>/trials/<uuid>/output/workspace.tar  (#41)
    <root>/experiments/<experiment_id>/trials/<uuid>/output/patch.diff     (#41)
    <root>/experiments/<experiment_id>/evaluation/...                     (#42)
    <root>/runs/<uuid>/plan.yaml                                          (#41)
    <root>/runs/<uuid>/run.json                                           (#41)
    <root>/runs/<uuid>/events.jsonl                                       (#41)
    <root>/run.lock                                                       (#41)

Trials are recorded one at a time by a single owner; concurrent writers are not
supported. A runner holds the exclusive run lock while it runs (#41 R41-3).

The #41 and #42 records are additive: every schema version 1 record Slice A wrote
stays valid and readable. ``thingamajig.evaluation`` owns the records under
``evaluation/`` and writes them through this store's write-once and append-only
methods.
"""

from __future__ import annotations

import fcntl
import hashlib
import os
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from thingamajig.definition import SCHEMA_VERSION, LoadedDefinition, load_definition
from thingamajig.materials import verify_materials

__all__ = [
    "TERMINAL_STATES",
    "DeliveryEvent",
    "EvidenceClass",
    "EvidenceStore",
    "EvidenceStoreError",
    "ExperimentManifest",
    "IsolationRecord",
    "MeasurementRecord",
    "OutputRecord",
    "RequestOutcome",
    "RunEvent",
    "RunRecord",
    "RuntimeEvent",
    "StateEvent",
    "TrialRecord",
    "TrialState",
]

Text = Annotated[str, StringConstraints(min_length=1)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
DetailValue = str | int | float | bool | None | list[str]
Clock = Callable[[], datetime]
IdFactory = Callable[[], uuid.UUID]


class EvidenceStoreError(Exception):
    """A store operation was refused, or stored evidence failed an integrity check."""


class TrialState(StrEnum):
    """Trial states (#30 R30-4)."""

    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    CANCELLED = "cancelled"
    INFRASTRUCTURE_FAILED = "infrastructure-failed"


TERMINAL_STATES = frozenset(
    {
        TrialState.COMPLETED,
        TrialState.FAILED,
        TrialState.INTERRUPTED,
        TrialState.CANCELLED,
        TrialState.INFRASTRUCTURE_FAILED,
    }
)

# planned -> running -> exactly one terminal state (#30 R30-4).
_ALLOWED: dict[TrialState, frozenset[TrialState]] = {
    TrialState.PLANNED: frozenset({TrialState.RUNNING}),
    TrialState.RUNNING: TERMINAL_STATES,
}


class EvidenceClass(StrEnum):
    """How a value was obtained (#29 item 5; #30 acceptance criteria)."""

    DIRECT_OBSERVATION = "direct_observation"
    ASSERTION = "assertion"
    ESTIMATE = "estimate"
    PROXY = "proxy"
    UNAVAILABLE = "unavailable"


class _Record(BaseModel):
    # JSON has no NaN or infinity; refusing them keeps every record readable.
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True, allow_inf_nan=False)


class _Logged(_Record):
    """A record appended to a JSON Lines log, numbered from 1."""

    seq: Annotated[int, Field(ge=1)]
    recorded_at: AwareDatetime


class StoreInfo(_Record):
    kind: Literal["thingamajig-evidence-store"]
    schema_version: Literal[1]


class ExperimentManifest(_Record):
    """SHA-256 digests of the stored definition and its materials."""

    schema_version: Literal[1]
    experiment_id: Text
    definition_sha256: Text
    materials: dict[Text, Text]
    recorded_at: AwareDatetime


class Lineage(_Record):
    """The infrastructure-failed trial this trial replaces, if any (#29 D8, D15)."""

    replaces: uuid.UUID | None


class TrialRecord(_Record):
    """A trial's identity and assignment. Written once; never changed."""

    schema_version: Literal[1]
    trial_id: uuid.UUID
    experiment_id: Text
    definition_sha256: Text
    stage: Literal["A", "B"]
    task: Text
    arm: Text
    allocation_order: Annotated[int, Field(ge=1)]
    lineage: Lineage
    created_at: AwareDatetime


class StateEvent(_Logged):
    """One state transition, appended to ``events.jsonl``."""

    kind: Literal["state"]
    from_state: TrialState | None
    to_state: TrialState
    note: str | None


class MeasurementRecord(_Logged):
    """One measurement with its evidence class and source (#29 item 5).

    An unavailable value is recorded as unavailable, with a reason, never as zero.
    """

    name: Text
    evidence_class: EvidenceClass
    value: int | float | str | None
    unit: str | None
    source: Text
    unavailable_reason: str | None

    @model_validator(mode="after")
    def _unavailable_has_no_value(self) -> MeasurementRecord:
        if self.evidence_class is EvidenceClass.UNAVAILABLE:
            if self.value is not None:
                raise ValueError("an unavailable measurement has no value")
            if not self.unavailable_reason:
                raise ValueError("an unavailable measurement needs a reason")
        else:
            if self.value is None:
                raise ValueError(f"a {self.evidence_class.value} measurement needs a value; record it as unavailable instead")
            if self.unavailable_reason is not None:
                raise ValueError("only an unavailable measurement has an unavailable_reason")
        return self


class RequestOutcome(StrEnum):
    """How the runner answered one delivery-channel request (#41 R41-10)."""

    ACCEPTED = "accepted"
    REPEATED = "repeated"
    REJECTED = "rejected"
    MALFORMED = "malformed"


class DeliveryEvent(_Logged):
    """One entry in a trial's delivery log, which is the direct observation of guidance delivery (#29 C3).

    - ``request``: a request reached the runner's socket, with how it was answered. A request is untrusted.
    - ``delivery``: the runner served one guidance material: written to the agent's prompt (``trigger`` is
      ``initial``) or to the delivery socket in answer to request ``request``.
    - ``confirmation``: the runtime's own output showed the served content reaching the agent.

    Delivered-byte totals are the sum of ``delivery`` events' ``bytes``; they are never stored separately.
    """

    kind: Literal["request", "delivery", "confirmation"]
    request: Annotated[int, Field(ge=1)] | None
    tool: str | None
    outcome: RequestOutcome | None
    reason: str | None
    peer_uid: int | None
    trigger: str | None
    material: str | None
    sha256: Sha256 | None
    bytes: Annotated[int, Field(ge=0)] | None
    source: str | None

    @model_validator(mode="after")
    def _fields_match_kind(self) -> DeliveryEvent:
        if self.kind == "request":
            if self.outcome is None or self.request is None:
                raise ValueError("a request event needs a request number and an outcome")
            if any(v is not None for v in (self.trigger, self.material, self.sha256, self.bytes)):
                raise ValueError("a request event carries no delivered content")
        else:
            if self.material is None or self.sha256 is None or self.bytes is None:
                raise ValueError(f"a {self.kind} event needs a material, its sha256 and its size")
            if self.outcome is not None:
                raise ValueError(f"a {self.kind} event has no request outcome")
            if self.kind == "delivery" and self.trigger is None:
                raise ValueError("a delivery event needs a trigger")
            if self.kind == "confirmation" and self.source is None:
                raise ValueError("a confirmation event needs its source")
        return self


class RuntimeEvent(_Logged):
    """Something the runner did or observed during a trial: preflight, launch, stop, cleanup (#41)."""

    kind: Text
    detail: dict[Text, DetailValue]


class IsolationRecord(_Record):
    """The isolation mechanism a run used, and its limits (#29 D10; #41 R41-7). Never called a sandbox."""

    mechanism: Literal["I-2"]
    description: Text
    os_user: Text
    platform: Text
    limits: Annotated[list[Text], Field(min_length=1)]


class OutputRecord(_Record):
    """A trial's captured output (#29 item 5, C5, item 9). Written once, after its files are verified."""

    schema_version: Literal[1]
    trial_id: uuid.UUID
    evidence_class: Literal[EvidenceClass.DIRECT_OBSERVATION]
    source: Text
    baseline_fixture_sha256: Sha256
    snapshot_sha256: Sha256
    snapshot_bytes: Annotated[int, Field(ge=0)]
    patch_sha256: Sha256
    patch_bytes: Annotated[int, Field(ge=0)]
    added: list[Text]
    modified: list[Text]
    deleted: list[Text]
    captured_at: AwareDatetime


class RunRecord(_Record):
    """One run of an authorized plan. Written once; never changed."""

    schema_version: Literal[1]
    run_id: uuid.UUID
    experiment_id: Text
    plan_id: Text
    plan_sha256: Sha256
    authorization: Text
    authorization_basis: Literal["operator-assertion"]
    isolation: IsolationRecord
    adapter: dict[Text, DetailValue]
    created_at: AwareDatetime


class RunEvent(_Logged):
    """One event of a run: gates, dispatches, escalations and the final summary."""

    kind: Text
    trial_id: uuid.UUID | None
    detail: dict[Text, DetailValue]


def _now() -> datetime:
    return datetime.now(UTC)


class EvidenceStore:
    """A write-once evidence store at an explicit directory."""

    def __init__(self, root: Path, *, clock: Clock = _now, new_id: IdFactory = uuid.uuid4) -> None:
        _refuse_git_working_tree(root)
        self.root = root
        self._clock = clock
        self._new_id = new_id

    @classmethod
    def create(cls, root: Path, *, clock: Clock = _now, new_id: IdFactory = uuid.uuid4) -> EvidenceStore:
        """Create a new store at ``root``, which must not exist or be empty."""
        _refuse_git_working_tree(root)
        root.mkdir(parents=True, exist_ok=True)
        if any(root.iterdir()):
            raise EvidenceStoreError(f"store directory is not empty: {root}")
        info = StoreInfo(kind="thingamajig-evidence-store", schema_version=SCHEMA_VERSION)
        _write_new(root / "store.json", _json(info))
        return cls(root, clock=clock, new_id=new_id)

    @classmethod
    def open(cls, root: Path, *, clock: Clock = _now, new_id: IdFactory = uuid.uuid4) -> EvidenceStore:
        """Open an existing store at ``root``."""
        store = cls(root, clock=clock, new_id=new_id)
        _read_model(root / "store.json", StoreInfo)
        return store

    # Experiments

    def record_experiment(self, definition_path: Path) -> ExperimentManifest:
        """Validate a definition and its materials, then store them exactly.

        Raises ``DefinitionError`` if validation fails, before anything is written.
        """
        loaded = load_definition(definition_path)
        contents = verify_materials(loaded)
        return self._store_experiment(loaded, contents)

    def _store_experiment(self, loaded: LoadedDefinition, contents: dict[str, bytes]) -> ExperimentManifest:
        experiment_id = loaded.definition.experiment_id
        final = self._experiment_dir(experiment_id)
        if final.exists():
            raise EvidenceStoreError(f"experiment already recorded: {experiment_id}")
        final.parent.mkdir(exist_ok=True)
        # Build the experiment beside its final place, then rename it into place,
        # so a failed write never leaves a partial experiment behind.
        building = final.with_name(f".{experiment_id}.{uuid.uuid4().hex}.building")
        (building / "materials").mkdir(parents=True)
        for digest, content in sorted(contents.items()):
            _write_new(building / "materials" / digest, content)
        _write_new(building / "definition.yaml", loaded.raw)
        manifest = ExperimentManifest(
            schema_version=SCHEMA_VERSION,
            experiment_id=experiment_id,
            definition_sha256=loaded.sha256,
            materials={where: ref.sha256 for where, ref in loaded.definition.material_refs().items()},
            recorded_at=self._clock(),
        )
        _write_new(building / "manifest.json", _json(manifest))
        (building / "trials").mkdir()
        os.rename(building, final)
        return manifest

    def experiments(self) -> list[ExperimentManifest]:
        """Every recorded experiment's manifest, by experiment identity. An experiment still being built is not listed."""
        directory = self.root / "experiments"
        if not directory.exists():
            return []
        found = [p.name for p in directory.iterdir() if not p.name.startswith(".") and (p / "manifest.json").exists()]
        return [self.manifest(name) for name in sorted(found)]

    def manifest(self, experiment_id: str) -> ExperimentManifest:
        return _read_model(self._experiment_dir(experiment_id) / "manifest.json", ExperimentManifest)

    def definition(self, experiment_id: str) -> LoadedDefinition:
        """Load the stored definition, checking it against its manifest digest."""
        expected = self.manifest(experiment_id).definition_sha256
        loaded = load_definition(self._experiment_dir(experiment_id) / "definition.yaml")
        if loaded.sha256 != expected:
            raise EvidenceStoreError(f"stored definition does not match its manifest digest: {experiment_id}")
        return loaded

    def material(self, experiment_id: str, sha256: str) -> bytes:
        """A stored material's exact bytes, checked against the digest it is stored under."""
        if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
            raise EvidenceStoreError(f"not a SHA-256 digest: {sha256!r}")
        content = _read_bytes(self._experiment_dir(experiment_id) / "materials" / sha256)
        if hashlib.sha256(content).hexdigest() != sha256:
            raise EvidenceStoreError(f"stored material does not match its digest: {sha256}")
        return content

    # Trials

    def create_trial(self, experiment_id: str, allocation_order: int, *, replaces: uuid.UUID | None = None) -> TrialRecord:
        """Create a planned trial for one allocation slot, with a new UUID and directory."""
        loaded = self.definition(experiment_id)
        slot = next((s for s in loaded.definition.assignment.allocation if s.order == allocation_order), None)
        if slot is None:
            raise EvidenceStoreError(f"experiment {experiment_id} has no allocation order {allocation_order}")
        if replaces is not None:
            self._check_replacement(experiment_id, replaces, allocation_order)
        record = TrialRecord(
            schema_version=SCHEMA_VERSION,
            trial_id=self._new_id(),
            experiment_id=experiment_id,
            definition_sha256=loaded.sha256,
            stage=loaded.definition.stage,
            task=slot.task,
            arm=slot.arm,
            allocation_order=allocation_order,
            lineage=Lineage(replaces=replaces),
            created_at=self._clock(),
        )
        directory = self._trial_dir(experiment_id, record.trial_id)
        try:
            directory.mkdir()
        except FileExistsError as err:
            raise EvidenceStoreError(f"trial directory already exists: {record.trial_id}") from err
        _write_new(directory / "trial.json", _json(record))
        self._append(directory / "events.jsonl", StateEvent, kind="state", from_state=None, to_state=TrialState.PLANNED, note=None)
        return record

    def _check_replacement(self, experiment_id: str, replaces: uuid.UUID, allocation_order: int) -> None:
        original = self.trial(experiment_id, replaces)
        if original.allocation_order != allocation_order:
            raise EvidenceStoreError(f"trial {replaces} has allocation order {original.allocation_order}, not {allocation_order}")
        state = self.state(experiment_id, replaces)
        if state is not TrialState.INFRASTRUCTURE_FAILED:
            raise EvidenceStoreError(f"only an infrastructure-failed trial can be replaced; {replaces} is {state.value}")

    def trial(self, experiment_id: str, trial_id: uuid.UUID) -> TrialRecord:
        return _read_model(self._trial_dir(experiment_id, trial_id) / "trial.json", TrialRecord)

    def trials(self, experiment_id: str) -> list[TrialRecord]:
        directory = self._experiment_dir(experiment_id) / "trials"
        records = [self.trial(experiment_id, _trial_id(p)) for p in sorted(directory.iterdir())]
        return sorted(records, key=lambda r: (r.created_at, str(r.trial_id)))

    def events(self, experiment_id: str, trial_id: uuid.UUID) -> list[StateEvent]:
        return _read_log(self._trial_dir(experiment_id, trial_id) / "events.jsonl", StateEvent)

    def state(self, experiment_id: str, trial_id: uuid.UUID) -> TrialState:
        """The trial's current state, from its event log."""
        events = self.events(experiment_id, trial_id)
        if not events or events[0].to_state is not TrialState.PLANNED:
            raise EvidenceStoreError(f"trial {trial_id} has no planned event")
        return events[-1].to_state

    def transition(self, experiment_id: str, trial_id: uuid.UUID, to_state: TrialState, *, note: str | None = None) -> StateEvent:
        """Append a state transition. A terminal state cannot change."""
        current = self.state(experiment_id, trial_id)
        if current in TERMINAL_STATES:
            raise EvidenceStoreError(f"trial {trial_id} is {current.value}, a terminal state, and cannot change")
        if to_state not in _ALLOWED[current]:
            raise EvidenceStoreError(f"trial {trial_id} cannot move from {current.value} to {to_state.value}")
        path = self._trial_dir(experiment_id, trial_id) / "events.jsonl"
        return self._append(path, StateEvent, kind="state", from_state=current, to_state=to_state, note=note)

    def record_measurement(
        self,
        experiment_id: str,
        trial_id: uuid.UUID,
        *,
        name: str,
        evidence_class: EvidenceClass,
        value: float | str | None,
        unit: str | None,
        source: str,
        unavailable_reason: str | None = None,
    ) -> MeasurementRecord:
        """Append a measurement, labelled with its evidence class."""
        self.trial(experiment_id, trial_id)
        path = self._trial_dir(experiment_id, trial_id) / "measurements.jsonl"
        return self._append(
            path,
            MeasurementRecord,
            name=name,
            evidence_class=evidence_class,
            value=value,
            unit=unit,
            source=source,
            unavailable_reason=unavailable_reason,
        )

    def measurements(self, experiment_id: str, trial_id: uuid.UUID) -> list[MeasurementRecord]:
        path = self._trial_dir(experiment_id, trial_id) / "measurements.jsonl"
        return _read_log(path, MeasurementRecord) if path.exists() else []

    # Delivery and runtime evidence (#41)

    def record_delivery(self, experiment_id: str, trial_id: uuid.UUID, **fields: object) -> DeliveryEvent:
        """Append one delivery-log entry. Unset fields are recorded as null."""
        self.trial(experiment_id, trial_id)
        values: dict[str, object] = {name: None for name in DeliveryEvent.model_fields if name not in ("seq", "recorded_at")}
        values.update(fields)
        return self._append(self._trial_dir(experiment_id, trial_id) / "deliveries.jsonl", DeliveryEvent, **values)

    def deliveries(self, experiment_id: str, trial_id: uuid.UUID) -> list[DeliveryEvent]:
        path = self._trial_dir(experiment_id, trial_id) / "deliveries.jsonl"
        return _read_log(path, DeliveryEvent) if path.exists() else []

    def delivered_bytes(self, experiment_id: str, trial_id: uuid.UUID) -> int:
        """The trial's delivered-byte total: the sum of its logged deliveries, derived each time it is asked."""
        return sum(e.bytes or 0 for e in self.deliveries(experiment_id, trial_id) if e.kind == "delivery")

    def record_runtime_event(
        self, experiment_id: str, trial_id: uuid.UUID, kind: str, detail: dict[str, DetailValue] | None = None
    ) -> RuntimeEvent:
        self.trial(experiment_id, trial_id)
        path = self._trial_dir(experiment_id, trial_id) / "runtime.jsonl"
        return self._append(path, RuntimeEvent, kind=kind, detail=detail or {})

    def runtime_events(self, experiment_id: str, trial_id: uuid.UUID) -> list[RuntimeEvent]:
        path = self._trial_dir(experiment_id, trial_id) / "runtime.jsonl"
        return _read_log(path, RuntimeEvent) if path.exists() else []

    def append_transcript(self, experiment_id: str, trial_id: uuid.UUID, line: bytes) -> None:
        """Append one line of the runtime's raw output, kept privately in the store."""
        self.trial(experiment_id, trial_id)
        _append_line(self._trial_dir(experiment_id, trial_id) / "transcript.jsonl", line.rstrip(b"\n") + b"\n")

    def transcript(self, experiment_id: str, trial_id: uuid.UUID) -> bytes:
        path = self._trial_dir(experiment_id, trial_id) / "transcript.jsonl"
        return path.read_bytes() if path.exists() else b""

    # Trial output (#41)

    def record_output(self, record: OutputRecord, *, experiment_id: str, snapshot: bytes, patch: bytes) -> OutputRecord:
        """Store a trial's workspace snapshot and patch write-once, then read both back and verify them.

        Only a verified output may let the runner delete the workspace (#29 item 9: capture, verify, then delete).
        """
        self.trial(experiment_id, record.trial_id)
        if (hashlib.sha256(snapshot).hexdigest(), len(snapshot)) != (record.snapshot_sha256, record.snapshot_bytes):
            raise EvidenceStoreError("the workspace snapshot does not match its output record")
        if (hashlib.sha256(patch).hexdigest(), len(patch)) != (record.patch_sha256, record.patch_bytes):
            raise EvidenceStoreError("the patch does not match its output record")
        directory = self._trial_dir(experiment_id, record.trial_id) / "output"
        try:
            directory.mkdir()
        except FileExistsError as err:
            raise EvidenceStoreError(f"trial output already recorded: {record.trial_id}") from err
        _write_new(directory / "workspace.tar", snapshot)
        _write_new(directory / "patch.diff", patch)
        _write_new(directory / "output.json", _json(record))
        stored = self.output(experiment_id, record.trial_id)
        if stored != record:
            raise EvidenceStoreError(f"trial output did not verify after writing: {record.trial_id}")
        return stored

    def output(self, experiment_id: str, trial_id: uuid.UUID) -> OutputRecord | None:
        """The trial's output record, with its snapshot and patch checked against it; None if none was captured."""
        directory = self._trial_dir(experiment_id, trial_id) / "output"
        if not (directory / "output.json").exists():
            return None
        record = _read_model(directory / "output.json", OutputRecord)
        for name, digest in (("workspace.tar", record.snapshot_sha256), ("patch.diff", record.patch_sha256)):
            if hashlib.sha256(_read_bytes(directory / name)).hexdigest() != digest:
                raise EvidenceStoreError(f"stored trial output does not match its record: {name}")
        return record

    def output_file(self, experiment_id: str, trial_id: uuid.UUID, name: Literal["workspace.tar", "patch.diff"]) -> bytes:
        """The exact bytes of a verified output file."""
        if self.output(experiment_id, trial_id) is None:
            raise EvidenceStoreError(f"no output was captured for trial {trial_id}")
        return _read_bytes(self._trial_dir(experiment_id, trial_id) / "output" / name)

    # Runs (#41)

    @contextmanager
    def run_lock(self) -> Iterator[None]:
        """Hold the store's exclusive run lock, or refuse at once if another owner holds it (R41-3)."""
        fd = os.open(self.root / "run.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as err:
                raise EvidenceStoreError("another run owner holds this store's run lock") from err
            yield
        finally:
            os.close(fd)

    def create_run(self, record: RunRecord, plan_raw: bytes) -> RunRecord:
        """Record a run and the exact bytes of its plan, write-once."""
        directory = self.root / "runs" / str(record.run_id)
        directory.parent.mkdir(exist_ok=True)
        try:
            directory.mkdir()
        except FileExistsError as err:
            raise EvidenceStoreError(f"run already recorded: {record.run_id}") from err
        _write_new(directory / "plan.yaml", plan_raw)
        _write_new(directory / "run.json", _json(record))
        return record

    def run(self, run_id: uuid.UUID) -> RunRecord:
        return _read_model(self.root / "runs" / str(run_id) / "run.json", RunRecord)

    def runs(self) -> list[RunRecord]:
        directory = self.root / "runs"
        if not directory.exists():
            return []
        return sorted((self.run(uuid.UUID(p.name)) for p in directory.iterdir()), key=lambda r: (r.created_at, str(r.run_id)))

    def record_run_event(
        self, run_id: uuid.UUID, kind: str, *, trial_id: uuid.UUID | None = None, detail: dict[str, DetailValue] | None = None
    ) -> RunEvent:
        self.run(run_id)
        path = self.root / "runs" / str(run_id) / "events.jsonl"
        return self._append(path, RunEvent, kind=kind, trial_id=trial_id, detail=detail or {})

    def run_events(self, run_id: uuid.UUID) -> list[RunEvent]:
        path = self.root / "runs" / str(run_id) / "events.jsonl"
        return _read_log(path, RunEvent) if path.exists() else []

    # Evaluation records (#42). ``thingamajig.evaluation`` owns their models and layout.

    def evaluation_dir(self, experiment_id: str) -> Path:
        """The experiment's ``evaluation/`` directory. The experiment must be recorded."""
        self.manifest(experiment_id)
        return self._experiment_dir(experiment_id) / "evaluation"

    def write_record(self, path: Path, record: BaseModel) -> None:
        """Write ``record`` to a new file, then read it back and verify it. Never replaces a file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_new(path, _serialized(record, indent=2) + b"\n")
        if self.read_record(path, type(record)) != record:
            raise EvidenceStoreError(f"record did not verify after writing: {path}")

    def read_record[M: BaseModel](self, path: Path, model: type[M]) -> M:
        return _read_model(path, model)

    def append_record[M: BaseModel](self, path: Path, model: type[M], **fields: object) -> M:
        """Append one record, numbered from 1, to a JSON Lines log. ``model`` has ``seq`` and ``recorded_at``."""
        path.parent.mkdir(parents=True, exist_ok=True)
        return self._append(path, model, **fields)

    def read_records[M: BaseModel](self, path: Path, model: type[M]) -> list[M]:
        """A log's records in order; an empty list if the log does not exist."""
        return _read_log(path, model) if path.exists() else []

    def write_blob(self, directory: Path, content: bytes) -> str:
        """Store ``content`` under its SHA-256 in ``directory``, write-once, and return the digest."""
        digest = hashlib.sha256(content).hexdigest()
        path = directory / digest
        if path.exists():
            self.read_blob(directory, digest)
            return digest
        directory.mkdir(parents=True, exist_ok=True)
        _write_new(path, content)
        self.read_blob(directory, digest)
        return digest

    def read_blob(self, directory: Path, sha256: str) -> bytes:
        """A stored blob's exact bytes, checked against the digest it is stored under."""
        if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
            raise EvidenceStoreError(f"not a SHA-256 digest: {sha256!r}")
        content = _read_bytes(directory / sha256)
        if hashlib.sha256(content).hexdigest() != sha256:
            raise EvidenceStoreError(f"stored content does not match its digest: {directory / sha256}")
        return content

    def new_id(self) -> uuid.UUID:
        return self._new_id()

    def now(self) -> datetime:
        return self._clock()

    # Internals

    def _append[R: BaseModel](self, path: Path, model: type[R], **fields: object) -> R:
        seq = len(_read_log(path, model)) + 1 if path.exists() else 1
        try:
            record = model.model_validate({"seq": seq, "recorded_at": self._clock(), **fields})
        except ValidationError as err:
            raise EvidenceStoreError(f"invalid {model.__name__}: {err}") from err
        _append_line(path, _serialized(record) + b"\n")
        return record

    def _experiment_dir(self, experiment_id: str) -> Path:
        return self.root / "experiments" / experiment_id

    def _trial_dir(self, experiment_id: str, trial_id: uuid.UUID) -> Path:
        return self._experiment_dir(experiment_id) / "trials" / str(trial_id)


def _trial_id(path: Path) -> uuid.UUID:
    try:
        return uuid.UUID(path.name)
    except ValueError as err:
        raise EvidenceStoreError(f"unexpected entry in a trials directory: {path}") from err


def _refuse_git_working_tree(root: Path) -> None:
    resolved = root.resolve()
    for directory in (resolved, *resolved.parents):
        if (directory / ".git").exists():
            raise EvidenceStoreError(
                f"refusing a store inside a Git working tree ({directory}); raw evidence stays private, outside any repository"
            )


def _json(record: _Record) -> bytes:
    return _serialized(record, indent=2) + b"\n"


def _serialized(record: BaseModel, *, indent: int | None = None) -> bytes:
    """Serialize ``record``, refusing it unless the store's reader reads it back unchanged."""
    content = record.model_dump_json(indent=indent).encode()
    try:
        reread = type(record).model_validate_json(content)
    except ValidationError as err:
        raise EvidenceStoreError(f"{type(record).__name__} would not read back as written: {err}") from err
    if reread != record:
        raise EvidenceStoreError(f"{type(record).__name__} would not read back as written")
    return content


def _write_new(path: Path, content: bytes) -> None:
    """Create ``path`` with ``content`` atomically; never replace an existing file."""
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError as err:
            raise EvidenceStoreError(f"refusing to overwrite existing file: {path}") from err
    finally:
        temporary.unlink(missing_ok=True)


def _append_line(path: Path, line: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line)
        os.fsync(fd)
    finally:
        os.close(fd)


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except FileNotFoundError as err:
        raise EvidenceStoreError(f"not found: {path}") from err


def _read_model[R: BaseModel](path: Path, model: type[R]) -> R:
    try:
        return model.model_validate_json(path.read_bytes())
    except FileNotFoundError as err:
        raise EvidenceStoreError(f"not found: {path}") from err
    except ValidationError as err:
        raise EvidenceStoreError(f"invalid record {path}: {err}") from err


def _read_log[R: BaseModel](path: Path, model: type[R]) -> list[R]:
    try:
        content = path.read_bytes()
    except FileNotFoundError as err:
        raise EvidenceStoreError(f"not found: {path}") from err
    if content and not content.endswith(b"\n"):
        raise EvidenceStoreError(f"log ends with a partial line: {path}")
    records: list[R] = []
    for number, line in enumerate(content.splitlines(), start=1):
        try:
            record = model.model_validate_json(line)
        except ValidationError as err:
            raise EvidenceStoreError(f"invalid record at {path}:{number}: {err}") from err
        if getattr(record, "seq", None) != number:
            raise EvidenceStoreError(f"out-of-sequence record at {path}:{number}")
        records.append(record)
    return records

