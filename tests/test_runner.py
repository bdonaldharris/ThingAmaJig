"""Runner tests with a fake launcher and a fake agent. No sudo, no OS user, no real agent.

The fake launcher runs the launcher's own functions in-process, and reports the I-2 user's view of the filesystem
from a configurable policy. The fake agent emits Claude Code-shaped stream-json and reaches the delivery socket
through the real relay. OS-user enforcement itself is checked in a recorded manual run (see docs/engine).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import signal
import sys
import tarfile
import tempfile
import uuid
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

from thingamajig import agent_launcher, delivery
from thingamajig.adapter import ApiKey
from thingamajig.claude_code import ClaudeCodeAdapter
from thingamajig.evidence import EvidenceClass, EvidenceStore, EvidenceStoreError, RequestOutcome, TrialState
from thingamajig.isolation import IsolationError, ProbeReport, PsProcessTable
from thingamajig.runner import Runner, RunnerConfig
from thingamajig.runplan import RunPlanError

FAKE_UID = 4242
SENTINEL = "sk-ant-SENTINEL-0123456789abcdef"
REF_SHA = "c" * 40
ARCHIVE_SHA = "d" * 64
SRC = Path(__file__).resolve().parents[1] / "src" / "thingamajig"


def fixture_tar() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        data = b"print('baseline')\n"
        info = tarfile.TarInfo("app.py")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeLauncher:
    """The launcher's modes without sudo. ``denied`` and ``workspaces`` model what the I-2 user could access."""

    user = "i2-test"

    def __init__(self, base: Path) -> None:
        self.base = base
        self.prepare_failures = 0
        self.fail_on: set[int] = set()
        self.prepare_calls = 0
        self.probe_error: str | None = None
        self.leaky_paths: set[str] = set()
        self.extra_env: list[str] = []
        self.kill_works = True
        self.argvs: list[list[str]] = []
        self.scenario: dict[str, Any] = {}
        self.pidfile = base / "pids"
        self.export_error: str | None = None

    def probe(self, paths: Sequence[Path]) -> ProbeReport:
        if self.probe_error:
            raise IsolationError(self.probe_error)
        checks = {}
        for path in paths:
            exists = os.path.lexists(path)
            mine = path.parent == self.workspaces and path.exists() and (path.stat().st_mode & 0o070) != 0
            leaky = str(path) in self.leaky_paths
            checks[str(path)] = {"exists": exists, "read": exists and (mine or leaky), "write": exists and (mine or leaky)}
        return ProbeReport(uid=FAKE_UID, euid=FAKE_UID, user=self.user, groups=(FAKE_UID,), env_names=("PATH", *self.extra_env), checks=checks)

    @property
    def workspaces(self) -> Path:
        return self.base / "workspaces"

    def prepare(self, workspace: Path, fixture: bytes) -> dict[str, Any]:
        self.prepare_calls += 1
        if self.prepare_calls in self.fail_on:
            raise IsolationError("simulated preparation failure")
        if self.prepare_failures:
            self.prepare_failures -= 1
            raise IsolationError("simulated preparation failure")
        return agent_launcher.prepare(workspace, fixture)

    def agent_argv(self, workspace: Path, executable: Path, args: Sequence[str]) -> list[str]:
        scenario = self.base / f"scenario-{len(self.argvs)}.json"
        scenario.write_text(json.dumps({"pidfile": str(self.pidfile), **self.scenario}))
        argv = [sys.executable, "-I", str(executable), str(scenario), str(workspace), *args]
        self.argvs.append(argv)
        return argv

    def export(self, workspace: Path) -> bytes:
        if self.export_error:
            raise IsolationError(self.export_error)
        buffer = io.BytesIO()
        agent_launcher.export(workspace, buffer)
        return buffer.getvalue()

    def clean(self, workspace: Path) -> None:
        agent_launcher.clean(workspace)

    def kill_all(self) -> None:
        if not self.kill_works or not self.pidfile.exists():
            return
        for line in self.pidfile.read_text().split():
            try:
                os.killpg(int(line), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


class DescendantTable:
    """The real process table, limited to the agent's descendants (the tests share the operator's uid)."""

    def __init__(self) -> None:
        self.forced: list[int] | None = None
        self.resident: list[int] = []  # processes of the I-2 user, as the preflight sees them

    def survivors(self, root_pid: int, uid: int | None) -> list[int]:
        return self.forced if self.forced is not None else PsProcessTable().survivors(root_pid, None)

    def of_user(self, uid: int) -> list[int]:
        return list(self.resident)


class Harness:
    def __init__(self, tmp_path: Path, short: Path, definition_files: Any, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(delivery, "peer_uid", lambda sock: FAKE_UID)
        self.tmp = tmp_path
        self.trusted = tmp_path / "trusted"
        self.trusted.mkdir(mode=0o755)
        for name in ("agent_launcher.py", "mcp_relay.py"):
            shutil.copy(SRC / name, self.trusted / name)
        shutil.copy(Path(__file__).with_name("fake_agent.py"), self.trusted / "fake_agent.py")
        for path in self.trusted.iterdir():
            path.chmod(0o644)
        self.launcher = FakeLauncher(tmp_path)
        self.launcher.workspaces.mkdir()
        self.runtime = short
        self.processes = DescendantTable()
        self.refs: dict[str, str] = {"refs/heads/main": REF_SHA}
        self.archive = ARCHIVE_SHA
        self.files = definition_files
        data = definition_files.data()
        data["baseline"]["fixture"] = definition_files.material("fixture.tar", fixture_tar())
        self.store = EvidenceStore.create(tmp_path / "store")
        self.manifest = self.store.record_experiment(definition_files.write(data))
        self.data = data
        self.cancel_after: int | None = None
        self.polls = 0

    def config(self, **overrides: Any) -> RunnerConfig:
        values: dict[str, Any] = {
            "workspaces_root": self.launcher.workspaces,
            "runtime_root": self.runtime,
            "run_group": os.getgid(),
            "i2_uid": FAKE_UID,
            "launcher_path": self.trusted / "agent_launcher.py",
            "relay_python": Path(sys.executable),
            "relay_path": self.trusted / "mcp_relay.py",
            "stop_grace_seconds": 1.0,
            "stop_confirm_seconds": 1.0,
            "poll_seconds": 0.02,
        }
        values.update(overrides)
        return RunnerConfig(**values)

    def runner(self, **overrides: Any) -> Runner:
        return Runner(
            self.store,
            self.config(**overrides),
            launcher=self.launcher,
            adapter=ClaudeCodeAdapter(self.trusted / "fake_agent.py"),
            processes=self.processes,
            read_refs=lambda url: dict(self.refs),
            hash_archive=lambda url: self.archive,
        )

    def plan(self, orders: Sequence[int] = (1, 2, 3), **budgets: Any) -> tuple[Path, str]:
        allocation = {a["order"]: a for a in self.data["assignment"]["allocation"]}
        plan = {
            "schema_version": 1,
            "plan_id": "test-plan",
            "authorization": "https://example.invalid/issues/1#authorization",
            "experiment": {
                "experiment_id": self.manifest.experiment_id,
                "definition_sha256": self.manifest.definition_sha256,
                "materials": dict(self.manifest.materials),
            },
            "slots": [{"order": o, "task": allocation[o]["task"], "arm": allocation[o]["arm"]} for o in orders],
            "subject": {"repository": self.data["baseline"]["repository"], "baseline_commit": self.data["baseline"]["commit"]},
            "budgets": {"trial_time_seconds": 30, "max_turns": None, "max_attempts": 10, "max_replacements": 12, **budgets},
            "protected": {
                "repositories": [{"url": "https://example.invalid/testbed.git", "exact": True, "refs": {"refs/heads/main": REF_SHA}}],
                "archives": [{"url": "https://example.invalid/pilot.zip", "sha256": ARCHIVE_SHA}],
            },
        }
        path = self.tmp / f"plan-{uuid.uuid4().hex}.yaml"
        path.write_text(yaml.safe_dump(plan, sort_keys=False))
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    def cancel(self) -> bool:
        self.polls += 1
        return self.cancel_after is not None and self.polls > self.cancel_after

    def run(self, orders: Sequence[int] = (1, 2, 3), runner: Runner | None = None, **budgets: Any):  # type: ignore[no-untyped-def]
        path, digest = self.plan(orders, **budgets)
        return (runner or self.runner()).run(path, digest, ApiKey(SENTINEL), cancel=self.cancel)

    def states(self) -> dict[int, list[TrialState]]:
        found: dict[int, list[TrialState]] = {}
        for trial in self.store.trials(self.manifest.experiment_id):
            found.setdefault(trial.allocation_order, []).append(self.store.state(self.manifest.experiment_id, trial.trial_id))
        return found

    def trial(self, order: int, index: int = -1):  # type: ignore[no-untyped-def]
        trials = [t for t in self.store.trials(self.manifest.experiment_id) if t.allocation_order == order]
        return trials[index]


@pytest.fixture
def short_dir() -> Iterator[Path]:
    # Unix socket paths are short (about 104 bytes on macOS), so the runtime root lives in a short temporary path.
    path = Path(tempfile.mkdtemp(prefix="tj-", dir="/tmp"))
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def harness(tmp_path: Path, short_dir: Path, definition_files: Any, monkeypatch: pytest.MonkeyPatch) -> Harness:
    return Harness(tmp_path, short_dir, definition_files, monkeypatch)


def everything_written(root: Path) -> bytes:
    return b"".join(p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file())


# Running trials


def test_authorized_plan_runs_each_trial_to_completed(harness: Harness) -> None:
    summary = harness.run()
    assert summary.status == "completed", summary.reason
    assert harness.states() == {1: [TrialState.COMPLETED], 2: [TrialState.COMPLETED], 3: [TrialState.COMPLETED]}
    events = [e.kind for e in harness.store.run_events(summary.run_id)]
    assert events[:3] == ["plan_accepted", "protected_check", "preflight_passed"]
    assert events.count("protected_check") == 4  # before the run and after each trial
    assert events[-1] == "run_finished"
    run = harness.store.run(summary.run_id)
    assert run.authorization_basis == "operator-assertion"
    assert run.isolation.mechanism == "I-2" and any("not a sandbox" in limit for limit in run.isolation.limits)


def test_measurements_label_their_evidence_class(harness: Harness) -> None:
    harness.run(orders=(1,))
    trial = harness.trial(1)
    found = {m.name: m for m in harness.store.measurements(trial.experiment_id, trial.trial_id)}
    assert found["wall_clock_seconds"].evidence_class is EvidenceClass.DIRECT_OBSERVATION
    assert found["input_tokens"].evidence_class is EvidenceClass.ASSERTION and found["input_tokens"].value == 10
    assert found["cost_usd"].evidence_class is EvidenceClass.ESTIMATE
    assert found["model_revision"].evidence_class is EvidenceClass.UNAVAILABLE


def test_missing_result_is_recorded_unavailable_never_zero(harness: Harness) -> None:
    harness.launcher.scenario = {"result": False, "exit": 1}
    harness.run(orders=(1,))
    trial = harness.trial(1)
    found = {m.name: m for m in harness.store.measurements(trial.experiment_id, trial.trial_id)}
    for name in ("input_tokens", "output_tokens", "cost_usd", "runtime_duration_ms"):
        assert found[name].evidence_class is EvidenceClass.UNAVAILABLE
        assert found[name].value is None and found[name].unavailable_reason
    assert harness.states()[1] == [TrialState.FAILED]


# Delivery


def test_arm_b_delivery_is_logged_and_bytes_reconcile(harness: Harness) -> None:
    harness.launcher.scenario = {"calls": [["get_module", {"id": "plan"}], ["get_module", {"id": "plan"}], ["get_module", {"id": "../etc"}]]}
    harness.run(orders=(1,))  # order 1 is Arm B
    trial = harness.trial(1)
    log = harness.store.deliveries(trial.experiment_id, trial.trial_id)
    initial = [e for e in log if e.kind == "delivery" and e.trigger == "initial"]
    assert [e.material for e in initial] == ["treatments.B.foundation", "treatments.B.index"]
    requests = [e for e in log if e.kind == "request" and e.tool == "get_module"]
    assert [e.outcome for e in requests] == [RequestOutcome.ACCEPTED, RequestOutcome.REPEATED, RequestOutcome.REJECTED]
    served = [e for e in log if e.kind == "delivery" and e.trigger == "agent_request"]
    content = b"## Plan\nPlan module.\n"
    assert all(e.sha256 == hashlib.sha256(content).hexdigest() and e.bytes == len(content) for e in served)
    assert len(served) == 2
    assert [e.kind for e in log].count("confirmation") == 2
    assert harness.store.delivered_bytes(trial.experiment_id, trial.trial_id) == sum(e.bytes or 0 for e in log if e.kind == "delivery")
    for event in log:
        assert event.recorded_at is not None


def test_arm_c_delivers_by_phase_rule_only(harness: Harness) -> None:
    harness.launcher.scenario = {"calls": [["get_module", {"id": "plan"}], ["enter_phase", {"name": "build"}]]}
    harness.run(orders=(3,))  # order 3 is Arm C
    trial = harness.trial(3)
    log = harness.store.deliveries(trial.experiment_id, trial.trial_id)
    requests = {e.tool: e.outcome for e in log if e.kind == "request" and e.tool != "list_tools"}
    assert requests == {"get_module": RequestOutcome.REJECTED, "enter_phase": RequestOutcome.ACCEPTED}
    triggers = [(e.trigger, e.material) for e in log if e.kind == "delivery"]
    assert ("phase_rule:build", "treatments.C.modules.build") in triggers
    assert ("initial", "treatments.C.phase_rule.trigger") in triggers
    assert not any(m == "treatments.C.modules.plan" for _, m in triggers)


def test_arm_a_has_no_delivery_channel(harness: Harness) -> None:
    harness.launcher.scenario = {"prompt_file": str(harness.tmp / "prompt-a")}
    harness.run(orders=(2,))  # order 2 is Arm A
    trial = harness.trial(2)
    log = harness.store.deliveries(trial.experiment_id, trial.trial_id)
    assert [(e.trigger, e.material) for e in log] == [("initial", "treatments.A.full_text")]
    assert (harness.tmp / "prompt-a").read_bytes().startswith(b"# Skill\nFoundation.\n## Plan")
    assert "--allowedTools" in harness.launcher.argvs[0] and not any("mcp__" in a for a in harness.launcher.argvs[0])


# Isolation and credentials


def test_api_key_never_reaches_argv_records_or_logs(harness: Harness) -> None:
    harness.launcher.scenario = {"leak": True, "calls": [["get_module", {"id": "plan"}]], "write_files": {"key.txt": f"key={SENTINEL}\n"}}
    summary = harness.run(orders=(1,))
    assert summary.status == "completed"
    assert all(SENTINEL not in a for argv in harness.launcher.argvs for a in argv)
    written = everything_written(harness.store.root)
    assert SENTINEL.encode() not in written
    assert b"[REDACTED]" in written  # the agent printed it; the transcript kept only the redaction


def test_preflight_refuses_when_i2_can_read_protected_paths(harness: Harness) -> None:
    harness.launcher.leaky_paths = {str(harness.store.root)}
    summary = harness.run()
    assert summary.status == "refused" and "can access protected path" in (summary.reason or "")
    assert harness.states() == {}  # no trial was even planned


def test_preflight_refuses_when_sudo_fails(harness: Harness) -> None:
    harness.launcher.probe_error = "sudo: a password is required"
    summary = harness.run()
    assert summary.status == "refused" and "could not be verified" in (summary.reason or "")


def test_preflight_refuses_credential_variables(harness: Harness) -> None:
    harness.launcher.extra_env = ["GITHUB_TOKEN"]
    assert harness.run().status == "refused"


def test_preflight_refuses_modified_launcher(harness: Harness) -> None:
    launcher = harness.trusted / "agent_launcher.py"
    launcher.write_bytes(launcher.read_bytes() + b"# changed\n")
    summary = harness.run()
    assert summary.status == "refused" and "packaged copy" in (summary.reason or "")


def test_session_contamination_halts_without_replacement(harness: Harness) -> None:
    harness.launcher.scenario = {"init": {"skills": ["application-implementation-workflow"]}, "sleep": 5}
    summary = harness.run()
    assert summary.status == "halted"
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED]
    assert summary.not_started == [2, 3]
    trial = harness.trial(1)
    preflight = [e for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id) if e.kind == "session_preflight"]
    assert preflight[0].detail["ok"] is False


