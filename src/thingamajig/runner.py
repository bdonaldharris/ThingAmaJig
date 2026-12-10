"""The sequential trial runner (#41; #30 R30-4; R41-3, R41-4, R41-7 to R41-10).

``Runner.run`` is a synchronous engine call owned by the process that invokes it (R41-4). It runs the trials of
one authorized run plan, one at a time, and keeps every run and trial state durable in the evidence store, so a
CLI or a separate owner process can call it the same way (#31).

Every gate fails closed. Before any trial starts, the runner refuses the run unless:

- the plan's exact bytes have the digest the operator supplies, and the plan matches the recorded experiment;
- no slot in the plan has been consumed by an earlier start;
- the launcher, the relay and the agent executable cannot be modified by the I-2 user;
- the I-2 user is who it should be, carries no credentials, and cannot read the evidence store, the plan, the
  module files or the other protected paths;
- every protected ref and archive still has its expected value.

During a trial, the agent runs only as the I-2 user, in its own workspace, with guidance served only through the
runner's delivery socket. Its session metadata must show no skills, plugins or MCP servers beyond the arm's.

A cancellation is a recorded request. The runner stops dispatching, asks the agent to stop, then kills every
I-2 process. A trial becomes ``cancelled`` only once the process table shows no survivor; otherwise it becomes
``interrupted``, its workspace is quarantined, and the run halts (R41-3).
"""

from __future__ import annotations

import hashlib
import json
import os
import selectors
import signal
import subprocess
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Literal

from thingamajig.adapter import Adapter, AdapterSession, ApiKey, LaunchSpec
from thingamajig.definition import Arm, ExperimentDefinition, Strategy
from thingamajig.delivery import ArmPolicy, DeliveryError, DeliveryServer, Served
from thingamajig.evidence import (
    DetailValue,
    EvidenceClass,
    EvidenceStore,
    EvidenceStoreError,
    IsolationRecord,
    OutputRecord,
    RequestOutcome,
    RunRecord,
    TrialRecord,
    TrialState,
)
from thingamajig.isolation import (
    I2_LIMITS,
    IsolationError,
    Launcher,
    ProcessTable,
    check_probe,
    check_trusted_file,
    host_platform,
    packaged_script,
)
from thingamajig.output import OutputError, compare_workspace
from thingamajig.protected import ArchiveHasher, RefReader, check_protected, git_ls_remote, https_sha256
from thingamajig.runplan import (
    MAX_STAGE_A_REPLACEMENTS,
    LoadedRunPlan,
    PlanSlot,
    Protected,
    RunPlanError,
    parse_run_plan,
    plan_problems,
)

__all__ = ["RunSummary", "Runner", "RunnerConfig"]

SERVER_NAME = "thingamajig"
I2_DESCRIPTION = (
    "I-2: a per-trial workspace extracted from the pinned snapshot fixture, run as a dedicated low-privilege OS user "
    "through sudo -n -u and a trusted launcher, with a clean environment that carries only the agent's API key, "
    "no Git remote, and no push or GitHub tokens."
)


@dataclass(frozen=True)
class RunnerConfig:
    """Host configuration the operator provides. The engine verifies it; it never provisions it."""

    workspaces_root: Path
    runtime_root: Path
    run_group: int
    i2_uid: int
    launcher_path: Path
    relay_python: Path
    relay_path: Path
    protected_paths: tuple[Path, ...] = ()
    stop_grace_seconds: float = 10.0
    stop_confirm_seconds: float = 10.0
    poll_seconds: float = 0.1


@dataclass
class RunSummary:
    """How a run ended. Every fact here is also durable in the store's run events."""

    run_id: uuid.UUID | None
    status: Literal["completed", "cancelled", "halted", "refused"]
    reason: str | None
    trials: list[tuple[int, uuid.UUID, TrialState]] = field(default_factory=list)
    not_started: list[int] = field(default_factory=list)


@dataclass
class _Outcome:
    state: TrialState
    note: str
    before_start: bool = False
    halt: str | None = None


class _InfrastructureFailure(Exception):
    def __init__(self, note: str, *, before_start: bool, halt: bool = False) -> None:
        super().__init__(note)
        self.note = note
        self.before_start = before_start
        self.halt = halt


