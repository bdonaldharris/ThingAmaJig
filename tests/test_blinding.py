"""Arm-cue detection (#42 R42-6) and the store's generic evaluation storage."""

from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import DefinitionFiles

from thingamajig.blinding import Cue, find_cues, known_cues
from thingamajig.definition import load_definition
from thingamajig.evidence import EvidenceStore, EvidenceStoreError


def test_known_cues_come_from_the_definition_and_skip_short_arm_ids(definition_files: DefinitionFiles) -> None:
    data = definition_files.data()
    data["treatments"][1]["id"] = "progressive-agent"
    for slot in data["assignment"]["allocation"]:
        if slot["arm"] == "B":
            slot["arm"] = "progressive-agent"
    cues = {(c.text, c.kind) for c in known_cues(load_definition(definition_files.write(data)).definition)}
    assert ("plan", "module") in cues and ("build", "module") in cues  # a phase of the same name is one cue
    assert ("module-plan.md", "material") in cues and ("trigger.md", "material") in cues
    assert ("agent_selected", "strategy") in cues and ("get_module", "tool") in cues and ("enter_phase", "tool") in cues
    assert ("progressive-agent", "arm") in cues
    assert not any(kind == "arm" and text in ("A", "C") for text, kind in cues)


def test_cues_match_whole_words_ignoring_case() -> None:
    cues = [Cue("plan", "module"), Cue("get_module", "tool")]
    findings = find_cues("patch.diff", b"Plan the planner; PLAN again via get_module() and get_modules", cues)
    assert [(f.cue, f.count) for f in findings] == [("plan", 2), ("get_module", 1)]
    assert find_cues("x", b"nothing here", cues) == []


def test_blobs_are_content_addressed_write_once_and_checked(tmp_path: Path, write_definition: Callable[..., Path]) -> None:
    store = EvidenceStore.create(tmp_path / "store")
    experiment = store.record_experiment(write_definition()).experiment_id
    directory = store.evaluation_dir(experiment) / "blobs"
    digest = store.write_blob(directory, b"content")
    assert store.write_blob(directory, b"content") == digest
    assert store.read_blob(directory, digest) == b"content"
    (directory / digest).write_bytes(b"changed")
    with pytest.raises(EvidenceStoreError, match="does not match its digest"):
        store.read_blob(directory, digest)
    with pytest.raises(EvidenceStoreError, match="not a SHA-256"):
        store.read_blob(directory, "../store.json")
    with pytest.raises(EvidenceStoreError):
        store.evaluation_dir("not-recorded")