@pytest.mark.parametrize(
    "init",
    [
        {"plugins": [{"name": "warp", "path": "x"}]},
        {"mcp_servers": [{"name": "thingamajig", "status": "connected"}, {"name": "other", "status": "connected"}]},
        {"claude_code_version": "9.9.9"},
        {"model": "another-model"},
        {"apiKeySource": "none"},
    ],
)
def test_each_contamination_signal_refuses_the_session(harness: Harness, init: dict[str, Any]) -> None:
    harness.launcher.scenario = {"init": init}
    assert harness.run(orders=(1,)).status == "halted"
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED]


# Trial output (#29 item 5, C5, item 9)

EDITS = {"write_files": {"app.py": "print('changed')\n", "src/new.py": "x = 1\n"}}


def captured(harness: Harness, order: int = 1):  # type: ignore[no-untyped-def]
    trial = harness.trial(order)
    record = harness.store.output(trial.experiment_id, trial.trial_id)
    assert record is not None
    patch = harness.store.output_file(trial.experiment_id, trial.trial_id, "patch.diff").decode()
    snapshot = harness.store.output_file(trial.experiment_id, trial.trial_id, "workspace.tar")
    with tarfile.open(fileobj=io.BytesIO(snapshot)) as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}  # type: ignore[union-attr]
    kinds = [e.kind for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id)]
    return trial, record, patch, files, kinds


