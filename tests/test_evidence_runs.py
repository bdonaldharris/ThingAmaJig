"""The store's #41 records: additive to Slice A's schema version 1."""

import hashlib
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from thingamajig.evidence import (
    EvidenceClass,
    EvidenceStore,
    EvidenceStoreError,
    IsolationRecord,
    OutputRecord,
    RequestOutcome,
    RunRecord,
)

SHA = "a" * 64


@pytest.fixture
def stored(tmp_path: Path, write_definition: Callable[..., Path]) -> tuple[EvidenceStore, str, uuid.UUID]:
    store = EvidenceStore.create(tmp_path / "store")
    manifest = store.record_experiment(write_definition())
    trial = store.create_trial(manifest.experiment_id, 1)
    return store, manifest.experiment_id, trial.trial_id


def test_delivered_bytes_are_the_sum_of_logged_deliveries(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, experiment, trial = stored
    assert store.delivered_bytes(experiment, trial) == 0
    store.record_delivery(experiment, trial, kind="delivery", trigger="initial", material="m1", sha256=SHA, bytes=10)
    store.record_delivery(experiment, trial, kind="request", request=1, tool="get_module", outcome=RequestOutcome.ACCEPTED)
    store.record_delivery(experiment, trial, kind="delivery", request=1, trigger="agent_request", material="m2", sha256=SHA, bytes=5)
    store.record_delivery(experiment, trial, kind="confirmation", request=1, material="m2", sha256=SHA, bytes=5, source="stream")
    assert store.delivered_bytes(experiment, trial) == 15
    assert [e.seq for e in store.deliveries(experiment, trial)] == [1, 2, 3, 4]


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "request", "request": 1},
        {"kind": "request", "request": 1, "outcome": RequestOutcome.ACCEPTED, "material": "m", "sha256": SHA, "bytes": 1},
        {"kind": "delivery", "material": "m", "sha256": SHA, "bytes": 1},
        {"kind": "delivery", "trigger": "initial", "material": "m", "sha256": "short", "bytes": 1},
        {"kind": "confirmation", "material": "m", "sha256": SHA, "bytes": 1},
        {"kind": "delivery", "trigger": "initial", "material": "m", "sha256": SHA, "bytes": -1},
    ],
)
def test_inconsistent_delivery_events_are_refused(stored: tuple[EvidenceStore, str, uuid.UUID], fields: dict[str, object]) -> None:
    store, experiment, trial = stored
    with pytest.raises(EvidenceStoreError):
        store.record_delivery(experiment, trial, **fields)
    assert store.deliveries(experiment, trial) == []


def test_runs_are_write_once_and_keep_their_plan(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, experiment, _ = stored
    record = RunRecord(
        schema_version=1,
        run_id=uuid.uuid4(),
        experiment_id=experiment,
        plan_id="p",
        plan_sha256=SHA,
        authorization="https://example.invalid/auth",
        authorization_basis="operator-assertion",
        isolation=IsolationRecord(mechanism="I-2", description="d", os_user="i2", platform="darwin", limits=["not a sandbox"]),
        adapter={"adapter": "claude-code"},
        created_at=store.now(),
    )
    store.create_run(record, b"plan bytes")
    assert store.run(record.run_id) == record and store.runs() == [record]
    assert (store.root / "runs" / str(record.run_id) / "plan.yaml").read_bytes() == b"plan bytes"
    with pytest.raises(EvidenceStoreError, match="already recorded"):
        store.create_run(record, b"other")
    store.record_run_event(record.run_id, "plan_accepted", detail={"ok": True, "items": ["a"]})
    assert store.run_events(record.run_id)[0].detail == {"ok": True, "items": ["a"]}


def test_runtime_events_and_transcript(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, experiment, trial = stored
    store.record_runtime_event(experiment, trial, "stop_requested", {"reason": "cancelled"})
    store.append_transcript(experiment, trial, b'{"type": "result"}\n')
    assert store.runtime_events(experiment, trial)[0].kind == "stop_requested"
    assert store.transcript(experiment, trial) == b'{"type": "result"}\n'


def test_the_run_lock_is_exclusive(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, _, _ = stored
    other = EvidenceStore.open(store.root)
    with store.run_lock(), pytest.raises(EvidenceStoreError, match="run lock"), other.run_lock():
        pass
    with other.run_lock():
        pass


def test_stored_materials_are_hash_checked(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, experiment, _ = stored
    digest = store.manifest(experiment).materials["baseline.fixture"]
    assert store.material(experiment, digest) == b"fixture bytes"
    with pytest.raises(EvidenceStoreError):
        store.material(experiment, "../definition.yaml")


def output_record(trial: uuid.UUID, snapshot: bytes, patch: bytes) -> OutputRecord:
    return OutputRecord(
        schema_version=1,
        trial_id=trial,
        evidence_class=EvidenceClass.DIRECT_OBSERVATION,
        source="test",
        baseline_fixture_sha256=SHA,
        snapshot_sha256=hashlib.sha256(snapshot).hexdigest(),
        snapshot_bytes=len(snapshot),
        patch_sha256=hashlib.sha256(patch).hexdigest(),
        patch_bytes=len(patch),
        added=["n.py"],
        modified=[],
        deleted=[],
        captured_at=datetime(2026, 12, 10, tzinfo=UTC),
    )


def test_trial_output_is_write_once_and_verified(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, experiment, trial = stored
    assert store.output(experiment, trial) is None
    record = output_record(trial, b"tar", b"patch")
    assert store.record_output(record, experiment_id=experiment, snapshot=b"tar", patch=b"patch") == record
    assert store.output_file(experiment, trial, "workspace.tar") == b"tar"
    assert store.output_file(experiment, trial, "patch.diff") == b"patch"
    with pytest.raises(EvidenceStoreError, match="already recorded"):
        store.record_output(record, experiment_id=experiment, snapshot=b"tar", patch=b"patch")
    path = store.root / "experiments" / experiment / "trials" / str(trial) / "output" / "patch.diff"
    path.chmod(0o600)
    path.write_bytes(b"changed")
    with pytest.raises(EvidenceStoreError, match="does not match its record"):
        store.output(experiment, trial)


def test_trial_output_that_does_not_match_its_record_is_refused(stored: tuple[EvidenceStore, str, uuid.UUID]) -> None:
    store, experiment, trial = stored
    with pytest.raises(EvidenceStoreError, match="snapshot does not match"):
        store.record_output(output_record(trial, b"tar", b"patch"), experiment_id=experiment, snapshot=b"other", patch=b"patch")
    with pytest.raises(EvidenceStoreError, match="patch does not match"):
        store.record_output(output_record(trial, b"tar", b"patch"), experiment_id=experiment, snapshot=b"tar", patch=b"other")
    assert store.output(experiment, trial) is None
