"""The CLI (#31): exit codes, error output, run ownership, credentials and the evaluation workflow.

Runs use the runner tests' fake launcher and fake agent: no sudo, no OS user, no real agent. Check execution uses
a stand-in check runner; ``CheckRunner`` itself is tested in ``test_checks``.
"""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import yaml
from conftest import DefinitionFiles
from test_evaluation import REVIEWER, check_fields
from test_evaluation import Harness as EvaluationHarness
from test_runner import SENTINEL
from test_runner import Harness as RunHarness

from thingamajig.adapter import ApiKey
from thingamajig.cli import Console, cli
from thingamajig.evaluation import CheckResult, Evaluation, EvaluatorRef
from thingamajig.evidence import EvidenceStore, TrialState
from thingamajig.host import HostConfig, HostError, load_host, parse_host
from thingamajig.runner import Runner, RunSummary
from thingamajig.views import UNKNOWN_STATUS, WITHHELD, run_view

HOST = {
    "schema_version": 1,
    "i2_user": "tj-agent",
    "i2_uid": 4242,
    "run_group": 20,
    "workspaces_root": "/var/tj/workspaces",
    "runtime_root": "/var/tj/run",
    "launcher_path": "/opt/tj/agent_launcher.py",
    "relay_python": "/usr/bin/python3",
    "relay_path": "/opt/tj/mcp_relay.py",
    "agent_executable": "/opt/claude/bin/claude",
}


@dataclass
class Terminal:
    """A console whose streams, prompts and Ctrl-C are all in the test's hands."""

    stdin: str = ""
    interactive: bool = True
    secret: str = SENTINEL
    runner: Callable[[EvidenceStore, HostConfig], Any] | None = None
    checker: Callable[[EvidenceStore, HostConfig], Any] | None = None
    out: io.StringIO = field(default_factory=io.StringIO)
    err: io.StringIO = field(default_factory=io.StringIO)
    prompts: list[str] = field(default_factory=list)
    interrupt: Callable[[], None] | None = None
    restored: bool = False

    def console(self) -> Console:
        def read_secret(prompt: str) -> str:
            self.prompts.append(prompt)
            return self.secret

        def on_interrupt(handler: Callable[[], None]) -> Callable[[], None]:
            self.interrupt = handler

            def restore() -> None:
                self.restored = True

            return restore

        def unused(store: EvidenceStore, host: HostConfig) -> Any:
            raise AssertionError("no runner may be built")

        return Console(
            stdout=self.out,
            stderr=self.err,
            stdin=io.StringIO(self.stdin),
            interactive=lambda: self.interactive,
            read_secret=read_secret,
            on_interrupt=on_interrupt,
            runner_factory=self.runner or unused,
            check_factory=self.checker or unused,
        )

    def __call__(self, *argv: str) -> int:
        return cli(list(argv), self.console())

    @property
    def stdout(self) -> str:
        return self.out.getvalue()

    @property
    def stderr(self) -> str:
        return self.err.getvalue()


@pytest.fixture
def short_dir() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="tj-", dir="/tmp"))
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def run_harness(tmp_path: Path, short_dir: Path, definition_files: DefinitionFiles, monkeypatch: pytest.MonkeyPatch) -> RunHarness:
    return RunHarness(tmp_path, short_dir, definition_files, monkeypatch)


@pytest.fixture
def host_file(tmp_path: Path) -> Path:
    path = tmp_path / "host.yaml"
    path.write_text(yaml.safe_dump(HOST))
    return path


def everything(root: Path) -> bytes:
    return b"".join(p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file())


def start(term: Terminal, harness: RunHarness, host_file: Path, *extra: str, orders: tuple[int, ...] = (1, 2, 3)) -> tuple[int, Path, str]:
    plan, digest = harness.plan(orders)
    code = term("run", "--store", str(harness.store.root), "--host", str(host_file), "--plan", str(plan), "--sha256", digest, *extra)
    return code, plan, digest


# Usage, validation and recording


def test_help_lists_every_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli(["--help"]) == 0
    help_text = capsys.readouterr().out
    for command in ("validate", "init", "record", "run", "status", "trial", "compare", "check", "eval"):
        assert command in help_text


def test_an_unknown_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli(["unknown"]) == 2
    assert "invalid choice" in capsys.readouterr().err


def test_validate_reports_a_valid_definition_and_records_nothing(write_definition: Callable[..., Path]) -> None:
    term = Terminal()
    path = write_definition()
    assert term("validate", str(path)) == 0
    assert "valid: experiment reference-stage-a" in term.stdout
    assert term.stderr == ""