@pytest.mark.parametrize(
    ("scenario", "state", "cancel_after"),
    [
        pytest.param(EDITS, TrialState.COMPLETED, None, id="completed"),
        pytest.param({**EDITS, "exit": 3}, TrialState.FAILED, None, id="failed"),
        pytest.param({**EDITS, "sleep": 30}, TrialState.CANCELLED, 20, id="cancelled"),
    ],
)
def test_the_output_is_captured_and_verified_before_the_workspace_is_deleted(
    harness: Harness, scenario: dict[str, Any], state: TrialState, cancel_after: int | None
) -> None:
    harness.launcher.scenario = scenario
    harness.cancel_after = cancel_after
    harness.run(orders=(1,))
    trial, record, patch, files, kinds = captured(harness)
    assert harness.states()[1] == [state]
    assert record.added == ["src/new.py"] and record.modified == ["app.py"] and record.deleted == []
    assert record.evidence_class == "direct_observation"
    assert record.baseline_fixture_sha256 == hashlib.sha256(fixture_tar()).hexdigest()
    assert "-print('baseline')\n+print('changed')" in patch and "+++ b/src/new.py" in patch
    assert files["app.py"] == b"print('changed')\n" and files["src/new.py"] == b"x = 1\n"
    assert kinds.index("output_captured") < kinds.index("workspace_cleaned")
    assert not (harness.launcher.workspaces / str(trial.trial_id)).exists()
    changed = [m for m in harness.store.measurements(trial.experiment_id, trial.trial_id) if m.name == "output_changed_paths"]
    assert changed[0].value == 2 and changed[0].evidence_class is EvidenceClass.DIRECT_OBSERVATION


