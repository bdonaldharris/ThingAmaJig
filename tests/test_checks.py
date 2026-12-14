"""Deterministic check execution (#49): the frozen suite, run against a trial's stored output in a new I-2 workspace."""

import hashlib
import io
import json
import os
import signal
import subprocess
import sys
import tarfile
import time
import tracemalloc
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from conftest import DefinitionFiles
from test_evaluation import CHECKS, Harness

from thingamajig import agent_launcher, checks
from thingamajig.checks import CHECK_LIMITS, CheckConfig, CheckExecutionError, CheckRunner
from thingamajig.evaluation import SUITE_REPORTED, EvaluationError
from thingamajig.isolation import IsolationError, ProbeReport, packaged_script
from thingamajig.outcomes import comparison_eligibility, trace_trial

FAKE_UID = 4242

# Stands in for the trusted launcher's ``run`` mode: read the header line, keep a copy of it, record the
# process group so ``kill_all`` can stop it, then replace itself with the suite under a clean environment.
RUN_MODE = """
import json, os, sys
header = sys.stdin.buffer.readline()
base, workspace, executable, *args = sys.argv[1:]
with open(os.path.join(base, "header.json"), "wb") as f:
    f.write(header)
with open(os.path.join(base, "pids"), "a") as f:
    f.write(f"{os.getpgrp()}\\n")
env = {"PATH": "/usr/bin:/bin", "HOME": workspace, "LANG": "C.UTF-8", **json.loads(header)["env"]}
os.chdir(workspace)
os.execve(executable, [executable, *args], env)
"""


