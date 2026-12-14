"""Deterministic check execution: a task's frozen check suite, run against one trial's stored output (#49).

Slice D of #30 (R42-2; R49-1 to R49-4). For one trial, the engine:

1. holds the store's run lock, because checks run as the same I-2 user as trials (R41-3);
2. takes the trial's admission from the evaluation plan: its task, frozen suite and time limit (R49-2);
3. verifies that no I-2 process remains, the I-2 identity and access, and the trusted launcher and shell;
4. builds a new workspace from the stored trial snapshot, through the trusted launcher's ``prepare`` mode;
5. places a copy of the frozen suite where the I-2 user can read it but not change it, and verifies it;
6. runs the suite with the shell, as the I-2 user, with an empty credential header, under the time limit;
7. stops every I-2 process, cleans the workspace and the suite copy, and confirms the snapshot is unchanged;
8. records one ``CheckResult`` through ``thingamajig.evaluation``.

One suite is one check, decided by its exit status (R49-1). A check that cannot run, or that exceeds its time
limit, is recorded as an ``error``: missing evidence, never a functional failure (R49-2). Isolation is I-2, which
is not a sandbox: the network is open, and the suite is required, not made, to run offline (R49-4).

This module never starts the experimental agent, an adapter or the MCP relay. It reuses the launcher
interface and isolation checks of #41, and writes nothing but the check result.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import os
import platform
import selectors
import subprocess
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import IO, Literal

from thingamajig.evaluation import CheckAdmission, CheckResult, Evaluation, EvaluationError, EvaluatorRef, Observed
from thingamajig.evidence import EvidenceStore, EvidenceStoreError
from thingamajig.isolation import IsolationError, Launcher, ProcessTable, check_probe, check_trusted_file, packaged_script

__all__ = ["CHECK_LIMITS", "MAX_CHECK_OUTPUT_BYTES", "CheckConfig", "CheckExecutionError", "CheckRunner"]

CHECK_LIMITS = [
    "I-2 is not a sandbox: it guards against accidents, not against adversarial code (#29 D10).",
    (
        "Network access is not technically restricted under I-2. The suite is required to run offline, with "
        "pre-provisioned dependencies and local fixtures, but offline execution is neither enforced nor verified (R49-4)."
    ),
    "The same I-2 network conditions apply to every treatment arm (R49-4).",
    "OS-user separation is not complete isolation: the host and its other users' readable files are shared (R41-7).",
    "No agent or operator credential was supplied to the check (R42-2; R41-8).",
]
"""The isolation limits every engine-run check result states (R49-4)."""

MAX_CHECK_OUTPUT_BYTES = 16 * 1024 * 1024
"""Raw output beyond this is cut off, and the cut is stated in the output itself."""

SUITE_NAME = "check-suite"
_CHUNK = 64 * 1024
_UNVERIFIED_SHELL = Observed(unavailable="the preflight did not verify the shell as trusted, so it was not run")
CHECK_NAME = "frozen check suite"


class CheckExecutionError(Exception):
    """A check could not be started at all, so nothing was recorded: the run lock is held, or a precondition failed."""


@dataclass(frozen=True)
class CheckConfig:
    """Host configuration the operator provides for check execution: the same I-2 host as the runner's (#41)."""

    workspaces_root: Path
    runtime_root: Path
    run_group: int
    i2_uid: int
    launcher_path: Path
    shell: Path = Path("/bin/sh")
    protected_paths: tuple[Path, ...] = ()
    stop_confirm_seconds: float = 10.0
    poll_seconds: float = 0.1


@dataclass
class _Run:
    command: list[str]
    started_at: datetime
    elapsed: float
    exit_status: int | None
    timed_out: bool
    error: str | None
    output: bytes