def test_a_key_written_into_the_workspace_is_masked_in_the_output(harness: Harness) -> None:
    harness.launcher.scenario = {"write_files": {"key.txt": f"key={SENTINEL}\n"}}
    harness.run(orders=(1,))
    _, record, patch, files, kinds = captured(harness)
    masked = b"key=" + b"*" * len(SENTINEL) + b"\n"
    assert files["key.txt"] == masked and record.added == ["key.txt"]
    assert SENTINEL not in patch and "output_key_masked" in kinds


def test_a_deleted_file_is_part_of_the_output(harness: Harness) -> None:
    harness.launcher.scenario = {"delete_files": ["app.py"]}
    harness.run(orders=(1,))
    _, record, patch, files, _ = captured(harness)
    assert record.deleted == ["app.py"] and record.added == [] and "app.py" not in files
    assert "--- a/app.py\n+++ /dev/null" in patch


def test_an_unchanged_workspace_records_an_empty_output(harness: Harness) -> None:
    harness.run(orders=(1,))
    _, record, patch, files, _ = captured(harness)
    assert (record.added, record.modified, record.deleted, patch) == ([], [], [], "")
    assert files == {"app.py": b"print('baseline')\n"}


def test_an_output_that_cannot_be_captured_is_retained_and_halts_the_run(harness: Harness) -> None:
    harness.launcher.scenario = EDITS
    harness.launcher.export_error = "simulated export failure"
    summary = harness.run(orders=(1, 2))
    trial = harness.trial(1)
    assert summary.status == "halted" and "could not be captured" in (summary.reason or "")
    assert harness.states() == {1: [TrialState.COMPLETED], 2: [TrialState.PLANNED]}
    assert harness.store.output(trial.experiment_id, trial.trial_id) is None
    workspace = harness.launcher.workspaces / str(trial.trial_id)
    assert (workspace / "src" / "new.py").exists() and (workspace.stat().st_mode & 0o777) == 0o700
    kinds = [e.kind for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id)]
    assert "output_capture_failed" in kinds and "workspace_cleaned" not in kinds and "workspace_quarantined" in kinds
    assert [e.detail["when"] for e in harness.store.run_events(summary.run_id) if e.kind == "protected_check"] == ["before", "after"]