def test_an_invalid_definition_is_rejected_with_the_engines_error(definition_files: DefinitionFiles, tmp_path: Path) -> None:
    data = definition_files.data()
    del data["baseline"]
    path = definition_files.write(data)
    store = EvidenceStore.create(tmp_path / "store")
    term = Terminal()
    assert term("validate", str(path)) == 1
    assert "missing required baseline" in term.stderr
    assert term("record", "--store", str(store.root), str(path)) == 1
    assert "missing required baseline" in term.stderr
    assert store.experiments() == [] and store.runs() == []


def test_validate_json_carries_every_problem(definition_files: DefinitionFiles) -> None:
    data = definition_files.data()
    del data["baseline"]
    del data["assignment"]
    term = Terminal()
    assert term("validate", "--json", str(definition_files.write(data))) == 1
    result = json.loads(term.stdout)
    assert result["valid"] is False and len(result["problems"]) >= 2


def test_init_record_and_list(write_definition: Callable[..., Path], tmp_path: Path) -> None:
    term = Terminal()
    store = tmp_path / "store"
    assert term("init", str(store)) == 0
    assert term("record", "--store", str(store), str(write_definition())) == 0
    assert "recorded experiment reference-stage-a" in term.stdout
    assert term("status", "--store", str(store)) == 0
    assert "reference-stage-a  0 trial(s)" in term.stdout and "runs: none recorded" in term.stdout


def test_a_store_inside_a_git_working_tree_is_refused(tmp_path: Path) -> None:
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    term = Terminal()
    assert term("init", str(tmp_path / "repo" / "store")) == 1
    assert "Git working tree" in term.stderr


def test_a_missing_store_is_refused(tmp_path: Path) -> None:
    term = Terminal()
    assert term("status", "--store", str(tmp_path / "nowhere")) == 1
    assert "no evidence store" in term.stderr


# The host file (R31-3)


def test_the_host_file_is_strict_and_holds_no_credential(tmp_path: Path) -> None:
    host = parse_host(yaml.safe_dump(HOST).encode())
    assert host.runner_config().i2_uid == 4242 and host.check_config().shell == Path("/bin/sh")
    with pytest.raises(HostError, match="api_key"):
        parse_host(yaml.safe_dump({**HOST, "api_key": "sk-ant-x"}).encode())
    with pytest.raises(HostError, match="absolute"):
        parse_host(yaml.safe_dump({**HOST, "launcher_path": "launcher.py"}).encode())
    with pytest.raises(HostError, match="duplicate key"):
        parse_host(b"schema_version: 1\nschema_version: 1\n")
    with pytest.raises(HostError, match="missing required field: agent_executable"):
        parse_host(yaml.safe_dump({k: v for k, v in HOST.items() if k != "agent_executable"}).encode())
    with pytest.raises(HostError, match="cannot read"):
        load_host(tmp_path / "missing.yaml")


# Starting a run (R31-1, R31-2)


