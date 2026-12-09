import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest

from thingamajig.definition import DefinitionError, load_definition
from thingamajig.evidence import (
    TERMINAL_STATES,
    EvidenceClass,
    EvidenceStore,
    EvidenceStoreError,
    TrialState,
)

EXPERIMENT = "reference-stage-a"
FIXED = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


@pytest.fixture
def store(tmp_path: Path) -> EvidenceStore:
    return EvidenceStore.create(tmp_path / "store", clock=lambda: FIXED)


@pytest.fixture
def recorded(store: EvidenceStore, definition_files) -> EvidenceStore:
    store.record_experiment(definition_files.write())
    return store


def all_files(root: Path) -> dict[Path, bytes]:
    return {p.relative_to(root): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_store_refuses_a_directory_inside_a_git_working_tree(tmp_path: Path) -> None:
    (tmp_path / "repo" / ".git").mkdir(parents=True)

    with pytest.raises(EvidenceStoreError, match="inside a Git working tree"):
        EvidenceStore.create(tmp_path / "repo" / "evidence")
    assert not (tmp_path / "repo" / "evidence").exists()


def test_store_refuses_a_git_worktree_file_marker(tmp_path: Path) -> None:
    (tmp_path / "worktree").mkdir()
    (tmp_path / "worktree" / ".git").write_text("gitdir: elsewhere\n")

    with pytest.raises(EvidenceStoreError, match="inside a Git working tree"):
        EvidenceStore.create(tmp_path / "worktree" / "evidence")


def test_store_is_created_only_in_an_empty_directory_and_reopens(tmp_path: Path) -> None:
    (tmp_path / "used").mkdir()
    (tmp_path / "used" / "file").write_text("x")

    with pytest.raises(EvidenceStoreError, match="not empty"):
        EvidenceStore.create(tmp_path / "used")
    EvidenceStore.create(tmp_path / "new")
    assert EvidenceStore.open(tmp_path / "new").root == tmp_path / "new"
    with pytest.raises(EvidenceStoreError, match="not found"):
        EvidenceStore.open(tmp_path / "used")


def test_stored_definition_is_byte_for_byte_with_a_stable_digest(recorded: EvidenceStore, definition_files) -> None:
    original = definition_files.directory / "definition.yaml"
    stored_path = recorded.root / "experiments" / EXPERIMENT / "definition.yaml"
    manifest = recorded.manifest(EXPERIMENT)

    assert stored_path.read_bytes() == original.read_bytes()
    assert manifest.definition_sha256 == hashlib.sha256(original.read_bytes()).hexdigest()
    reloaded = recorded.definition(EXPERIMENT)
    assert reloaded.sha256 == manifest.definition_sha256
    assert reloaded.definition == load_definition(original).definition


def test_materials_are_stored_by_digest_and_listed_in_the_manifest(recorded: EvidenceStore) -> None:
    manifest = recorded.manifest(EXPERIMENT)
    materials = recorded.root / "experiments" / EXPERIMENT / "materials"

    assert manifest.materials["treatments.A.full_text"] in {p.name for p in materials.iterdir()}
    for digest in set(manifest.materials.values()):
        assert hashlib.sha256((materials / digest).read_bytes()).hexdigest() == digest


def test_invalid_definition_writes_nothing(store: EvidenceStore, definition_files) -> None:
    data = definition_files.data()
    del data["baseline"]
    before = all_files(store.root)

    with pytest.raises(DefinitionError, match="missing required baseline"):
        store.record_experiment(definition_files.write(data))
    assert all_files(store.root) == before


def test_recording_an_experiment_twice_is_refused_without_change(recorded: EvidenceStore, definition_files) -> None:
    before = all_files(recorded.root)

    with pytest.raises(EvidenceStoreError, match="already recorded"):
        recorded.record_experiment(definition_files.directory / "definition.yaml")
    assert all_files(recorded.root) == before


def test_two_trials_get_distinct_identities_and_directories(recorded: EvidenceStore) -> None:
    first = recorded.create_trial(EXPERIMENT, 1)
    recorded.record_measurement(
        EXPERIMENT, first.trial_id, name="elapsed", evidence_class=EvidenceClass.DIRECT_OBSERVATION,
        value=12.5, unit="s", source="wrapper clock",
    )
    trials = recorded.root / "experiments" / EXPERIMENT / "trials"
    first_files = all_files(trials / str(first.trial_id))

    second = recorded.create_trial(EXPERIMENT, 1)

    assert first.trial_id != second.trial_id
    assert (trials / str(second.trial_id)).is_dir()
    assert all_files(trials / str(first.trial_id)) == first_files
    assert [t.trial_id for t in recorded.trials(EXPERIMENT)] == sorted([first.trial_id, second.trial_id], key=str)
    assert (first.task, first.arm, first.stage) == ("testbed-14", "B", "A")


def test_trial_record_and_files_are_never_overwritten(recorded: EvidenceStore) -> None:
    clash = uuid.UUID(int=1)
    fixed_ids = EvidenceStore(recorded.root, clock=lambda: FIXED, new_id=lambda: clash)
    fixed_ids.create_trial(EXPERIMENT, 1)
    before = all_files(recorded.root)

    with pytest.raises(EvidenceStoreError, match="already exists"):
        fixed_ids.create_trial(EXPERIMENT, 2)
    assert all_files(recorded.root) == before


def test_unknown_allocation_order_is_refused(recorded: EvidenceStore) -> None:
    with pytest.raises(EvidenceStoreError, match="no allocation order 9"):
        recorded.create_trial(EXPERIMENT, 9)


def test_trial_moves_planned_running_terminal(recorded: EvidenceStore) -> None:
    trial = recorded.create_trial(EXPERIMENT, 2)
    assert recorded.state(EXPERIMENT, trial.trial_id) is TrialState.PLANNED

    recorded.transition(EXPERIMENT, trial.trial_id, TrialState.RUNNING)
    recorded.transition(EXPERIMENT, trial.trial_id, TrialState.COMPLETED, note="agent finished")

    events = recorded.events(EXPERIMENT, trial.trial_id)
    assert [(e.seq, e.from_state, e.to_state) for e in events] == [
        (1, None, TrialState.PLANNED),
        (2, TrialState.PLANNED, TrialState.RUNNING),
        (3, TrialState.RUNNING, TrialState.COMPLETED),
    ]


def test_states_are_exactly_the_decided_set() -> None:
    assert {s.value for s in TrialState} == {
        "planned", "running", "completed", "failed", "interrupted", "cancelled", "infrastructure-failed",
    }


@pytest.mark.parametrize("terminal", sorted(TERMINAL_STATES))
def test_terminal_state_cannot_change(recorded: EvidenceStore, terminal: TrialState) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)
    recorded.transition(EXPERIMENT, trial.trial_id, TrialState.RUNNING)
    recorded.transition(EXPERIMENT, trial.trial_id, terminal)

    for target in TrialState:
        with pytest.raises(EvidenceStoreError, match="terminal state"):
            recorded.transition(EXPERIMENT, trial.trial_id, target)
    assert recorded.state(EXPERIMENT, trial.trial_id) is terminal