def test_an_unconfirmed_stop_retains_the_output_without_capturing_it(harness: Harness) -> None:
    harness.launcher.scenario = {**EDITS, "sleep": 30, "ignore_term": True}
    harness.launcher.kill_works = False
    harness.processes.forced = [99999]
    harness.cancel_after = 20
    harness.run(orders=(1,))
    os.killpg(int(harness.launcher.pidfile.read_text().split()[0]), signal.SIGKILL)
    trial = harness.trial(1)
    assert harness.store.output(trial.experiment_id, trial.trial_id) is None
    assert (harness.launcher.workspaces / str(trial.trial_id) / "src" / "new.py").exists()
    kinds = [e.kind for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id)]
    assert "output_retained" in kinds and "workspace_quarantined" in kinds


def test_no_output_is_captured_when_the_agent_never_started(harness: Harness) -> None:
    harness.launcher.prepare_failures = 1
    harness.run(orders=(1,))
    original = harness.trial(1, 0)
    assert harness.store.output(original.experiment_id, original.trial_id) is None
    assert harness.store.output(original.experiment_id, harness.trial(1, 1).trial_id) is not None


def test_two_trials_get_distinct_workspaces_and_the_first_is_gone(harness: Harness) -> None:
    harness.launcher.scenario = {"write_file": True}
    harness.run(orders=(1, 2))
    first, second = harness.trial(1), harness.trial(2)
    events = harness.store.runtime_events(second.experiment_id, second.trial_id)
    verified = next(e for e in events if e.kind == "isolation_verified")
    assert verified.detail["other_workspaces"] == []  # the first workspace was cleaned before the second started
    paths = {
        str(e.detail["workspace"])
        for t in (first, second)
        for e in harness.store.runtime_events(t.experiment_id, t.trial_id)
        if e.kind == "workspace_prepared"
    }
    assert len(paths) == 2
    assert not any(Path(p).exists() for p in paths)


def test_other_workspace_writable_refuses_the_trial(harness: Harness) -> None:
    stale = harness.launcher.workspaces / "stale"
    stale.mkdir()
    stale.chmod(0o2770)
    summary = harness.run(orders=(1,))
    assert summary.status == "halted" and "isolation could not be established" in (summary.reason or "")