class CheckRunner:
    """Runs one trial's frozen check suite in a new I-2 workspace and records the result."""

    def __init__(
        self,
        store: EvidenceStore,
        launcher: Launcher,
        config: CheckConfig,
        *,
        processes: ProcessTable,
        trusted_launcher: bytes | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.store = store
        self.launcher = launcher
        self.config = config
        self.processes = processes
        self.trusted_launcher = trusted_launcher if trusted_launcher is not None else packaged_script("agent_launcher.py")
        self.clock = clock
        self.retained: str | None = None
        self.shell_version: Observed = _UNVERIFIED_SHELL

    def run(self, experiment_id: str, trial_id: uuid.UUID, *, evaluator: EvaluatorRef) -> CheckResult:
        """Run the trial's frozen suite once and record its result. A check that cannot run is recorded as an error.

        Raises ``CheckExecutionError`` without recording anything when the run lock is held or the trial is not
        admitted (see ``Evaluation.check_admission``).
        """
        evaluation = Evaluation(self.store, experiment_id)
        try:
            with self.store.run_lock():
                admission = evaluation.check_admission(trial_id, evaluator)
                snapshot_sha = self._snapshot_digest(experiment_id, trial_id)
                self.retained = None
                self.shell_version = _UNVERIFIED_SHELL
                result = self._execute(experiment_id, admission)
                problem = self._snapshot_problem(experiment_id, trial_id, snapshot_sha)
                if problem is not None:
                    result = _failed(result, problem)
                recorded = evaluation.record_check(
                    trial_id,
                    check=CHECK_NAME,
                    command=result.command,
                    check_suite_sha256=admission.check_suite_sha256,
                    engine_observed=self._observed(admission),
                    elapsed_seconds=result.elapsed,
                    timed_out=result.timed_out,
                    exit_status=result.exit_status,
                    outcome=_outcome(result),
                    error=result.error,
                    output=result.output,
                    evaluator=evaluator,
                    isolation_limits=list(CHECK_LIMITS),
                    started_at=result.started_at,
                    finished_at=self.store.now(),
                )
        except (EvidenceStoreError, EvaluationError) as err:
            raise CheckExecutionError(str(err)) from err
        if self.retained is not None:
            raise CheckExecutionError(f"the result is recorded, but {self.retained}; the operator must remove what remains")
        return recorded

    # Snapshot (R42-2: "Preserve the original trial snapshot.")

    def _snapshot_digest(self, experiment_id: str, trial_id: uuid.UUID) -> str:
        record = self.store.output(experiment_id, trial_id)
        if record is None:
            raise CheckExecutionError(f"trial {trial_id} has no captured output to check")
        return record.snapshot_sha256

    def _snapshot_problem(self, experiment_id: str, trial_id: uuid.UUID, expected: str) -> str | None:
        try:
            record = self.store.output(experiment_id, trial_id)
            content = self.store.output_file(experiment_id, trial_id, "workspace.tar")
        except EvidenceStoreError as err:
            return f"the stored trial snapshot could not be verified after the check: {err}"
        if record is None or record.snapshot_sha256 != expected or hashlib.sha256(content).hexdigest() != expected:
            return "the stored trial snapshot changed during the check"
        return None

    # One execution

    def _execute(self, experiment_id: str, admission: CheckAdmission) -> _Run:
        config = self.config
        token = f"check-{uuid.uuid4().hex}"
        workspace = config.workspaces_root / token
        suite_dir = config.runtime_root / token
        suite = suite_dir / SUITE_NAME
        command = [str(config.shell), str(suite)]
        started_at = self.store.now()
        begun = self.clock()

        def refused(reason: str) -> _Run:
            return _Run(command, started_at, max(0.0, self.clock() - begun), None, False, reason, b"")

        try:
            content = self.store.material(experiment_id, admission.check_suite_sha256)
            snapshot = self.store.output_file(experiment_id, admission.trial_id, "workspace.tar")
        except EvidenceStoreError as err:
            return refused(f"the frozen suite or the trial snapshot could not be read: {err}")
        problem = self._preflight()
        if problem is not None:
            return refused(f"isolation could not be verified: {problem}")
        # Only a shell the preflight verified is ever executed, here or for the suite (R42-2; R49-3).
        self.shell_version = _shell_version(config.shell)
        created: list[Path] = []
        try:
            problem = self._place(workspace, suite_dir, suite, content, created)
            if problem is None:
                problem = self._prepare(workspace, snapshot, suite, suite_dir, admission.check_suite_sha256)
            if problem is not None:
                return refused(problem)
            return self._launch(command, workspace, admission.time_limit_seconds)
        finally:
            self.retained = self._cleanup(workspace, suite_dir, suite, created)

    def _preflight(self) -> str | None:
        """No I-2 process remains, the I-2 identity and access hold, and the launcher and shell are trusted."""
        config = self.config
        try:
            remaining = self.processes.of_user(config.i2_uid)
        except IsolationError as err:
            return f"the I-2 user's processes could not be checked: {err}"
        if remaining:
            return f"processes of the I-2 user remain: {', '.join(map(str, remaining))}"
        denied = [self.store.root, *config.protected_paths]
        try:
            report = self.launcher.probe([*denied, config.workspaces_root, config.runtime_root])
        except IsolationError as err:
            return str(err)
        problems = check_probe(
            report,
            user=self.launcher.user,
            uid=config.i2_uid,
            denied=denied,
            writable=(),
            write_denied=(config.workspaces_root, config.runtime_root),
        )
        gids = frozenset(report.groups)
        trusted_launcher = hashlib.sha256(self.trusted_launcher).hexdigest()
        problems += check_trusted_file(config.launcher_path, untrusted_uid=config.i2_uid, untrusted_gids=gids, expected_sha256=trusted_launcher)
        problems += check_trusted_file(config.shell, untrusted_uid=config.i2_uid, untrusted_gids=gids)
        return "; ".join(problems) if problems else None

    def _place(self, workspace: Path, suite_dir: Path, suite: Path, content: bytes, created: list[Path]) -> str | None:
        """Create the workspace, and the suite copy that the I-2 user may read but never change."""
        group = self.config.run_group
        try:
            workspace.mkdir(mode=0o700)
            created.append(workspace)
            os.chown(workspace, -1, group)
            os.chmod(workspace, 0o2770)
            suite_dir.mkdir(mode=0o700)
            created.append(suite_dir)
            os.chown(suite_dir, -1, group)
            os.chmod(suite_dir, 0o750)
            descriptor = os.open(suite, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            created.append(suite)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(content)
            os.chown(suite, -1, group)
            os.chmod(suite, 0o640)
        except OSError as err:
            return f"the check workspace or suite copy could not be created: {err}"
        return None

    def _prepare(self, workspace: Path, snapshot: bytes, suite: Path, suite_dir: Path, suite_sha256: str) -> str | None:
        """Extract the snapshot as the I-2 user, then verify its access: the workspace, and the suite read-only."""
        try:
            self.launcher.prepare(workspace, snapshot)
            report = self.launcher.probe([workspace, suite, suite_dir])
        except IsolationError as err:
            return f"the check workspace could not be prepared: {err}"
        problems = check_probe(report, user=self.launcher.user, uid=self.config.i2_uid, denied=(), writable=[workspace], write_denied=[suite, suite_dir])
        if not report.checks.get(str(suite), {}).get("read"):
            problems.append(f"the I-2 user cannot read the suite copy {suite}")
        # R42-2: the frozen definitions are protected from the evaluated code, and verified before they run.
        problems += check_trusted_file(suite, untrusted_uid=self.config.i2_uid, untrusted_gids=frozenset(report.groups), expected_sha256=suite_sha256)
        return "isolation could not be verified: " + "; ".join(problems) if problems else None

    def _launch(self, command: list[str], workspace: Path, limit: int) -> _Run:
        """Run the suite under ``limit`` seconds. Elapsed time is measured from the launch (R49-2).

        Output is read as it arrives and at most ``MAX_CHECK_OUTPUT_BYTES`` of it is kept, so output cannot
        exhaust the engine before the limit. No wait is unbounded: the limit, and then the stop's confirmation,
        bound every read and wait, even when the stop fails.
        """
        argv = self.launcher.agent_argv(workspace, self.config.shell, command[1:])
        started_at = self.store.now()
        begun = self.clock()
        try:
            proc = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=_minimal_env(), start_new_session=True
            )
        except OSError as err:
            return _Run(command, started_at, max(0.0, self.clock() - begun), None, False, f"the suite could not be started: {err}", b"")
        assert proc.stdin is not None and proc.stdout is not None
        output = _Output(MAX_CHECK_OUTPUT_BYTES)
        try:
            # An empty header: the launcher's clean environment, with no credential (R42-2; R41-8).
            try:
                proc.stdin.write(b'{"env": {}}\n')
                proc.stdin.close()
            except OSError:
                pass  # the launcher ended before reading it; its exit status and output say why
            deadline = begun + limit
            timed_out = not (self._drain(proc.stdout, output, deadline) and _wait(proc, deadline - self.clock()))
            elapsed = max(0.0, self.clock() - begun)
            stop_problem = None
            if timed_out:
                stop_problem = self._stop()
                stop_deadline = self.clock() + self.config.stop_confirm_seconds
                self._drain(proc.stdout, output, stop_deadline)
                _wait(proc, stop_deadline - self.clock())
            survivors = self._settle(proc)
        finally:
            proc.stdout.close()
        problems = "; ".join(p for p in (stop_problem, survivors) if p is not None) or None
        if timed_out:
            if problems is None:
                reason = f"the check exceeded its time limit of {limit} s and was stopped (R49-2)"
            else:
                reason = f"the check exceeded its time limit of {limit} s, and its stop could not be confirmed: {problems} (R49-2)"
            return _Run(command, started_at, elapsed, None, True, reason, output.content())
        if problems is not None:
            return _Run(command, started_at, elapsed, None, False, problems, output.content())
        if proc.returncode is None or proc.returncode < 0:
            ended = "an unknown cause" if proc.returncode is None else f"signal {-proc.returncode}"
            return _Run(command, started_at, elapsed, None, False, f"the suite was ended by {ended}", output.content())
        return _Run(command, started_at, elapsed, proc.returncode, False, None, output.content())

    def _drain(self, stream: IO[bytes], output: _Output, deadline: float) -> bool:
        """Read ``stream`` into ``output`` until it ends (True) or ``deadline`` passes (False)."""
        with selectors.DefaultSelector() as selector:
            selector.register(stream, selectors.EVENT_READ)
            while True:
                remaining = deadline - self.clock()
                if remaining <= 0:
                    return False
                if not selector.select(min(remaining, self.config.poll_seconds * 10)):
                    continue
                chunk = os.read(stream.fileno(), _CHUNK)
                if not chunk:
                    return True
                output.add(chunk)

    def _stop(self) -> str | None:
        """Ask the launcher to stop every I-2 process. Returns why it could not, or None."""
        try:
            self.launcher.kill_all()
        except IsolationError as err:
            return f"the launcher could not stop the I-2 user's processes: {err}"
        return None

    def _settle(self, proc: subprocess.Popen[bytes]) -> str | None:
        """Confirm, within the stop confirmation time, that the suite and everything it started have stopped.

        Returns why not, or None. Nothing here waits without a bound.
        """
        deadline = self.clock() + self.config.stop_confirm_seconds
        problems: list[str] = []
        try:
            remaining = self.processes.of_user(self.config.i2_uid)
            if remaining:
                stop_problem = self._stop()
                if stop_problem is not None:
                    problems.append(stop_problem)
            while remaining and self.clock() < deadline:
                time.sleep(self.config.poll_seconds)
                remaining = self.processes.of_user(self.config.i2_uid)
        except IsolationError as err:
            problems.append(f"the I-2 user's processes could not be checked: {err}")
            remaining = []
        if proc.poll() is None:
            proc.kill()
            if not _wait(proc, max(self.config.poll_seconds, deadline - self.clock())):
                problems.append(f"the launcher process {proc.pid} did not end")
        if remaining:
            problems.append(f"processes the suite started could not be confirmed stopped: {', '.join(map(str, remaining))}")
        return "; ".join(problems) if problems else None

    def _cleanup(self, workspace: Path, suite_dir: Path, suite: Path, created: list[Path]) -> str | None:
        problems: list[str] = []
        if workspace in created:
            try:
                self.launcher.clean(workspace)
                workspace.rmdir()
            except (IsolationError, OSError) as err:
                problems.append(f"the check workspace could not be removed: {err}")
        if suite in created:
            suite.unlink(missing_ok=True)
        if suite_dir in created:
            try:
                suite_dir.rmdir()
            except OSError as err:
                problems.append(f"the suite copy's directory could not be removed: {err}")
        return "; ".join(problems) if problems else None

    # Metadata (R49-3)

    def _observed(self, admission: CheckAdmission) -> dict[str, Observed]:
        return {
            "engine_version": _metadata_version("thingamajig"),
            "launcher_sha256": Observed(value=hashlib.sha256(self.trusted_launcher).hexdigest()),
            "check_suite_sha256": Observed(value=admission.check_suite_sha256),
            "shell_path": Observed(value=str(self.config.shell)),
            "shell_version": self.shell_version,
            "host_os": Observed(value=f"{platform.system()} {platform.release()}"),
            "host_architecture": Observed(value=platform.machine()) if platform.machine() else Observed(unavailable="the platform reports none"),
            "python_version": Observed(value=platform.python_version()),
            "pydantic_version": _metadata_version("pydantic"),
        }


def _outcome(run: _Run) -> Literal["pass", "fail", "error"]:
    if run.error is not None or run.exit_status is None:
        return "error"
    return "pass" if run.exit_status == 0 else "fail"


def _failed(run: _Run, reason: str) -> _Run:
    return _Run(run.command, run.started_at, run.elapsed, None, run.timed_out, reason if run.error is None else f"{run.error}; {reason}", run.output)


class _Output:
    """Raw output, kept up to ``cap`` bytes as it arrives. The rest is counted and discarded."""

    def __init__(self, cap: int) -> None:
        self.cap = cap
        self.kept = bytearray()
        self.total = 0

    def add(self, chunk: bytes) -> None:
        self.total += len(chunk)
        room = self.cap - len(self.kept)
        if room > 0:
            self.kept += chunk[:room]

    def content(self) -> bytes:
        if self.total <= self.cap:
            return bytes(self.kept)
        return bytes(self.kept) + f"\n[thingamajig: output cut at {self.cap} of {self.total} bytes]\n".encode()


def _wait(proc: subprocess.Popen[bytes], seconds: float) -> bool:
    """Wait at most ``seconds`` for ``proc`` to end. Returns whether it ended."""
    try:
        proc.wait(timeout=max(0.0, seconds))
    except subprocess.TimeoutExpired:
        return False
    return True


def _metadata_version(distribution: str) -> Observed:
    try:
        return Observed(value=importlib.metadata.version(distribution))
    except importlib.metadata.PackageNotFoundError:
        return Observed(unavailable=f"the {distribution} distribution reports no version")


def _shell_version(shell: Path) -> Observed:
    """The shell's own report of its version, when it gives one. Many POSIX shells, such as dash, give none."""
    try:
        done = subprocess.run([str(shell), "--version"], capture_output=True, timeout=5, check=False, env=_minimal_env())
    except (OSError, subprocess.TimeoutExpired) as err:
        return Observed(unavailable=f"the shell could not report its version: {err}")
    first = done.stdout.decode(errors="replace").strip().splitlines()
    if done.returncode != 0 or not first:
        return Observed(unavailable="the shell reports no version")
    return Observed(value=first[0])


def _minimal_env() -> dict[str, str]:
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}