def snapshot_tar() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        data = b"print('hello')\n"
        info = tarfile.TarInfo("app.py")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeLauncher:
    """The launcher's modes without sudo: check workspaces are the I-2 user's, the suite copy is read-only to it."""

    user = "i2-test"

    def __init__(self, base: Path, workspaces: Path) -> None:
        self.base = base
        self.workspaces = workspaces
        self.probe_error: str | None = None
        self.leaky: set[str] = set()
        self.argvs: list[list[str]] = []
        self.prepared: list[Path] = []

    def probe(self, paths: Sequence[Path]) -> ProbeReport:
        if self.probe_error:
            raise IsolationError(self.probe_error)
        checks = {}
        for path in paths:
            exists = os.path.lexists(path)
            workspace = path.parent == self.workspaces and path.name.startswith("check-")
            suite = path.name == "check-suite"
            leaky = str(path) in self.leaky
            checks[str(path)] = {"exists": exists, "read": exists and (workspace or suite or leaky), "write": exists and (workspace or leaky)}
        return ProbeReport(uid=FAKE_UID, euid=FAKE_UID, user=self.user, groups=(FAKE_UID,), env_names=("PATH",), checks=checks)

    def prepare(self, workspace: Path, fixture: bytes) -> dict[str, Any]:
        self.prepared.append(workspace)
        result = agent_launcher.prepare(workspace, fixture)
        (self.base / "seen").write_text("\n".join(sorted(p.name for p in workspace.iterdir())))
        return result

    def agent_argv(self, workspace: Path, executable: Path, args: Sequence[str]) -> list[str]:
        argv = [sys.executable, "-I", "-c", RUN_MODE, str(self.base), str(workspace), str(executable), *args]
        self.argvs.append(argv)
        return argv

    def export(self, workspace: Path) -> bytes:
        raise AssertionError("check execution never exports a workspace")

    def clean(self, workspace: Path) -> None:
        agent_launcher.clean(workspace)

    def kill_all(self) -> None:
        pids = self.base / "pids"
        for line in pids.read_text().split() if pids.exists() else []:
            try:
                os.killpg(int(line), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


class FakeProcesses:
    def __init__(self) -> None:
        self.remaining: list[int] = []

    def of_user(self, uid: int) -> list[int]:
        return list(self.remaining)

    def survivors(self, root_pid: int, uid: int | None) -> list[int]:
        return list(self.remaining)


class Host:
    """A recorded experiment, one completed trial with a real snapshot, and a fake I-2 host."""

    def __init__(self, root: Path, files: DefinitionFiles, suite: bytes, limit: int = 600) -> None:
        data = files.data()
        data["tasks"][0]["check_suite"] = files.material("checks.sh", suite)
        self.harness = Harness(root, files, data)
        self.harness.limits = {task: limit for task in self.harness.limits}
        self.snapshot = snapshot_tar()
        self.trial = self.harness.trial(1, snapshot=self.snapshot)
        self.harness.plan()
        base = root / "host"
        base.mkdir()
        self.workspaces = base / "workspaces"
        self.runtime = base / "runtime"
        for directory in (self.workspaces, self.runtime):
            directory.mkdir(mode=0o755)
        launcher_path = base / "launcher.py"
        launcher_path.write_bytes(packaged_script("agent_launcher.py"))
        launcher_path.chmod(0o644)
        self.launcher = FakeLauncher(base, self.workspaces)
        self.processes = FakeProcesses()
        self.config = CheckConfig(
            workspaces_root=self.workspaces,
            runtime_root=self.runtime,
            run_group=os.getgid(),
            i2_uid=FAKE_UID,
            launcher_path=launcher_path,
            stop_confirm_seconds=1.0,
            poll_seconds=0.01,
        )
        self.base = base

    @property
    def evaluation(self) -> Any:
        return self.harness.evaluation

    def runner(self, **overrides: Any) -> CheckRunner:
        return CheckRunner(self.harness.store, self.launcher, overrides.get("config", self.config), processes=self.processes)

    def run(self) -> Any:
        return self.runner().run(self.harness.experiment, self.trial, evaluator=CHECKS)


@pytest.fixture
def host_factory(tmp_path: Path, definition_files: DefinitionFiles) -> Any:
    def make(suite: bytes, limit: int = 600) -> Host:
        return Host(tmp_path, definition_files, suite, limit)

    return make


PASSING = b"""set -e
echo "tool: sh"
test -f app.py
env
"""


def test_a_passing_suite_runs_on_the_stored_snapshot_and_records_a_direct_observation(host_factory: Any) -> None:
    host = host_factory(PASSING)
    output_before = host.harness.store.output(host.harness.experiment, host.trial)
    result = host.run()
    assert result.outcome == "pass" and result.exit_status == 0 and result.error is None and not result.timed_out
    assert result.check_suite_sha256 == host.harness.store.definition(host.harness.experiment).definition.tasks[0].check_suite.sha256
    # One check per suite, run by the shell (R49-1); the limit is the plan's (R49-2).
    assert result.command[0] == "/bin/sh" and result.command[1].endswith("/check-suite")
    assert str(host.trial) not in " ".join(result.command)
    assert result.time_limit_seconds == 600 and result.elapsed_seconds >= 0
    # Engine-observed metadata, apart from what the suite reports in its output (R49-3).
    observed = result.engine_observed
    assert {"engine_version", "launcher_sha256", "check_suite_sha256", "shell_path", "shell_version", "host_os", "host_architecture", "python_version", "pydantic_version"} <= set(observed)
    assert observed["launcher_sha256"].value == hashlib.sha256(packaged_script("agent_launcher.py")).hexdigest()
    assert all((o.value is None) != (o.unavailable is None) for o in observed.values())
    assert result.suite_reported == SUITE_REPORTED
    output = host.evaluation.blob(result.output_sha256)
    assert b"tool: sh" in output
    # The network limit is stated, never claimed away (R49-4).
    assert result.isolation_limits == CHECK_LIMITS
    assert any("not technically restricted" in limit for limit in result.isolation_limits)
    # The snapshot was extracted into a new workspace, which is gone; the stored output is unchanged.
    assert (host.base / "seen").read_text() == "app.py"
    assert list(host.workspaces.iterdir()) == [] and list(host.runtime.iterdir()) == []
    assert host.harness.store.output(host.harness.experiment, host.trial) == output_before
    assert host.harness.store.output_file(host.harness.experiment, host.trial, "workspace.tar") == host.snapshot


def test_no_credential_reaches_the_suite(host_factory: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-for-checks")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp-test")
    host = host_factory(PASSING)
    result = host.run()
    assert json.loads((host.base / "header.json").read_text()) == {"env": {}}
    output = host.evaluation.blob(result.output_sha256)
    assert b"sk-test" not in output and b"ghp-test" not in output
    assert b"ANTHROPIC_API_KEY" not in output and b"GITHUB_TOKEN" not in output


def test_a_failing_suite_is_a_fail_with_its_exit_status(host_factory: Any) -> None:
    host = host_factory(b"echo 'assertion failed'\nexit 3\n")
    result = host.run()
    assert result.outcome == "fail" and result.exit_status == 3 and result.error is None
    assert host.evaluation.blob(result.output_sha256) == b"assertion failed\n"


def test_a_suite_over_its_time_limit_is_stopped_and_recorded_as_an_error(host_factory: Any) -> None:
    host = host_factory(b"sleep 30\n", limit=1)
    result = host.run()
    assert result.outcome == "error" and result.timed_out and result.exit_status is None
    assert result.time_limit_seconds == 1 and 1 <= result.elapsed_seconds < 15
    assert result.error is not None and "time limit of 1 s" in result.error
    # A timeout is missing evidence, not a functional failure (R49-2), and another run is allowed.
    host.harness.prepare_interventions(host.trial)
    reasons = [r for c in comparison_eligibility(host.harness.store, host.harness.experiment) for r in c.reasons]
    assert any("check results: only errors" in r for r in reasons)
    assert any("time limit" in line for line in trace_trial(host.harness.store, host.harness.experiment, host.trial).checks)
    host.run()
    assert [c.outcome for c in host.evaluation.checks(host.trial)] == ["error", "error"]
    assert list(host.workspaces.iterdir()) == []


def test_a_failed_stop_is_bounded_and_recorded_as_unconfirmed(host_factory: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    # The stop fails, and a process the suite started keeps the output open: nothing may wait for it (R49-2).
    host = host_factory(b"sleep 8 &\nsleep 8\n", limit=1)
    really_stop = host.launcher.kill_all

    def refused() -> None:
        raise IsolationError("sudo: a password is required")

    monkeypatch.setattr(host.launcher, "kill_all", refused)
    begun = time.monotonic()
    try:
        result = host.run()
    finally:
        really_stop()
    assert time.monotonic() - begun < 6, "the engine waited for the suite instead of its stop confirmation time"
    assert result.outcome == "error" and result.timed_out and result.exit_status is None
    assert 1 <= result.elapsed_seconds < 5
    assert result.error is not None and "stop could not be confirmed" in result.error and "sudo: a password is required" in result.error
    assert "and was stopped" not in result.error


def test_runaway_output_is_capped_while_it_is_read(host_factory: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checks, "MAX_CHECK_OUTPUT_BYTES", 4096)
    host = host_factory(b"yes\n", limit=1)
    result = host.run()
    assert result.outcome == "error" and result.timed_out
    output = host.evaluation.blob(result.output_sha256)
    assert output.startswith(b"y\ny\n") and len(output) < 4096 + 200
    assert b"[thingamajig: output cut at 4096 of " in output


def test_engine_memory_does_not_grow_with_the_suites_output(host_factory: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checks, "MAX_CHECK_OUTPUT_BYTES", 4096)
    host = host_factory(b"head -c 67108864 /dev/zero\n")
    tracemalloc.start()
    try:
        result = host.run()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert result.outcome == "pass"
    assert b"output cut at 4096 of 67108864 bytes" in host.evaluation.blob(result.output_sha256)
    assert peak < 16 * 1024 * 1024, f"the engine held {peak} bytes while reading 64 MiB of output"


def test_output_keeps_at_most_its_cap_as_it_arrives() -> None:
    output = checks._Output(10)
    for _ in range(1000):
        output.add(b"0123456789abcdef")
        assert len(output.kept) <= 10
    assert output.total == 16000
    assert output.content() == b"0123456789\n[thingamajig: output cut at 10 of 16000 bytes]\n"
    small = checks._Output(10)
    small.add(b"abc")
    assert small.content() == b"abc"


@pytest.mark.parametrize("failure", ["untrusted shell", "probe refused"])
def test_a_shell_the_preflight_did_not_verify_is_never_executed(host_factory: Any, failure: str) -> None:
    host = host_factory(PASSING)
    marker = host.base / "shell-ran"
    shell = host.base / "shell"
    shell.write_text(f"#!/bin/sh\ntouch {marker}\nexec /bin/sh \"$@\"\n")
    shell.chmod(0o777 if failure == "untrusted shell" else 0o755)
    host.config = CheckConfig(**{**host.config.__dict__, "shell": shell})
    if failure == "probe refused":
        host.launcher.probe_error = "sudo refused"
    result = host.run()
    assert result.outcome == "error" and result.error is not None and "isolation could not be verified" in result.error
    assert not marker.exists()
    observed = result.engine_observed["shell_version"]
    assert observed.value is None and observed.unavailable is not None and "did not verify the shell" in observed.unavailable
    assert host.launcher.argvs == []


def test_a_verified_shell_reports_its_version_before_the_suite_runs(host_factory: Any) -> None:
    host = host_factory(PASSING)
    marker = host.base / "shell-ran"
    shell = host.base / "shell"
    shell.write_text(f"#!/bin/sh\nif [ \"$1\" = --version ]; then echo 'test-sh 2.0'; exit 0; fi\ntouch {marker}\nexec /bin/sh \"$@\"\n")
    shell.chmod(0o755)
    host.config = CheckConfig(**{**host.config.__dict__, "shell": shell})
    result = host.run()
    assert result.outcome == "pass"
    assert result.engine_observed["shell_version"].value == "test-sh 2.0"
    assert marker.exists()


def test_a_trial_with_a_pass_or_fail_result_is_not_run_again(host_factory: Any) -> None:
    host = host_factory(PASSING)
    host.run()
    with pytest.raises(CheckExecutionError, match="already has a pass check result"):
        host.run()
    assert len(host.evaluation.checks(host.trial)) == 1
    assert len(host.launcher.argvs) == 1


@pytest.mark.parametrize(
    ("setup", "expected"),
    [
        (lambda h: setattr(h.launcher, "probe_error", "sudo refused"), "sudo refused"),
        (lambda h: h.processes.remaining.append(999), "processes of the I-2 user remain"),
        (lambda h: h.config.launcher_path.write_bytes(b"tampered"), "does not match the engine's packaged copy"),
        (lambda h: h.launcher.leaky.add(str(h.harness.store.root)), "can access protected path"),
        (lambda h: h.launcher.leaky.add(str(h.runtime)), "can write to"),
    ],
)
def test_checks_fail_closed_when_isolation_cannot_be_verified(host_factory: Any, setup: Any, expected: str) -> None:
    host = host_factory(PASSING)
    setup(host)
    result = host.run()
    assert result.outcome == "error" and result.exit_status is None
    assert result.error is not None and "isolation could not be verified" in result.error and expected in result.error
    assert host.launcher.argvs == [] and host.launcher.prepared == []
    assert list(host.workspaces.iterdir()) == []


def test_a_suite_copy_the_i2_user_could_change_is_never_run(host_factory: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    host = host_factory(PASSING)
    original = host.launcher.probe

    def writable_suite(paths: Sequence[Path]) -> ProbeReport:
        report = original(paths)
        for name, check in report.checks.items():
            if name.endswith("/check-suite"):
                check["write"] = True
        return report

    monkeypatch.setattr(host.launcher, "probe", writable_suite)
    result = host.run()
    assert result.outcome == "error" and result.error is not None and "check-suite" in result.error
    assert host.launcher.argvs == []
    assert list(host.workspaces.iterdir()) == [] and list(host.runtime.iterdir()) == []


def test_a_changed_frozen_suite_is_refused(host_factory: Any) -> None:
    host = host_factory(PASSING)
    store, experiment = host.harness.store, host.harness.experiment
    suite_sha = store.definition(experiment).definition.tasks[0].check_suite.sha256
    material = store.root / "experiments" / experiment / "materials" / suite_sha
    material.chmod(0o644)
    material.write_bytes(b"exit 0 # changed\n")
    result = host.run()
    assert result.outcome == "error" and result.error is not None and "could not be read" in result.error
    assert host.launcher.argvs == []


def test_checks_wait_for_the_run_lock_and_record_nothing_without_it(host_factory: Any) -> None:
    host = host_factory(PASSING)
    with host.harness.store.run_lock(), pytest.raises(CheckExecutionError, match="run lock"):
        host.run()
    assert host.evaluation.checks(host.trial) == []


def test_checks_need_the_plan_and_a_declared_evaluator(host_factory: Any) -> None:
    host = host_factory(PASSING)
    other = CHECKS.model_copy(update={"name": "other"})
    with pytest.raises(CheckExecutionError, match="not declared"):
        host.runner().run(host.harness.experiment, host.trial, evaluator=other)
    assert host.launcher.argvs == [] and host.evaluation.checks(host.trial) == []


def test_the_plan_fixes_one_limit_per_task_with_no_gaps(tmp_path: Path, definition_files: DefinitionFiles) -> None:
    harness = Harness(tmp_path, definition_files)
    harness.trial(1)
    task = next(iter(harness.limits))
    with pytest.raises(EvaluationError, match="no check time limit for task"):
        harness.evaluation.create_plan(audit_size=1, audit_seed=7, check_time_limits={}, created_by="operator")
    with pytest.raises(EvaluationError, match="tasks the definition does not"):
        harness.evaluation.create_plan(audit_size=1, audit_seed=7, check_time_limits={task: 60, "ghost": 60}, created_by="operator")
    with pytest.raises(EvaluationError, match="invalid evaluation plan"):
        harness.evaluation.create_plan(audit_size=1, audit_seed=7, check_time_limits={task: 0}, created_by="operator")
    assert harness.evaluation.create_plan(audit_size=1, audit_seed=7, check_time_limits={task: 60}, created_by="operator").check_time_limits == {task: 60}


def test_check_execution_loads_no_agent_adapter_or_relay() -> None:
    code = (
        "import sys, thingamajig.checks; "
        "print(sorted(m for m in sys.modules if m.startswith('thingamajig.')))"
    )
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True, env={**os.environ})
    loaded = set(json.loads(done.stdout.replace("'", '"')))
    assert not loaded & {"thingamajig.adapter", "thingamajig.claude_code", "thingamajig.mcp_relay", "thingamajig.runner", "thingamajig.agent_launcher"}


def test_the_suite_reported_marker_matches_the_record_type() -> None:
    from thingamajig.evaluation import CheckResult

    assert CheckResult.model_fields["suite_reported"].annotation.__args__ == (SUITE_REPORTED,)  # type: ignore[union-attr]