# Lifecycle


def test_cancellation_with_confirmed_stop_is_cancelled(harness: Harness) -> None:
    harness.launcher.scenario = {"sleep": 30}
    harness.cancel_after = 20
    summary = harness.run()
    assert summary.status == "cancelled"
    assert harness.states() == {1: [TrialState.CANCELLED], 2: [TrialState.PLANNED], 3: [TrialState.PLANNED]}
    assert summary.not_started == [2, 3]
    trial = harness.trial(1)
    kinds = [e.kind for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id)]
    assert "stop_requested" in kinds and "stop_confirmed" in kinds and "workspace_cleaned" in kinds


def test_unconfirmed_stop_is_interrupted_and_quarantined(harness: Harness) -> None:
    harness.launcher.scenario = {"sleep": 30, "ignore_term": True}
    harness.launcher.kill_works = False
    harness.processes.forced = [99999]
    harness.cancel_after = 20
    summary = harness.run()
    assert summary.status == "halted"
    assert harness.states()[1] == [TrialState.INTERRUPTED]
    trial = harness.trial(1)
    workspace = harness.launcher.workspaces / str(trial.trial_id)
    assert workspace.exists() and (workspace.stat().st_mode & 0o777) == 0o700
    kinds = [e.kind for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id)]
    assert "stop_unconfirmed" in kinds and "workspace_quarantined" in kinds
    os.killpg(int(harness.launcher.pidfile.read_text().split()[0]), signal.SIGKILL)


def test_a_run_after_an_unconfirmed_stop_is_refused_while_a_survivor_remains(harness: Harness) -> None:
    harness.launcher.scenario = {"sleep": 30, "ignore_term": True}
    harness.launcher.kill_works = False
    harness.processes.forced = [99999]
    harness.cancel_after = 20
    first = harness.run(orders=(1,))
    os.killpg(int(harness.launcher.pidfile.read_text().split()[0]), signal.SIGKILL)
    assert first.status == "halted" and harness.states()[1] == [TrialState.INTERRUPTED]

    harness.processes.forced, harness.processes.resident = None, [99999]  # the survivor is still running
    harness.launcher.scenario, harness.cancel_after = {}, None
    second = harness.run(orders=(2,))
    assert second.status == "refused" and "must be contained or confirmed stopped" in (second.reason or "")
    assert 2 not in harness.states()  # nothing was dispatched
    assert [e.kind for e in harness.store.run_events(second.run_id)][-1] == "run_refused"

    harness.processes.resident = []  # the operator contained it
    assert harness.run(orders=(2,)).status == "completed"
    assert harness.states()[2] == [TrialState.COMPLETED]


def test_an_unreadable_process_table_refuses_the_run(harness: Harness) -> None:
    def unreadable(uid: int) -> list[int]:
        raise IsolationError("ps failed")

    harness.processes.of_user = unreadable  # type: ignore[method-assign]
    summary = harness.run(orders=(1,))
    assert summary.status == "refused" and "could not be checked" in (summary.reason or "")


def test_escalation_kills_an_agent_that_ignores_the_stop(harness: Harness) -> None:
    harness.launcher.scenario = {"sleep": 30, "ignore_term": True}
    harness.cancel_after = 20
    summary = harness.run(orders=(1,))
    assert summary.status == "cancelled"
    trial = harness.trial(1)
    kinds = [e.kind for e in harness.store.runtime_events(trial.experiment_id, trial.trial_id)]
    assert "stop_escalated" in kinds and "stop_confirmed" in kinds


def test_time_budget_ends_the_trial_failed(harness: Harness) -> None:
    harness.launcher.scenario = {"sleep": 30}
    summary = harness.run(orders=(1, 2), trial_time_seconds=1)
    assert summary.status == "completed"
    assert harness.states() == {1: [TrialState.FAILED], 2: [TrialState.FAILED]}


def test_agent_failure_is_an_outcome_and_never_retried(harness: Harness) -> None:
    harness.launcher.scenario = {"exit": 3}
    summary = harness.run(orders=(1,))
    assert summary.status == "completed"
    assert harness.states() == {1: [TrialState.FAILED]}


def test_infrastructure_failure_before_start_gets_one_replacement_with_lineage(harness: Harness) -> None:
    harness.launcher.prepare_failures = 1
    summary = harness.run(orders=(1,))
    assert summary.status == "completed"
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED, TrialState.COMPLETED]
    original, replacement = harness.trial(1, 0), harness.trial(1, 1)
    assert replacement.lineage.replaces == original.trial_id


def test_a_replacement_is_never_replaced(harness: Harness) -> None:
    harness.launcher.prepare_failures = 2
    summary = harness.run(orders=(1, 2))
    assert summary.status == "halted" and "replaced at most once" in (summary.reason or "")
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED, TrialState.INFRASTRUCTURE_FAILED]
    assert summary.not_started == [2]