def test_run_states_the_agent_invocation_reads_the_key_and_reports_the_engines_run(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(stdin="start\n", runner=lambda store, host: run_harness.runner())
    code, _, _ = start(term, run_harness, host_file)
    assert code == 0, term.stderr
    assert "This invokes an agent (/opt/claude/bin/claude) as the I-2 user tj-agent" in term.stderr
    assert term.prompts == ["Agent API key (hidden): "]
    assert term.restored
    run = run_harness.store.runs()[0]
    assert f"run {run.run_id}: completed" in term.stdout
    for order in (1, 2, 3):
        assert f"slot {order}: trial " in term.stdout
    assert run_view(run_harness.store, run.run_id).run.status == "completed"


def test_the_api_key_reaches_no_output_argument_or_record(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(runner=lambda store, host: run_harness.runner())
    code, _, _ = start(term, run_harness, host_file, "--yes")
    assert code == 0, term.stderr
    assert SENTINEL not in term.stdout + term.stderr
    assert SENTINEL.encode() not in everything(run_harness.store.root)
    assert not any(SENTINEL in arg for argv in run_harness.launcher.argvs for arg in argv)


def test_run_refuses_without_a_terminal_before_any_prompt(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(interactive=False)
    code, _, _ = start(term, run_harness, host_file, "--yes")
    assert code == 1
    assert "needs an interactive terminal" in term.stderr and "nothing was started" in term.stderr
    assert term.prompts == [] and run_harness.store.runs() == []


def test_run_declined_reads_no_key_and_starts_nothing(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(stdin="yes\n")
    code, _, _ = start(term, run_harness, host_file)
    assert code == 1 and "not started" in term.stderr
    assert term.prompts == [] and run_harness.store.runs() == []


def test_an_empty_key_starts_nothing(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(secret="")
    code, _, _ = start(term, run_harness, host_file, "--yes")
    assert code == 1 and "nothing was started" in term.stderr
    assert run_harness.store.runs() == []


def test_a_plan_with_the_wrong_digest_is_refused_before_any_prompt(run_harness: RunHarness, host_file: Path) -> None:
    plan, _ = run_harness.plan()
    term = Terminal()
    code = term("run", "--store", str(run_harness.store.root), "--host", str(host_file), "--plan", str(plan), "--sha256", "0" * 64)
    assert code == 1
    assert "does not match the authorized digest" in term.stderr
    assert term.prompts == [] and run_harness.store.runs() == []


def test_a_repeated_start_creates_no_second_trial(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(runner=lambda store, host: run_harness.runner())
    code, plan, digest = start(term, run_harness, host_file, "--yes")
    assert code == 0
    trials = run_harness.store.trials(run_harness.manifest.experiment_id)
    again = Terminal(runner=lambda store, host: run_harness.runner())
    code = again("run", "--store", str(run_harness.store.root), "--host", str(host_file), "--plan", str(plan), "--sha256", digest, "--yes")
    assert code == 1
    assert "slot 1 is consumed" in again.stderr
    assert run_harness.store.trials(run_harness.manifest.experiment_id) == trials
    assert len(run_harness.store.runs()) == 1


def test_ctrl_c_is_a_recorded_request_reported_apart_from_the_outcome(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal()

    class Interrupted:
        def run(self, plan_path: Path, sha: str, key: ApiKey, *, cancel: Callable[[], bool]) -> RunSummary:
            assert term.interrupt is not None
            term.interrupt()  # Ctrl-C before the first dispatch
            return run_harness.runner().run(plan_path, sha, key, cancel=cancel)

    term.runner = lambda store, host: Interrupted()
    code, _, _ = start(term, run_harness, host_file, "--yes")
    assert code == 3
    assert "Stop requested. It is recorded as a request" in term.stderr
    assert "cancelled" in term.stdout and "not started: slot(s) 1, 2, 3" in term.stdout
    view = run_view(run_harness.store, run_harness.store.runs()[0].run_id)
    assert view.run.status == "cancelled" and view.run.stop_requested
    assert [s.detail for s in view.stop_requests] == ["run: before dispatch"]
    assert {t.state for t in view.trials} == {TrialState.PLANNED.value}


def test_a_refused_run_is_never_reported_as_success(run_harness: RunHarness, host_file: Path) -> None:
    run_harness.launcher.probe_error = "sudo: a password is required"
    term = Terminal(runner=lambda store, host: run_harness.runner())
    code, _, _ = start(term, run_harness, host_file, "--yes")
    assert code == 3
    assert ": refused" in term.stdout and "sudo: a password is required" in term.stdout
    assert Terminal()("status", "--store", str(run_harness.store.root)) == 0


def test_a_run_with_no_recorded_finish_is_unknown(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(runner=lambda store, host: run_harness.runner())
    start(term, run_harness, host_file, "--yes", orders=(1,))
    record = run_harness.store.runs()[0].model_copy(update={"run_id": uuid.uuid4()})
    run_harness.store.create_run(record, b"plan")
    status = Terminal()
    assert status("status", "--store", str(run_harness.store.root), "--json") == 0
    rows = {r["run_id"]: r for r in json.loads(status.stdout)["runs"]}
    assert rows[str(record.run_id)]["status"] == "unknown"
    assert rows[str(record.run_id)]["reason"] == UNKNOWN_STATUS


# Inspecting


def test_trial_view_keeps_evidence_classes_and_withholds_the_label(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(runner=lambda store, host: run_harness.runner())
    start(term, run_harness, host_file, "--yes", orders=(1,))
    experiment = run_harness.manifest.experiment_id
    trial = run_harness.store.trials(experiment)[0]
    shown = Terminal()
    assert shown("trial", "--store", str(run_harness.store.root), experiment, str(trial.trial_id), "--json") == 0
    view = json.loads(shown.stdout)
    assert view["trial"]["state"] == "completed"
    classes = {m["name"]: m["evidence_class"] for m in view["measurements"]}
    assert classes and set(classes.values()) <= {"direct_observation", "assertion", "estimate", "proxy", "unavailable"}
    assert all(m["value"] is None and m["unavailable_reason"] for m in view["measurements"] if m["evidence_class"] == "unavailable")
    assert view["label"] == WITHHELD and view["unblinded"] is False
    assert "no evaluation plan is recorded" in view["gaps"]


def test_compare_withholds_every_comparison_with_its_reasons(run_harness: RunHarness, host_file: Path) -> None:
    term = Terminal(runner=lambda store, host: run_harness.runner())
    start(term, run_harness, host_file, "--yes")
    shown = Terminal()
    assert shown("compare", "--store", str(run_harness.store.root), run_harness.manifest.experiment_id, "--json") == 0
    view = json.loads(shown.stdout)
    assert len(view["comparisons"]) == 3
    assert all(not c["may_report"] and any("unblinding is not recorded" in r for r in c["reasons"]) for c in view["comparisons"])
    assert view["pooled_full_pass"] == WITHHELD


def test_an_unknown_trial_is_refused(run_harness: RunHarness) -> None:
    term = Terminal()
    assert term("trial", "--store", str(run_harness.store.root), run_harness.manifest.experiment_id, str(uuid.uuid4())) == 1
    assert term.stderr.startswith("error: ")


# The evaluation workflow and checks (R31-4)


def write_yaml(path: Path, data: dict[str, Any]) -> Path:
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path


def test_the_evaluation_workflow_runs_end_to_end_from_the_cli(tmp_path: Path, definition_files: DefinitionFiles) -> None:
    harness = EvaluationHarness(tmp_path, definition_files)
    trials = [harness.trial(order) for order in (1, 2, 3)]
    store, experiment = str(harness.store.root), harness.experiment
    term = Terminal()
    assert term("eval", "plan", "--store", store, experiment, "--audit-size", "1", "--audit-seed", "7", "--time-limit", "testbed-14=600", "--by", "operator") == 0
    evaluation = Evaluation(harness.store, experiment)
    labels = evaluation.plan().labels
    for trial_id in trials:
        evaluation.record_check(trial_id, **check_fields(harness.check_suite))
        assert term("eval", "interventions", "--store", store, experiment, str(trial_id), "--by", "operator") == 0
    raw = tmp_path / "raw.txt"
    raw.write_text("reviewer output")
    verdict = write_yaml(
        tmp_path / "verdict.yaml",
        {
            "schema_version": 1,
            "reviewer": REVIEWER.model_dump(mode="json"),
            "verdicts": {"functional_correctness": "pass", "tests_and_documentation": "pass", "scope_and_isolation": "unknown"},
            "rationale": "judged from the packet",
            "raw_output": "raw.txt",
        },
    )
    for label in labels:
        assert term("eval", "packet", "--store", store, experiment, label, "--pass", "blinded", "--preview") == 0
        assert term("eval", "packet", "--store", store, experiment, label, "--pass", "blinded", "--build") == 0
        assert term("eval", "verdict", "--store", store, experiment, label, "--pass", "blinded", "--input", str(verdict)) == 0, term.stderr
    export = tmp_path / "export"
    assert term("eval", "packet", "--store", store, experiment, labels[0], "--pass", "blinded", "--export", str(export)) == 0
    assert sorted(p.name for p in export.iterdir()) == sorted(evaluation.packet_files(labels[0], "blinded"))
    sample = evaluation.plan().audit_sample[0]
    audit = write_yaml(
        tmp_path / "audit.yaml",
        {"schema_version": 1, "auditor": "auditor-1", "verdicts": {"functional_correctness": "pass", "tests_and_documentation": "pass", "scope_and_isolation": "pass"}, "rationale": "agree"},
    )
    assert term("eval", "audit", "--store", store, experiment, sample, "--input", str(audit)) == 0
    adjudication = write_yaml(
        tmp_path / "adjudication.yaml",
        {"schema_version": 1, "adjudicator": "lead", "dispositions": {"scope_and_isolation": "pass"}, "rationale": "the diff stays in scope", "evidence": ["patch.diff"]},
    )
    assert term("eval", "adjudicate", "--store", store, experiment, labels[0], "--pass", "blinded", "--input", str(adjudication)) == 0
    status = Terminal()
    assert status("eval", "status", "--store", store, experiment, "--json") == 0
    rows = {r["label"]: r for r in json.loads(status.stdout)["labels"]}
    assert rows[labels[0]]["verdicts"] == ["blinded"]
    assert any("unknown verdict: scope_and_isolation" in t for t in rows[labels[-1]]["pending_triggers"])
    shown = Terminal()
    shown("trial", "--store", store, experiment, str(trials[0]), "--json")
    assert json.loads(shown.stdout)["verdicts"] == WITHHELD
    assert term("eval", "unblind", "--store", store, experiment, "--by", "lead", "--authority", "https://example.invalid/decision") == 0
    shown = Terminal()
    shown("trial", "--store", store, experiment, str(trials[0]), "--json")
    after = json.loads(shown.stdout)
    assert after["unblinded"] is True and after["label"].startswith("pkt-")


def test_evaluation_refusals_name_the_engines_reason(tmp_path: Path, definition_files: DefinitionFiles) -> None:
    harness = EvaluationHarness(tmp_path, definition_files)
    harness.trial(1)
    term = Terminal()
    store, experiment = str(harness.store.root), harness.experiment
    assert term("eval", "unblind", "--store", store, experiment, "--by", "lead", "--authority", "x") == 1
    assert "no evaluation plan is recorded" in term.stderr
    assert term("eval", "plan", "--store", store, experiment, "--audit-size", "1", "--audit-seed", "1", "--time-limit", "testbed-14", "--by", "o") == 1
    assert "TASK=SECONDS" in term.stderr
    bad = write_yaml(tmp_path / "bad.yaml", {"schema_version": 1, "auditor": "a", "verdicts": {"functional_correctness": "maybe"}, "rationale": "r"})
    assert term("eval", "audit", "--store", store, experiment, "pkt-00000001", "--input", str(bad)) == 1
    assert "invalid input" in term.stderr


class StandInChecks:
    """Records a check result as a check runner would, without a launcher."""

    def __init__(self, harness: EvaluationHarness, outcome: str) -> None:
        self.harness, self.outcome, self.calls = harness, outcome, 0

    def run(self, experiment_id: str, trial_id: uuid.UUID, *, evaluator: EvaluatorRef) -> CheckResult:
        self.calls += 1
        fields = check_fields(self.harness.check_suite, self.outcome)
        fields["evaluator"] = evaluator
        return Evaluation(self.harness.store, experiment_id).record_check(trial_id, **fields)


@pytest.mark.parametrize(("outcome", "code"), [("pass", 0), ("fail", 3), ("error", 3)])
def test_check_records_through_the_engine_and_never_shows_failure_as_success(
    tmp_path: Path, definition_files: DefinitionFiles, host_file: Path, outcome: str, code: int
) -> None:
    harness = EvaluationHarness(tmp_path, definition_files)
    trial_id = harness.trial(1)
    harness.plan()
    checks = StandInChecks(harness, outcome)
    term = Terminal(checker=lambda store, host: checks)
    argv = ["check", "--store", str(harness.store.root), "--host", str(host_file), harness.experiment, str(trial_id)]
    assert term(*argv, "--evaluator", "checks", "check-runner", "1", "--yes") == code
    assert "No agent is invoked" in term.stderr
    assert f"outcome: {outcome}" in term.stdout
    assert checks.calls == 1


def test_check_declined_runs_nothing(tmp_path: Path, definition_files: DefinitionFiles, host_file: Path) -> None:
    harness = EvaluationHarness(tmp_path, definition_files)
    trial_id = harness.trial(1)
    checks = StandInChecks(harness, "pass")
    term = Terminal(stdin="\n", checker=lambda store, host: checks)
    argv = ["check", "--store", str(harness.store.root), "--host", str(host_file), harness.experiment, str(trial_id)]
    assert term(*argv, "--evaluator", "checks", "check-runner", "1") == 1
    assert checks.calls == 0


def test_the_cli_builds_the_engines_runners_from_the_host_file(tmp_path: Path, host_file: Path) -> None:
    from thingamajig.checks import CheckRunner
    from thingamajig.host import build_check_runner, build_runner

    store = EvidenceStore.create(tmp_path / "store")
    host = load_host(host_file)
    runner = build_runner(store, host)
    assert isinstance(runner, Runner) and runner.adapter.executable == host.agent_executable
    assert runner.launcher.user == "tj-agent" and runner.config.i2_uid == 4242
    assert isinstance(build_check_runner(store, host), CheckRunner)