@pytest.mark.parametrize("target", [TrialState.PLANNED, TrialState.COMPLETED, TrialState.INFRASTRUCTURE_FAILED])
def test_planned_trial_must_run_before_ending(recorded: EvidenceStore, target: TrialState) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)

    with pytest.raises(EvidenceStoreError, match="cannot move from planned"):
        recorded.transition(EXPERIMENT, trial.trial_id, target)


def test_replacement_trial_records_lineage_only_for_infrastructure_failure(recorded: EvidenceStore) -> None:
    failed = recorded.create_trial(EXPERIMENT, 3)
    recorded.transition(EXPERIMENT, failed.trial_id, TrialState.RUNNING)
    with pytest.raises(EvidenceStoreError, match="only an infrastructure-failed trial"):
        recorded.create_trial(EXPERIMENT, 3, replaces=failed.trial_id)

    recorded.transition(EXPERIMENT, failed.trial_id, TrialState.INFRASTRUCTURE_FAILED)
    with pytest.raises(EvidenceStoreError, match="allocation order 3, not 2"):
        recorded.create_trial(EXPERIMENT, 2, replaces=failed.trial_id)
    replacement = recorded.create_trial(EXPERIMENT, 3, replaces=failed.trial_id)

    assert replacement.lineage.replaces == failed.trial_id
    assert recorded.state(EXPERIMENT, failed.trial_id) is TrialState.INFRASTRUCTURE_FAILED


def test_measurements_carry_their_evidence_class(recorded: EvidenceStore) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)
    recorded.record_measurement(
        EXPERIMENT, trial.trial_id, name="delivered_bytes", evidence_class=EvidenceClass.DIRECT_OBSERVATION,
        value=2048, unit="bytes", source="harness delivery log",
    )
    recorded.record_measurement(
        EXPERIMENT, trial.trial_id, name="input_tokens", evidence_class=EvidenceClass.UNAVAILABLE,
        value=None, unit="tokens", source="agent runtime", unavailable_reason="runtime does not report tokens",
    )

    first, second = recorded.measurements(EXPERIMENT, trial.trial_id)
    assert (first.evidence_class, first.value) == (EvidenceClass.DIRECT_OBSERVATION, 2048)
    assert (second.evidence_class, second.value, second.unavailable_reason) == (
        EvidenceClass.UNAVAILABLE, None, "runtime does not report tokens",
    )