def test_retry_budget_exhaustion_stops_and_escalates(harness: Harness) -> None:
    harness.launcher.fail_on = {1, 3}  # slot 1 fails, its replacement succeeds, then slot 2 fails
    summary = harness.run(orders=(1, 2), max_replacements=1)
    assert summary.status == "halted" and "retry budget exhausted" in (summary.reason or "")
    escalations = [e for e in harness.store.run_events(summary.run_id) if e.kind == "escalation"]
    assert escalations
    assert harness.states() == {
        1: [TrialState.INFRASTRUCTURE_FAILED, TrialState.COMPLETED],
        2: [TrialState.INFRASTRUCTURE_FAILED],
    }


def test_execution_budget_is_enforced(harness: Harness) -> None:
    harness.launcher.prepare_failures = 1
    summary = harness.run(orders=(1, 2), max_attempts=2)
    assert summary.status == "halted" and "execution budget" in (summary.reason or "")
    assert harness.states()[2] == [TrialState.PLANNED]


def replacement_left_planned(harness: Harness, summary: Any) -> None:
    """The planned replacement is reported as not started, and a later plan dispatches it, never the original."""
    original, replacement = harness.trial(1, 0), harness.trial(1, 1)
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED, TrialState.PLANNED]
    assert summary.not_started == [1]
    not_started = [e for e in harness.store.run_events(summary.run_id) if e.kind == "not_started"]
    assert [e.trial_id for e in not_started] == [replacement.trial_id]

    harness.launcher.prepare_failures, harness.launcher.fail_on = 0, set()
    harness.cancel = lambda: False  # type: ignore[method-assign]
    later = harness.run(orders=(1,))
    assert later.status == "completed"
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED, TrialState.COMPLETED]
    assert [trial_id for _, trial_id, _ in later.trials] == [replacement.trial_id]
    assert harness.trial(1, 1).lineage.replaces == original.trial_id
    assert len([t for t in harness.store.trials(original.experiment_id) if t.allocation_order == 1]) == 2
    with pytest.raises(RunPlanError, match="slot 1 is consumed"):
        harness.run(orders=(1,))


def test_a_replacement_left_planned_by_cancellation_runs_under_a_later_plan(harness: Harness) -> None:
    harness.launcher.prepare_failures = 1
    experiment = harness.manifest.experiment_id
    harness.cancel = lambda: len(harness.store.trials(experiment)) > 1  # type: ignore[method-assign]
    summary = harness.run(orders=(1,))
    assert summary.status == "cancelled"
    replacement_left_planned(harness, summary)


def test_a_replacement_left_planned_by_the_execution_budget_runs_under_a_later_plan(harness: Harness) -> None:
    harness.launcher.prepare_failures = 1
    summary = harness.run(orders=(1,), max_attempts=1)
    assert summary.status == "halted" and "execution budget" in (summary.reason or "")
    replacement_left_planned(harness, summary)


def test_launch_failure_before_session_is_infrastructure(harness: Harness) -> None:
    harness.launcher.scenario = {"no_init": True, "result": False, "exit": 1}
    harness.launcher.prepare_failures = 0
    summary = harness.run(orders=(1,), max_replacements=0)
    assert harness.states()[1] == [TrialState.INFRASTRUCTURE_FAILED]
    assert summary.status == "halted"


# Authorization


def test_wrong_digest_is_refused_before_anything_is_recorded(harness: Harness) -> None:
    path, _ = harness.plan()
    with pytest.raises(RunPlanError, match="does not match the authorized digest"):
        harness.runner().run(path, "0" * 64, ApiKey(SENTINEL))
    assert harness.store.runs() == []


def test_modified_plan_is_refused(harness: Harness) -> None:
    path, digest = harness.plan()
    path.write_text(path.read_text().replace("trial_time_seconds: 30", "trial_time_seconds: 99999"))
    with pytest.raises(RunPlanError):
        harness.runner().run(path, digest, ApiKey(SENTINEL))


def test_consumed_slots_cannot_run_again(harness: Harness) -> None:
    harness.run(orders=(1,))
    with pytest.raises(RunPlanError, match="slot 1 is consumed"):
        harness.run(orders=(1, 2))
    assert harness.states() == {1: [TrialState.COMPLETED]}


def test_only_the_plan_slots_start(harness: Harness) -> None:
    harness.run(orders=(2,))
    assert set(harness.states()) == {2}


def test_a_slot_with_the_wrong_arm_is_refused(harness: Harness) -> None:
    path, _ = harness.plan(orders=(1,))
    text = path.read_text().replace("arm: B", "arm: C")
    path.write_text(text)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(RunPlanError, match="the allocation has task"):
        harness.runner().run(path, digest, ApiKey(SENTINEL))