class Runner:
    """Runs authorized trials one at a time. Every external boundary is injected, so every gate is testable."""

    def __init__(
        self,
        store: EvidenceStore,
        config: RunnerConfig,
        *,
        launcher: Launcher,
        adapter: Adapter,
        processes: ProcessTable,
        read_refs: RefReader = git_ls_remote,
        hash_archive: ArchiveHasher = https_sha256,
        monotonic: Callable[[], float] = time.monotonic,
        trusted_scripts: dict[str, bytes] | None = None,
    ) -> None:
        self.store = store
        self.config = config
        self.launcher = launcher
        self.adapter = adapter
        self.processes = processes
        self.read_refs = read_refs
        self.hash_archive = hash_archive
        self.monotonic = monotonic
        self.trusted_scripts = trusted_scripts or {
            "launcher": packaged_script("agent_launcher.py"),
            "relay": packaged_script("mcp_relay.py"),
        }

    # The run

    def run(self, plan_path: Path, authorized_sha256: str, key: ApiKey, *, cancel: Callable[[], bool] = lambda: False) -> RunSummary:
        """Run the plan at ``plan_path``, which must have the operator-supplied authorized digest.

        Raises ``RunPlanError`` if the plan is refused before a run is recorded. Returns how the run ended.
        """
        loaded = parse_run_plan(plan_path.read_bytes(), authorized_sha256)
        with self.store.run_lock():
            return self._run(loaded, plan_path, key, cancel)

    def _run(self, loaded: LoadedRunPlan, plan_path: Path, key: ApiKey, cancel: Callable[[], bool]) -> RunSummary:
        plan = loaded.plan
        experiment_id = plan.experiment.experiment_id
        try:
            stored = self.store.definition(experiment_id)
            manifest = self.store.manifest(experiment_id)
        except EvidenceStoreError as err:
            raise RunPlanError([f"the plan's experiment is not recorded in this store: {err}"]) from err
        definition = stored.definition
        problems = plan_problems(plan, definition=definition, definition_sha256=stored.sha256, materials=manifest.materials)
        problems += self._consumed_slots(experiment_id, plan.slots)
        if problems:
            raise RunPlanError(problems)

        run_id = self.store.new_id()
        self.store.create_run(
            RunRecord(
                schema_version=1,
                run_id=run_id,
                experiment_id=experiment_id,
                plan_id=plan.plan_id,
                plan_sha256=loaded.sha256,
                authorization=plan.authorization,
                authorization_basis="operator-assertion",
                isolation=IsolationRecord(
                    mechanism="I-2",
                    description=I2_DESCRIPTION,
                    os_user=self.launcher.user,
                    platform=host_platform(),
                    limits=list(I2_LIMITS),
                ),
                adapter={**self.adapter.describe(), "runtime_version_pinned": definition.conditions.agent_runtime.version},
                created_at=self.store.now(),
            ),
            loaded.raw,
        )
        budgets = plan.budgets
        self._event(
            run_id,
            "plan_accepted",
            {
                "plan_sha256": loaded.sha256,
                "authorization": plan.authorization,
                "authorization_basis": "operator assertion: the digest identifies the plan; it does not prove authorization",
                "slots": [str(s.order) for s in plan.slots],
                "budget.trial_time_seconds": budgets.trial_time_seconds,
                "budget.max_turns": budgets.max_turns,
                "budget.max_attempts": budgets.max_attempts,
                "budget.max_replacements": min(budgets.max_replacements, MAX_STAGE_A_REPLACEMENTS),
            },
        )

        contents = {sha: self.store.material(experiment_id, sha) for sha in sorted(set(manifest.materials.values()))}
        refusal = self._preflight(plan_path)
        if refusal is None:
            refusal = self._protected_check(run_id, plan.protected, "before")
        if refusal is not None:
            self._event(run_id, "run_refused", {"reason": refusal})
            return RunSummary(run_id, "refused", refusal, not_started=[s.order for s in plan.slots])
        self._event(run_id, "preflight_passed")

        # The slot's current trial: its planned trial, or the replacement planned after an infrastructure failure.
        current = {slot.order: self._planned_trial(run_id, experiment_id, slot.order) for slot in plan.slots}
        attempts = 0
        status: Literal["completed", "cancelled", "halted"] = "completed"
        reason: str | None = None
        finished: list[tuple[int, uuid.UUID, TrialState]] = []
        arms = {arm.id: arm for arm in definition.treatments}
        unchecked: TrialRecord | None = None  # the dispatched trial whose after-check has not yet run

        def halt(new_reason: str, trial_id: uuid.UUID | None) -> None:
            nonlocal status, reason
            # A later escalation, such as a protected-history mismatch after a cancelled trial, adds to the reason.
            reason = new_reason if status == "completed" or reason is None else f"{reason}; {new_reason}"
            status = "halted"
            self._event(run_id, "escalation", {"reason": new_reason}, trial_id=trial_id)

        try:
            for slot in plan.slots:
                while status == "completed":
                    trial = current[slot.order]
                    if cancel():
                        status, reason = "cancelled", "cancellation requested before dispatch"
                        self._event(run_id, "cancel_requested", {"when": "before dispatch"})
                        break
                    if attempts >= plan.budgets.max_attempts:
                        halt(f"execution budget exhausted: {attempts} attempts", None)
                        break
                    attempts += 1
                    unchecked = trial
                    self._event(run_id, "trial_dispatched", {"order": slot.order, "attempt": attempts}, trial_id=trial.trial_id)
                    outcome = self._run_trial(run_id, trial, arms[slot.arm], definition, loaded, contents, key, cancel, plan_path)
                    finished.append((slot.order, trial.trial_id, outcome.state))
                    self._event(run_id, "trial_finished", {"state": outcome.state.value, "note": outcome.note}, trial_id=trial.trial_id)
                    if outcome.halt is not None:
                        if outcome.state is TrialState.CANCELLED:
                            status, reason = "cancelled", outcome.halt
                        else:
                            halt(outcome.halt, trial.trial_id)
                    # R41-9: protected history is checked after every dispatched trial, whatever its outcome.
                    unchecked = None
                    check = self._protected_check(run_id, plan.protected, "after", trial.trial_id)
                    if check is not None:
                        halt(check, trial.trial_id)
                    if status != "completed":
                        break
                    if outcome.state is TrialState.INFRASTRUCTURE_FAILED and outcome.before_start:
                        refusal = self._replacement_refusal(experiment_id, trial, plan.budgets.max_replacements)
                        if refusal is not None:
                            halt(refusal, trial.trial_id)
                            break
                        current[slot.order] = self.store.create_trial(experiment_id, slot.order, replaces=trial.trial_id)
                        self._event(
                            run_id,
                            "replacement_planned",
                            {"order": slot.order, "replaces": str(trial.trial_id)},
                            trial_id=current[slot.order].trial_id,
                        )
                        continue
                    break
                if status != "completed":
                    break
        finally:
            if unchecked is not None:
                # The runner itself failed after dispatch: the after-check still runs, and the failure propagates.
                self._protected_check(run_id, plan.protected, "after", unchecked.trial_id)

        # R41-3: every trial of the plan's slots still planned, replacements included, is reported as not started.
        not_started = [s.order for s in plan.slots if self.store.state(experiment_id, current[s.order].trial_id) is TrialState.PLANNED]
        for order in not_started:
            self._event(run_id, "not_started", {"order": order, "state": TrialState.PLANNED.value}, trial_id=current[order].trial_id)
        self._event(
            run_id,
            "run_finished",
            {
                "status": status,
                "reason": reason,
                "attempts": attempts,
                "not_started": [str(o) for o in not_started],
                **{f"count.{state.value}": sum(1 for _, _, s in finished if s is state) for state in TrialState if state is not TrialState.PLANNED},
            },
        )
        return RunSummary(run_id, status, reason, finished, not_started)

    # Gates

    def _consumed_slots(self, experiment_id: str, slots: tuple[PlanSlot, ...]) -> list[str]:
        """A slot is consumed once a trial of it has started and none of its trials is still ``planned``.

        A slot whose original started is open again only for a replacement already planned within #29 D15's limits;
        the runner dispatches that replacement, never the original.
        """
        problems = []
        trials = self.store.trials(experiment_id)
        for slot in slots:
            states = {t.trial_id: self.store.state(experiment_id, t.trial_id) for t in trials if t.allocation_order == slot.order}
            started = [trial_id for trial_id, state in states.items() if state is not TrialState.PLANNED]
            if started and TrialState.PLANNED not in states.values():
                problems.append(f"slot {slot.order} is consumed: trial {started[0]} already started")
        return problems

    def _planned_trial(self, run_id: uuid.UUID, experiment_id: str, order: int) -> TrialRecord:
        """The slot's existing never-started trial, or a new planned one."""
        for trial in self.store.trials(experiment_id):
            if trial.allocation_order == order and self.store.state(experiment_id, trial.trial_id) is TrialState.PLANNED:
                replaces = trial.lineage.replaces
                self._event(run_id, "trial_reused", {"order": order, "replaces": None if replaces is None else str(replaces)}, trial_id=trial.trial_id)
                return trial
        trial = self.store.create_trial(experiment_id, order)
        self._event(run_id, "trial_planned", {"order": order}, trial_id=trial.trial_id)
        return trial

    def _replacement_refusal(self, experiment_id: str, trial: TrialRecord, plan_limit: int) -> str | None:
        """#29 D15: one replacement per planned trial, at most 12 across Stage A, within the plan's retry budget."""
        if trial.lineage.replaces is not None:
            return f"trial {trial.trial_id} is already a replacement; a planned trial is replaced at most once"
        used = sum(1 for t in self.store.trials(experiment_id) if t.lineage.replaces is not None)
        limit = min(plan_limit, MAX_STAGE_A_REPLACEMENTS)
        if used >= limit:
            return f"retry budget exhausted: {used} replacements of {limit} allowed"
        return None

    def _preflight(self, plan_path: Path) -> str | None:
        """Verify no I-2 process remains, the I-2 identity and access, then the trusted files. Returns the refusal, or None."""
        config = self.config
        # R41-3: no trial is dispatched while a process of the I-2 user remains, such as a survivor of an
        # unconfirmed stop in an earlier run. The operator contains it before any run can start.
        try:
            remaining = self.processes.of_user(config.i2_uid)
        except IsolationError as err:
            return f"the I-2 user's processes could not be checked: {err}"
        if remaining:
            return f"processes of the I-2 user remain and must be contained or confirmed stopped first: {', '.join(map(str, remaining))}"
        denied = [self.store.root, plan_path, *config.protected_paths]
        try:
            report = self.launcher.probe([*denied, config.workspaces_root, config.runtime_root])
        except IsolationError as err:
            return f"the I-2 identity could not be verified: {err}"
        problems = check_probe(
            report,
            user=self.launcher.user,
            uid=config.i2_uid,
            denied=denied,
            writable=(),
            write_denied=(config.workspaces_root, config.runtime_root),
        )
        gids = frozenset(report.groups)
        trusted = [
            (config.launcher_path, _sha(self.trusted_scripts["launcher"])),
            (config.relay_path, _sha(self.trusted_scripts["relay"])),
            (config.relay_python, None),
            (self.adapter.executable, None),
        ]
        for path, digest in trusted:
            problems += check_trusted_file(path, untrusted_uid=config.i2_uid, untrusted_gids=gids, expected_sha256=digest)
        return "; ".join(problems) if problems else None

    def _protected_check(self, run_id: uuid.UUID, protected: Protected, when: str, trial_id: uuid.UUID | None = None) -> str | None:
        check = check_protected(protected, read_refs=self.read_refs, hash_archive=self.hash_archive)
        self._event(
            run_id,
            "protected_check",
            {"when": when, "ok": check.ok, "checked": list(check.checked), "problems": list(check.problems)},
            trial_id=trial_id,
        )
        return None if check.ok else "protected history check failed: " + "; ".join(check.problems)

    # One trial

    def _run_trial(
        self,
        run_id: uuid.UUID,
        trial: TrialRecord,
        arm: Arm,
        definition: ExperimentDefinition,
        loaded: LoadedRunPlan,
        contents: dict[str, bytes],
        key: ApiKey,
        cancel: Callable[[], bool],
        plan_path: Path,
    ) -> _Outcome:
        experiment_id, trial_id = trial.experiment_id, trial.trial_id
        self.store.transition(experiment_id, trial_id, TrialState.RUNNING, note=f"run {run_id}")
        denied = [self.store.root, plan_path, *self.config.protected_paths]
        execution = _Execution(self, run_id, trial, arm, definition, loaded, contents, key, cancel, denied)
        try:
            outcome = execution.execute()
        except _InfrastructureFailure as failure:
            outcome = _Outcome(
                TrialState.INFRASTRUCTURE_FAILED,
                failure.note,
                before_start=failure.before_start,
                halt=f"isolation could not be established: {failure.note}" if failure.halt else None,
            )
        except Exception as err:  # noqa: BLE001 - any unexpected failure ends the trial and halts the run, never silently
            outcome = _Outcome(TrialState.INFRASTRUCTURE_FAILED, f"runner failure: {type(err).__name__}: {err}", halt=f"runner failure: {err}")
        finally:
            settled = execution.settle()
        if not settled:
            # The stop could not be confirmed: possible survivors are contained by quarantine, and the run halts (R41-3).
            outcome = _Outcome(TrialState.INTERRUPTED, f"stop unconfirmed after: {outcome.note}", halt="a trial's stop could not be confirmed")
        elif execution.capture_failure is not None:
            # The outcome stands; the evidence is retained in the workspace, and the run halts until it is captured.
            outcome = _Outcome(outcome.state, f"{outcome.note}; output retained, not captured", before_start=outcome.before_start, halt=execution.capture_failure)
        self.store.transition(experiment_id, trial_id, outcome.state, note=outcome.note)
        return outcome

    def _event(self, run_id: uuid.UUID, kind: str, detail: dict[str, DetailValue] | None = None, *, trial_id: uuid.UUID | None = None) -> None:
        self.store.record_run_event(run_id, kind, trial_id=trial_id, detail=detail or {})


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _minimal_env() -> dict[str, str]:
    """sudo runs with nothing of the operator's environment (R41-7); the launcher builds the agent's from scratch."""
    return {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C.UTF-8"}


class _Execution:
    """One trial's execution: workspace, delivery channel, agent process, supervision and settlement."""

    def __init__(
        self,
        runner: Runner,
        run_id: uuid.UUID,
        trial: TrialRecord,
        arm: Arm,
        definition: ExperimentDefinition,
        loaded: LoadedRunPlan,
        contents: dict[str, bytes],
        key: ApiKey,
        cancel: Callable[[], bool],
        denied: list[Path],
    ) -> None:
        self.runner = runner
        self.store = runner.store
        self.config = runner.config
        self.run_id = run_id
        self.trial = trial
        self.arm = arm
        self.definition = definition
        self.plan = loaded.plan
        self.contents = contents
        self.key = key
        self.cancel = cancel
        self.denied = denied
        self.workspace = self.config.workspaces_root / str(trial.trial_id)
        self.runtime_dir = self.config.runtime_root / str(trial.trial_id)
        self.proc: subprocess.Popen[bytes] | None = None
        self.server: DeliveryServer | None = None
        self.created_workspace = False
        self.created_runtime = False
        self.stop_reason: str | None = None
        self.stop_requested_at: float | None = None
        self.escalated = False
        self.capture_failure: str | None = None
        self.unconfirmed: list[tuple[int, Served]] = []
        self.stderr_tail = bytearray()
        self.stdout_buffer = bytearray()

    # Evidence

    def _runtime(self, kind: str, detail: dict[str, DetailValue] | None = None) -> None:
        self.store.record_runtime_event(self.trial.experiment_id, self.trial.trial_id, kind, detail or {})

    def _delivery(self, **fields: object) -> None:
        self.store.record_delivery(self.trial.experiment_id, self.trial.trial_id, **fields)

    def _record_request(self, number: int, tool: str | None, outcome: RequestOutcome, reason: str | None, peer: int | None) -> None:
        self._delivery(kind="request", request=number, tool=tool, outcome=outcome, reason=reason, peer_uid=peer)

    def _record_served(self, number: int, served: Served) -> None:
        self._delivery(
            kind="delivery",
            request=number,
            trigger=served.trigger,
            material=served.material,
            sha256=_sha(served.content),
            bytes=len(served.content),
            source="runner delivery socket",
        )
        self.unconfirmed.append((number, served))

    # Execution

    def execute(self) -> _Outcome:
        self._prepare_workspace()
        policy = ArmPolicy.for_arm(self.arm, self.contents)
        self._open_delivery(policy)
        conditions = self.definition.conditions
        spec = LaunchSpec(
            workspace=self.workspace.resolve(),
            mcp_config=self.runtime_dir / "mcp.json",
            server_name=SERVER_NAME,
            tools=policy.tools,
            model=conditions.model.identifier,
            runtime_version=conditions.agent_runtime.version,
            tool_permissions=conditions.tool_permissions,
            max_turns=_least(self.plan.budgets.max_turns, conditions.budget.turns),
        )
        adapter = self.runner.adapter
        session = adapter.session(spec)
        prompt, initial = self._prompt()
        header = json.dumps({"env": adapter.env(self.key)}).encode() + b"\n"
        argv = self.runner.launcher.agent_argv(self.workspace, adapter.executable, adapter.args(spec))
        try:
            self.proc = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_minimal_env(), start_new_session=True
            )
        except OSError as err:
            raise _InfrastructureFailure(f"the agent could not be launched: {err}", before_start=True) from err
        self._runtime("agent_launched", {"pid": self.proc.pid, "argv": [self.key.redact(a.encode()).decode() for a in argv]})
        return self._supervise(session, header + prompt, initial)

    def _prepare_workspace(self) -> None:
        config = self.config
        try:
            self.workspace.mkdir(mode=0o700)
            self.created_workspace = True
            os.chown(self.workspace, -1, config.run_group)
            os.chmod(self.workspace, 0o2770)
        except OSError as err:
            raise _InfrastructureFailure(f"the workspace could not be created: {err}", before_start=True) from err
        fixture = self.contents[self.definition.baseline.fixture.sha256]
        try:
            prepared = self.runner.launcher.prepare(self.workspace, fixture)
        except IsolationError as err:
            raise _InfrastructureFailure(f"the workspace could not be prepared: {err}", before_start=True) from err
        if prepared.get("git_remote"):
            raise _InfrastructureFailure("the baseline fixture carries a Git remote", before_start=True, halt=True)
        self._runtime("workspace_prepared", {"workspace": str(self.workspace), "fixture_sha256": _sha(fixture)})
        others = sorted(p for p in config.workspaces_root.iterdir() if p != self.workspace)
        try:
            report = self.runner.launcher.probe([self.workspace, *self.denied, *others])
        except IsolationError as err:
            raise _InfrastructureFailure(f"the I-2 identity could not be verified: {err}", before_start=True, halt=True) from err
        problems = check_probe(report, user=self.runner.launcher.user, uid=config.i2_uid, denied=self.denied, writable=[self.workspace], write_denied=others)
        if problems:
            self._runtime("isolation_refused", {"problems": problems})
            raise _InfrastructureFailure("isolation could not be verified: " + "; ".join(problems), before_start=True, halt=True)
        self._runtime("isolation_verified", {"user": report.user, "uid": report.uid, "denied": [str(p) for p in self.denied], "other_workspaces": [str(p) for p in others]})

    def _open_delivery(self, policy: ArmPolicy) -> None:
        config = self.config
        try:
            self.runtime_dir.mkdir(mode=0o700)
            self.created_runtime = True
            os.chown(self.runtime_dir, -1, config.run_group)
            os.chmod(self.runtime_dir, 0o750)
            relay_argv: list[str] | None = None
            if policy.tools:
                self.server = DeliveryServer(
                    self.runtime_dir,
                    trial_id=self.trial.trial_id,
                    policy=policy,
                    allowed_peers=frozenset({config.i2_uid}),
                    group=config.run_group,
                    record_request=self._record_request,
                    record_delivery=self._record_served,
                )
                relay_argv = [str(config.relay_python), "-I", str(config.relay_path), str(self.server.path), str(self.trial.trial_id)]
            path = self.runtime_dir / "mcp.json"
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
            with os.fdopen(fd, "w") as handle:
                json.dump(self.runner.adapter.mcp_config(relay_argv), handle)
            os.chown(path, -1, config.run_group)
        except (OSError, DeliveryError) as err:
            raise _InfrastructureFailure(f"the delivery channel could not be established: {err}", before_start=True, halt=True) from err
        self._runtime("delivery_ready", {"arm": policy.arm_id, "tools": list(policy.tools)})

    def _prompt(self) -> tuple[bytes, list[tuple[str, bytes]]]:
        """The initial guidance for the arm, then the frozen task. Only guidance is logged as delivery."""
        arm = self.arm
        names = ["full_text"] if arm.strategy is Strategy.FULL else ["foundation", "index"]
        guidance = [(f"treatments.{arm.id}.{name}", self.contents[getattr(arm, name).sha256]) for name in names]
        if arm.phase_rule is not None:
            guidance.append((f"treatments.{arm.id}.phase_rule.trigger", self.contents[arm.phase_rule.trigger.sha256]))
        task = next(t for t in self.definition.tasks if t.id == self.trial.task)
        task_refs = [(n, getattr(task, n)) for n in ("task_text", "acceptance_criteria", "clarifications") if getattr(task, n) is not None]
        self._runtime("task_supplied", {f"tasks.{task.id}.{n}": ref.sha256 for n, ref in task_refs})
        parts = [content for _, content in guidance] + [self.contents[ref.sha256] for _, ref in task_refs]
        return b"\n\n".join(parts), guidance

    def _supervise(self, session: AdapterSession, payload: bytes, initial: list[tuple[str, bytes]]) -> _Outcome:
        proc = self.proc
        assert proc is not None and proc.stdin is not None and proc.stdout is not None and proc.stderr is not None
        config = self.config
        selector = selectors.DefaultSelector()
        pending = bytearray(payload)
        streams: set[IO[bytes]] = {proc.stdout, proc.stderr}
        init_seen = False

        def write_stdin(mask: int) -> None:
            assert proc.stdin is not None
            try:
                sent = os.write(proc.stdin.fileno(), pending[:65536])
                del pending[:sent]
            except BlockingIOError:
                return
            except OSError:
                pending.clear()
                self._runtime("prompt_not_delivered", {"reason": "the agent closed its input"})
                selector.unregister(proc.stdin)
                proc.stdin.close()
                return
            if not pending:
                selector.unregister(proc.stdin)
                proc.stdin.close()
                for material, content in initial:
                    self._delivery(kind="delivery", trigger="initial", material=material, sha256=_sha(content), bytes=len(content), source="agent prompt (stdin)")

        def read_stream(stream: IO[bytes], mask: int) -> None:
            nonlocal init_seen
            chunk = os.read(stream.fileno(), 65536)
            if not chunk:
                selector.unregister(stream)
                streams.discard(stream)
                return
            if stream is proc.stderr:
                self.stderr_tail += chunk
                del self.stderr_tail[:-8000]
                return
            self.stdout_buffer += chunk
            while (end := self.stdout_buffer.find(b"\n")) >= 0:
                line = bytes(self.stdout_buffer[:end])
                del self.stdout_buffer[: end + 1]
                init_seen = self._observe(session, line) or init_seen

        for stream in (proc.stdin, proc.stdout, proc.stderr):
            os.set_blocking(stream.fileno(), False)
        selector.register(proc.stdin, selectors.EVENT_WRITE, write_stdin)
        selector.register(proc.stdout, selectors.EVENT_READ, lambda m: read_stream(proc.stdout, m))
        selector.register(proc.stderr, selectors.EVENT_READ, lambda m: read_stream(proc.stderr, m))
        if self.server is not None:
            self.server.register(selector)

        started = self.runner.monotonic()
        budget = _least(self.plan.budgets.trial_time_seconds, self.definition.conditions.budget.time_seconds)
        deadline = started + (budget if budget is not None else float("inf"))
        try:
            while True:
                for selected, mask in selector.select(config.poll_seconds):
                    selected.data(mask)
                now = self.runner.monotonic()
                if not streams and proc.poll() is not None:
                    break
                if self.stop_reason is None:
                    if self.cancel():
                        self._request_stop("cancelled")
                    elif now >= deadline:
                        self._request_stop("time_budget")
                if self.stop_requested_at is not None:
                    if not self.escalated and now >= self.stop_requested_at + config.stop_grace_seconds:
                        self._escalate()
                    if now >= self.stop_requested_at + config.stop_grace_seconds + config.stop_confirm_seconds:
                        break
        finally:
            selector.close()
        if self.stdout_buffer:
            init_seen = self._observe(session, bytes(self.stdout_buffer)) or init_seen
            self.stdout_buffer.clear()
        elapsed = self.runner.monotonic() - started
        returncode = proc.poll()
        self._runtime(
            "agent_ended",
            {"returncode": returncode, "stop_reason": self.stop_reason, "stderr_tail": self.key.redact(bytes(self.stderr_tail)).decode(errors="replace")},
        )
        self._measure(session, elapsed)
        return self._classify(session, init_seen, returncode)

    def _observe(self, session: AdapterSession, line: bytes) -> bool:
        """Keep one line of the runtime's output, redacted, and act on what it shows. True when it was the init event."""
        if not line.strip():
            return False
        # Everything kept or derived from the runtime's output comes from the redacted line (R41-8).
        line = self.key.redact(line)
        self.store.append_transcript(self.trial.experiment_id, self.trial.trial_id, line)
        init = False
        for observation in session.feed(line):
            if observation.kind == "init":
                init = True
                self._runtime("session_preflight", {**observation.detail, "ok": not observation.problems, "problems": list(observation.problems)})
                if observation.problems and self.stop_reason is None:
                    self._request_stop("contamination")
            elif observation.kind == "tool_result" and observation.text is not None:
                self._confirm(observation.text)
            elif observation.kind == "result":
                self._runtime("result_reported", observation.detail)
        return init

    def _confirm(self, text: str) -> None:
        for number, served in list(self.unconfirmed):
            if served.content.decode("utf-8", errors="replace") in text:
                self._delivery(
                    kind="confirmation",
                    request=number,
                    material=served.material,
                    sha256=_sha(served.content),
                    bytes=len(served.content),
                    source="claude-code stream-json tool_result",
                )
                self.unconfirmed.remove((number, served))

    def _measure(self, session: AdapterSession, elapsed: float) -> None:
        experiment_id, trial_id = self.trial.experiment_id, self.trial.trial_id
        self.store.record_measurement(
            experiment_id,
            trial_id,
            name="wall_clock_seconds",
            evidence_class=EvidenceClass.DIRECT_OBSERVATION,
            value=round(elapsed, 3),
            unit="s",
            source="runner monotonic clock, from launch to the end of supervision",
        )
        for m in session.measurements():
            self.store.record_measurement(
                experiment_id,
                trial_id,
                name=m.name,
                evidence_class=m.evidence_class,
                value=m.value,
                unit=m.unit,
                source=m.source,
                unavailable_reason=m.unavailable_reason,
            )

    def _classify(self, session: AdapterSession, init_seen: bool, returncode: int | None) -> _Outcome:
        if self.stop_reason == "contamination":
            return _Outcome(TrialState.INFRASTRUCTURE_FAILED, "session preflight refused: the runtime loaded more than the arm's guidance", halt="session preflight failed")
        if self.stop_reason == "cancelled":
            return _Outcome(TrialState.CANCELLED, "cancelled at the operator's request", halt="cancelled")
        if self.stop_reason == "time_budget":
            return _Outcome(TrialState.FAILED, "time budget exhausted")
        if not init_seen:
            if session.reported_result:
                return _Outcome(TrialState.INFRASTRUCTURE_FAILED, "no session metadata, so the session preflight could not run", halt="session preflight could not run")
            return _Outcome(TrialState.INFRASTRUCTURE_FAILED, f"the agent exited ({returncode}) before its session started", before_start=True)
        if session.succeeded and returncode == 0:
            return _Outcome(TrialState.COMPLETED, "the agent reported success")
        return _Outcome(TrialState.FAILED, f"the agent did not report success (exit {returncode})")

    # Stopping

    def _request_stop(self, reason: str) -> None:
        self.stop_reason = reason
        self.stop_requested_at = self.runner.monotonic()
        self._runtime("stop_requested", {"reason": reason})
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.send_signal(signal.SIGTERM)  # sudo relays it to the agent
            except OSError:
                pass

    def _escalate(self) -> None:
        self.escalated = True
        try:
            self.runner.launcher.kill_all()
            self._runtime("stop_escalated", {"action": "SIGKILL to every I-2 process"})
        except IsolationError as err:
            self._runtime("stop_escalation_failed", {"error": str(err)})

    def settle(self) -> bool:
        """Confirm the agent stopped, close the delivery channel, then clean or quarantine. True when confirmed."""
        confirmed = True
        proc = self.proc
        if proc is not None:
            if proc.poll() is None:
                if self.stop_reason is None:
                    self._request_stop("supervision ended")
                _wait(proc, self.config.stop_grace_seconds)
            if proc.poll() is None and not self.escalated:
                self._escalate()
            _wait(proc, self.config.stop_confirm_seconds)
            survivors = self._survivors(proc.pid)
            if survivors and not self.escalated:
                self._escalate()
                survivors = self._survivors(proc.pid)
            confirmed = not survivors and proc.poll() is not None
            self._runtime("stop_confirmed" if confirmed else "stop_unconfirmed", {"survivors": [str(p) for p in survivors]})
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        if self.server is not None:
            self.server.close()
        if self.created_runtime:
            (self.runtime_dir / "mcp.json").unlink(missing_ok=True)
            try:
                self.runtime_dir.rmdir()
            except OSError as err:
                self._runtime("runtime_cleanup_failed", {"error": str(err)})
        if self.created_workspace:
            launched = proc is not None
            if not confirmed:
                if launched:
                    self._runtime("output_retained", {"reason": "the stop is unconfirmed, so the output stays in the quarantined workspace"})
                self._quarantine()
                return confirmed
            # #29 item 9: capture and verify the agent's output before the workspace is deleted. A workspace
            # whose output cannot be captured is retained, closed to the I-2 user, and the run halts.
            if launched and not self._capture_output():
                self._quarantine()
                return confirmed
            if not self._clean_workspace():
                self._quarantine()
        return confirmed

    def _capture_output(self) -> bool:
        experiment_id, trial_id = self.trial.experiment_id, self.trial.trial_id
        fixture = self.contents[self.definition.baseline.fixture.sha256]
        try:
            exported = self.runner.launcher.export(self.workspace)
            # R41-8: a key the agent wrote into its workspace never reaches the store. Masking keeps the length,
            # so the archive stays valid; the patch is derived from the masked snapshot.
            snapshot = self.key.mask(exported)
            if snapshot != exported:
                self._runtime("output_key_masked", {"reason": "the API key appeared in the workspace output"})
            changes = compare_workspace(fixture, snapshot)
            record = self.store.record_output(
                OutputRecord(
                    schema_version=1,
                    trial_id=trial_id,
                    evidence_class=EvidenceClass.DIRECT_OBSERVATION,
                    source="workspace exported as the I-2 user after the confirmed stop, compared with the baseline fixture",
                    baseline_fixture_sha256=_sha(fixture),
                    snapshot_sha256=_sha(snapshot),
                    snapshot_bytes=len(snapshot),
                    patch_sha256=_sha(changes.patch),
                    patch_bytes=len(changes.patch),
                    added=list(changes.added),
                    modified=list(changes.modified),
                    deleted=list(changes.deleted),
                    captured_at=self.store.now(),
                ),
                experiment_id=experiment_id,
                snapshot=snapshot,
                patch=changes.patch,
            )
        except (IsolationError, OutputError, EvidenceStoreError) as err:
            self.capture_failure = f"the trial's output could not be captured, so its workspace is retained: {err}"
            self._runtime("output_capture_failed", {"error": str(err)})
            return False
        self._runtime(
            "output_captured",
            {"snapshot_sha256": record.snapshot_sha256, "patch_sha256": record.patch_sha256, "changed": str(changes.changed)},
        )
        self.store.record_measurement(
            experiment_id,
            trial_id,
            name="output_changed_paths",
            evidence_class=EvidenceClass.DIRECT_OBSERVATION,
            value=changes.changed,
            unit="paths",
            source="trial output: workspace snapshot compared with the baseline fixture",
        )
        return True

    def _survivors(self, pid: int) -> list[int]:
        deadline = self.runner.monotonic() + self.config.stop_confirm_seconds
        while True:
            try:
                survivors = self.runner.processes.survivors(pid, self.config.i2_uid)
            except IsolationError as err:
                self._runtime("process_check_failed", {"error": str(err)})
                return [pid]
            if not survivors or self.runner.monotonic() >= deadline:
                return survivors
            time.sleep(self.config.poll_seconds)

    def _clean_workspace(self) -> bool:
        try:
            self.runner.launcher.clean(self.workspace)
            self.workspace.rmdir()
        except (IsolationError, OSError) as err:
            self._runtime("workspace_cleanup_failed", {"error": str(err)})
            return False
        self._runtime("workspace_cleaned", {"workspace": str(self.workspace)})
        return True

    def _quarantine(self) -> None:
        """Close the workspace to the I-2 user, keeping its contents for inspection (R41-3)."""
        try:
            os.chmod(self.workspace, 0o700)
        except OSError as err:
            self._runtime("workspace_quarantine_failed", {"error": str(err)})
            return
        self._runtime("workspace_quarantined", {"workspace": str(self.workspace), "mode": "0700, owned by the operator"})


def _wait(proc: subprocess.Popen[bytes], seconds: float) -> None:
    try:
        proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        pass


def _least(*values: int | None) -> int | None:
    present = [v for v in values if v is not None]
    return min(present) if present else None