@pytest.mark.parametrize(
    ("evidence_class", "value", "reason", "message"),
    [
        (EvidenceClass.UNAVAILABLE, 0, "not reported", "an unavailable measurement has no value"),
        (EvidenceClass.UNAVAILABLE, None, None, "needs a reason"),
        (EvidenceClass.ESTIMATE, None, None, "record it as unavailable instead"),
        (EvidenceClass.DIRECT_OBSERVATION, 3, "why", "only an unavailable measurement"),
    ],
    ids=["unavailable-as-zero", "unavailable-without-reason", "estimate-without-value", "reason-on-observation"],
)
def test_invalid_measurements_are_refused_and_not_written(recorded, evidence_class, value, reason, message) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)

    with pytest.raises(EvidenceStoreError, match=message):
        recorded.record_measurement(
            EXPERIMENT, trial.trial_id, name="tokens", evidence_class=evidence_class,
            value=value, unit=None, source="runtime", unavailable_reason=reason,
        )
    assert recorded.measurements(EXPERIMENT, trial.trial_id) == []


def test_measurement_value_is_not_coerced(recorded: EvidenceStore) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)

    with pytest.raises(EvidenceStoreError, match="invalid MeasurementRecord"):
        recorded.record_measurement(
            EXPERIMENT, trial.trial_id, name="passed", evidence_class=EvidenceClass.DIRECT_OBSERVATION,
            value=True, unit=None, source="checks",
        )


def test_partial_log_line_is_reported_not_ignored(recorded: EvidenceStore) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)
    events = recorded.root / "experiments" / EXPERIMENT / "trials" / str(trial.trial_id) / "events.jsonl"
    with events.open("ab") as handle:
        handle.write(b'{"seq": 2')

    with pytest.raises(EvidenceStoreError, match="partial line"):
        recorded.state(EXPERIMENT, trial.trial_id)


def test_tampered_definition_is_detected(recorded: EvidenceStore) -> None:
    stored = recorded.root / "experiments" / EXPERIMENT / "definition.yaml"
    stored.write_bytes(stored.read_bytes() + b"# edited\n")

    with pytest.raises(EvidenceStoreError, match="does not match its manifest digest"):
        recorded.definition(EXPERIMENT)


def test_complete_trial_is_traceable_from_definition_to_outcome(recorded: EvidenceStore) -> None:
    trial = recorded.create_trial(EXPERIMENT, 3)
    recorded.transition(EXPERIMENT, trial.trial_id, TrialState.RUNNING)
    recorded.record_measurement(
        EXPERIMENT, trial.trial_id, name="cost", evidence_class=EvidenceClass.UNAVAILABLE,
        value=None, unit="USD", source="billing", unavailable_reason="no per-trial billing",
    )
    recorded.transition(EXPERIMENT, trial.trial_id, TrialState.FAILED, note="check suite failed")

    record = recorded.trial(EXPERIMENT, trial.trial_id)
    definition = recorded.definition(EXPERIMENT)
    assert record.definition_sha256 == definition.sha256
    slot = next(s for s in definition.definition.assignment.allocation if s.order == record.allocation_order)
    assert (slot.task, slot.arm) == (record.task, record.arm)
    assert recorded.state(EXPERIMENT, trial.trial_id) is TrialState.FAILED
    assert recorded.measurements(EXPERIMENT, trial.trial_id)[0].evidence_class is EvidenceClass.UNAVAILABLE


def test_unknown_experiment_and_trial_are_reported_as_not_found(recorded: EvidenceStore) -> None:
    with pytest.raises(EvidenceStoreError, match="not found"):
        recorded.definition("no-such-experiment")
    with pytest.raises(EvidenceStoreError, match="not found"):
        recorded.state(EXPERIMENT, uuid.UUID(int=7))


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")], ids=["nan", "inf", "-inf"])
def test_non_finite_measurement_is_refused_and_the_log_stays_usable(recorded: EvidenceStore, value: float) -> None:
    trial = recorded.create_trial(EXPERIMENT, 1)
    recorded.record_measurement(
        EXPERIMENT, trial.trial_id, name="elapsed", evidence_class=EvidenceClass.DIRECT_OBSERVATION,
        value=1.5, unit="s", source="wrapper clock",
    )

    with pytest.raises(EvidenceStoreError, match="finite number"):
        recorded.record_measurement(
            EXPERIMENT, trial.trial_id, name="ratio", evidence_class=EvidenceClass.ESTIMATE,
            value=value, unit=None, source="calculation",
        )

    recorded.record_measurement(
        EXPERIMENT, trial.trial_id, name="checks_passed", evidence_class=EvidenceClass.DIRECT_OBSERVATION,
        value=1, unit=None, source="check suite",
    )
    assert [m.name for m in recorded.measurements(EXPERIMENT, trial.trial_id)] == ["elapsed", "checks_passed"]


def test_constructor_also_refuses_a_git_working_tree(tmp_path: Path) -> None:
    (tmp_path / "repo" / ".git").mkdir(parents=True)

    with pytest.raises(EvidenceStoreError, match="inside a Git working tree"):
        EvidenceStore(tmp_path / "repo" / "evidence")


def test_unexpected_entry_in_trials_directory_is_reported(recorded: EvidenceStore) -> None:
    (recorded.root / "experiments" / EXPERIMENT / "trials" / ".DS_Store").write_text("x")

    with pytest.raises(EvidenceStoreError, match="unexpected entry in a trials directory"):
        recorded.trials(EXPERIMENT)