def test_a_planned_trial_from_a_cancelled_run_is_reused(harness: Harness) -> None:
    harness.cancel_after = 0
    harness.run()
    planned = harness.trial(1)
    harness.cancel_after = None
    harness.run()
    assert harness.trial(1).trial_id == planned.trial_id
    assert harness.states()[1] == [TrialState.COMPLETED]


def test_a_second_run_owner_is_refused(harness: Harness) -> None:
    with harness.store.run_lock(), pytest.raises(EvidenceStoreError, match="run lock"):
        harness.run()


# Protected history


def test_protected_ref_mismatch_before_the_run_refuses_it(harness: Harness) -> None:
    harness.refs = {"refs/heads/main": "e" * 40}
    summary = harness.run()
    assert summary.status == "refused" and harness.states() == {}


def test_extra_ref_on_an_exact_repository_refuses_the_run(harness: Harness) -> None:
    harness.refs["refs/heads/new"] = REF_SHA
    assert harness.run().status == "refused"


def test_archive_mismatch_refuses_the_run(harness: Harness) -> None:
    harness.archive = "0" * 64
    assert harness.run().status == "refused"


def test_protected_change_after_a_trial_halts_the_run(harness: Harness) -> None:
    original = harness.runner()
    calls = {"n": 0}

    def changing(url: str) -> dict[str, str]:
        calls["n"] += 1
        return {"refs/heads/main": REF_SHA if calls["n"] == 1 else "f" * 40}

    original.read_refs = changing
    summary = harness.run(runner=original)
    assert summary.status == "halted" and "protected history" in (summary.reason or "")
    assert summary.not_started == [2, 3]


def after_checks(harness: Harness, summary: Any) -> list[Any]:
    return [e for e in harness.store.run_events(summary.run_id) if e.kind == "protected_check" and e.detail["when"] == "after"]


def changing_refs(runner: Runner) -> None:
    calls = {"n": 0}

    def read(url: str) -> dict[str, str]:
        calls["n"] += 1
        return {"refs/heads/main": REF_SHA if calls["n"] == 1 else "f" * 40}

    runner.read_refs = read


def test_a_cancelled_run_still_checks_protected_history_after_its_trial(harness: Harness) -> None:
    harness.launcher.scenario = {"sleep": 30}
    harness.cancel_after = 20
    runner = harness.runner()
    changing_refs(runner)
    summary = harness.run(orders=(1,), runner=runner)
    assert harness.states()[1] == [TrialState.CANCELLED]
    checks = after_checks(harness, summary)
    assert len(checks) == 1 and checks[0].detail["ok"] is False and checks[0].trial_id == harness.trial(1).trial_id
    assert summary.status == "halted" and "protected history" in (summary.reason or "")
    assert any(e.kind == "escalation" and "protected history" in str(e.detail["reason"]) for e in harness.store.run_events(summary.run_id))


@pytest.mark.parametrize(
    "setup",
    [
        pytest.param({"scenario": {"init": {"skills": ["x"]}, "sleep": 5}}, id="contamination"),
        pytest.param({"scenario": {"sleep": 30, "ignore_term": True}, "unconfirmed": True}, id="interrupted"),
    ],
)
def test_a_halted_run_still_checks_protected_history_after_its_trial(harness: Harness, setup: dict[str, Any]) -> None:
    harness.launcher.scenario = setup["scenario"]
    if setup.get("unconfirmed"):
        harness.launcher.kill_works = False
        harness.processes.forced = [99999]
        harness.cancel_after = 20
    summary = harness.run(orders=(1, 2))
    if setup.get("unconfirmed"):
        os.killpg(int(harness.launcher.pidfile.read_text().split()[0]), signal.SIGKILL)
    assert summary.status == "halted"
    checks = after_checks(harness, summary)
    assert len(checks) == 1 and checks[0].detail["ok"] is True and checks[0].trial_id == harness.trial(1).trial_id


def test_a_runner_failure_after_dispatch_still_checks_protected_history(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = harness.runner()

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise OSError("disk full")

    monkeypatch.setattr(runner, "_run_trial", broken)
    path, digest = harness.plan((1,))
    with pytest.raises(OSError, match="disk full"):
        runner.run(path, digest, ApiKey(SENTINEL))
    events = [e for r in harness.store.runs() for e in harness.store.run_events(r.run_id)]
    assert [e.detail["when"] for e in events if e.kind == "protected_check"] == ["before", "after"]


def test_trial_partial_evidence_is_kept_on_every_terminal_path(harness: Harness) -> None:
    harness.launcher.scenario = {"calls": [["get_module", {"id": "plan"}]], "sleep": 30}
    harness.cancel_after = 40
    harness.run(orders=(1,))
    trial = harness.trial(1)
    assert harness.states()[1] == [TrialState.CANCELLED]
    assert harness.store.deliveries(trial.experiment_id, trial.trial_id)
    assert harness.store.transcript(trial.experiment_id, trial.trial_id)
    assert harness.store.measurements(trial.experiment_id, trial.trial_id)
