"""The command-line interface (#31).

Every command parses its arguments, calls one engine operation or read view, and formats the result. The CLI
holds no validation, lifecycle, evaluation or comparison logic of its own (#31 AC2).

Execution ownership follows R31-1: only ``thingamajig run`` starts a run, and the run belongs to that process,
synchronously, through ``Runner.run`` (R41-4). Ctrl-C asks the runner to stop; the request is recorded, and each
trial's outcome is reported separately (R41-3). The agent's API key is read once, at a hidden prompt, and never
from arguments, files or the environment; with no terminal, ``run`` refuses to start (R31-2, R41-8).

Exit codes: 0 when the command did what it was asked; 1 when the engine or the input refused it; 2 for a usage
error; 3 when a run or check was recorded but did not end in success (halted, cancelled or refused; fail or error).
"""

from __future__ import annotations

import argparse
import getpass
import json
import signal
import sys
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import FrameType
from typing import Any, Protocol, TextIO

import yaml
from pydantic import ValidationError

from thingamajig.adapter import ApiKey
from thingamajig.checks import CheckExecutionError
from thingamajig.core import project_info
from thingamajig.definition import DefinitionError
from thingamajig.evaluation import CheckResult, Evaluation, EvaluationError, EvaluatorRef, PassKind
from thingamajig.evidence import EvidenceStore, EvidenceStoreError
from thingamajig.host import HostConfig, HostError, build_check_runner, build_runner, load_host
from thingamajig.inputs import (
    AdjudicationEntry,
    AuditEntry,
    InputError,
    RedactionsEntry,
    VerdictEntry,
    load_entry,
    redactions,
)
from thingamajig.runner import RunSummary
from thingamajig.runplan import RunPlanError, load_run_plan
from thingamajig.views import (
    check_definition,
    evaluation_view,
    experiment_view,
    open_store,
    run_view,
    store_view,
    to_data,
    trial_view,
)

__all__ = ["Console", "cli", "main"]

OK, REFUSED, USAGE, NOT_SUCCESS = 0, 1, 2, 3
START_WORD = "start"
PASSES = ("blinded", "evidence_role")


class RunsPlans(Protocol):
    def run(self, plan_path: Path, authorized_sha256: str, key: ApiKey, *, cancel: Callable[[], bool]) -> RunSummary: ...


class RunsChecks(Protocol):
    def run(self, experiment_id: str, trial_id: uuid.UUID, *, evaluator: EvaluatorRef) -> CheckResult: ...


def _stdin_is_terminal() -> bool:
    return sys.stdin.isatty()


def _hidden(prompt: str) -> str:
    return getpass.getpass(prompt)


def _on_interrupt(handler: Callable[[], None]) -> Callable[[], None]:
    """Route Ctrl-C to ``handler`` until the returned function restores the previous behavior."""

    def handle(signum: int, frame: FrameType | None) -> None:
        handler()

    previous = signal.signal(signal.SIGINT, handle)

    def restore() -> None:
        signal.signal(signal.SIGINT, previous)

    return restore


@dataclass
class Console:
    """Everything the CLI touches outside the engine, so each piece can be replaced in tests."""

    stdout: TextIO = field(default_factory=lambda: sys.stdout)
    stderr: TextIO = field(default_factory=lambda: sys.stderr)
    stdin: TextIO = field(default_factory=lambda: sys.stdin)
    interactive: Callable[[], bool] = _stdin_is_terminal
    read_secret: Callable[[str], str] = _hidden
    on_interrupt: Callable[[Callable[[], None]], Callable[[], None]] = _on_interrupt
    runner_factory: Callable[[EvidenceStore, HostConfig], RunsPlans] = build_runner
    check_factory: Callable[[EvidenceStore, HostConfig], RunsChecks] = build_check_runner

    def out(self, text: str = "") -> None:
        print(text, file=self.stdout)

    def err(self, text: str) -> None:
        print(text, file=self.stderr)

    def show(self, data: Any, as_json: bool) -> None:
        if as_json:
            self.out(json.dumps(to_data(data), indent=2))
        else:
            self.out(yaml.safe_dump(to_data(data), sort_keys=False, allow_unicode=True, width=120).rstrip())

    def confirm(self, statement: str, assume_yes: bool) -> bool:
        self.err(statement)
        if assume_yes:
            return True
        self.stderr.write(f'Type "{START_WORD}" to continue: ')
        self.stderr.flush()
        return self.stdin.readline().strip() == START_WORD


# Parsing


def _parser() -> argparse.ArgumentParser:
    info = project_info()
    parser = argparse.ArgumentParser(prog="thingamajig", description="ThingAmaJig research harness")
    parser.add_argument("--version", action="version", version=f"{info.name} {info.version}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    store = argparse.ArgumentParser(add_help=False)
    store.add_argument("--store", type=Path, required=True, help="the evidence store directory (outside any Git working tree)")
    as_json = argparse.ArgumentParser(add_help=False)
    as_json.add_argument("--json", action="store_true", help="print the view as JSON")
    host = argparse.ArgumentParser(add_help=False)
    host.add_argument("--host", type=Path, required=True, help="the operator's I-2 host file (YAML; holds no credential)")
    confirm = argparse.ArgumentParser(add_help=False)
    confirm.add_argument("--yes", action="store_true", help=f'skip typing "{START_WORD}"; the statement is still printed')

    commands.add_parser("info", help="show project information")

    p = commands.add_parser("validate", parents=[as_json], help="validate an experiment definition; records nothing")
    p.add_argument("definition", type=Path)

    p = commands.add_parser("init", help="create a new, empty evidence store")
    p.add_argument("path", type=Path)

    p = commands.add_parser("record", parents=[store], help="validate a definition and record it with its materials")
    p.add_argument("definition", type=Path)

    p = commands.add_parser("run", parents=[store, host, confirm], help="start an authorized run plan: invokes an agent")
    p.add_argument("--plan", type=Path, required=True, help="the run plan file")
    p.add_argument("--sha256", required=True, help="the plan's authorized SHA-256 digest")

    p = commands.add_parser("status", parents=[store, as_json], help="list experiments and runs, or show one run")
    p.add_argument("run_id", nargs="?", type=uuid.UUID, help="a run identity")

    p = commands.add_parser("trial", parents=[store, as_json], help="trace one trial from definition to outcome")
    p.add_argument("experiment")
    p.add_argument("trial_id", type=uuid.UUID)

    p = commands.add_parser("compare", parents=[store, as_json], help="an experiment's trials, summaries and comparison eligibility")
    p.add_argument("experiment")

    p = commands.add_parser("check", parents=[store, host, confirm], help="run a trial's frozen check suite as the I-2 user")
    p.add_argument("experiment")
    p.add_argument("trial_id", type=uuid.UUID)
    p.add_argument("--evaluator", nargs=3, metavar=("ROLE", "NAME", "VERSION"), required=True)

    ev = commands.add_parser("eval", help="the evaluation workflow").add_subparsers(dest="eval_command", required=True, metavar="STEP")

    p = ev.add_parser("status", parents=[store, as_json], help="the evaluation plan and each label's progress")
    p.add_argument("experiment")

    p = ev.add_parser("plan", parents=[store], help="fix the evaluation plan: labels, audit sample and check time limits")
    p.add_argument("experiment")
    p.add_argument("--audit-size", type=int, required=True)
    p.add_argument("--audit-seed", type=int, required=True)
    p.add_argument("--time-limit", action="append", metavar="TASK=SECONDS", required=True, help="one per task")
    p.add_argument("--by", required=True, help="who creates the plan")

    p = ev.add_parser("packet", parents=[store], help="preview, build or export a review packet")
    p.add_argument("experiment")
    p.add_argument("label")
    p.add_argument("--pass", dest="pass_kind", choices=PASSES, required=True)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--preview", action="store_true", help="list the files and cue findings; writes nothing")
    action.add_argument("--build", action="store_true", help="write the packet once")
    action.add_argument("--export", type=Path, metavar="DIR", help="write the built packet's files into a new directory")
    p.add_argument("--redactions", type=Path, help="with --build: a redactions file")

    for name, entry_help in (
        ("verdict", "record a reviewer's initial verdict from a verdict file"),
        ("adjudicate", "record a human adjudication from an adjudication file"),
    ):
        p = ev.add_parser(name, parents=[store], help=entry_help)
        p.add_argument("experiment")
        p.add_argument("label")
        p.add_argument("--pass", dest="pass_kind", choices=PASSES, required=True)
        p.add_argument("--input", type=Path, required=True)

    p = ev.add_parser("audit", parents=[store], help="record a human audit finding from an audit file")
    p.add_argument("experiment")
    p.add_argument("label")
    p.add_argument("--input", type=Path, required=True)

    p = ev.add_parser("interventions", parents=[store], help="record the interventions reported for a trial")
    p.add_argument("experiment")
    p.add_argument("trial_id", type=uuid.UUID)
    p.add_argument("--by", required=True, help="who reports them")
    p.add_argument("--intervention", action="append", default=[], help="one intervention; omit to report none")

    p = ev.add_parser("unblind", parents=[store], help="record unblinding, after every initial verdict")
    p.add_argument("experiment")
    p.add_argument("--by", required=True)
    p.add_argument("--authority", required=True, help="the recorded decision that authorizes unblinding")
    return parser


# Commands


def _info(args: argparse.Namespace, con: Console) -> int:
    info = project_info()
    con.out(f"{info.name} {info.version}")
    con.out(info.status)
    con.out(f"Initial research domains: {', '.join(info.domains)}")
    return OK


def _validate(args: argparse.Namespace, con: Console) -> int:
    result = check_definition(args.definition)
    if args.json:
        con.show(result, True)
    elif result.valid:
        con.out(f"valid: experiment {result.experiment_id}, definition sha256 {result.sha256}")
    if not result.valid:
        con.err(f"invalid experiment definition {result.path}:")
        for problem in result.problems:
            con.err(f"- {problem}")
        return REFUSED
    return OK


def _init(args: argparse.Namespace, con: Console) -> int:
    store = EvidenceStore.create(args.path)
    con.out(f"created evidence store {store.root}")
    return OK


def _record(args: argparse.Namespace, con: Console) -> int:
    manifest = open_store(args.store).record_experiment(args.definition)
    con.out(f"recorded experiment {manifest.experiment_id}")
    con.out(f"definition sha256 {manifest.definition_sha256}; {len(manifest.materials)} materials")
    return OK


def _run(args: argparse.Namespace, con: Console) -> int:
    store = open_store(args.store)
    host = load_host(args.host)
    plan = load_run_plan(args.plan, args.sha256).plan
    if not con.interactive():
        con.err("error: run reads the agent's API key at a hidden prompt and needs an interactive terminal; nothing was started")
        return REFUSED
    slots = ", ".join(str(s.order) for s in plan.slots)
    statement = (
        f"Run plan {plan.plan_id} for experiment {plan.experiment.experiment_id}: {len(plan.slots)} trial slot(s) ({slots}).\n"
        f"This invokes an agent ({host.agent_executable}) as the I-2 user {host.i2_user}, once per trial;"
        " model API costs may apply.\n"
        "The run belongs to this process and ends with it. Ctrl-C requests a stop: the request is recorded,"
        " and each trial's outcome is reported separately."
    )
    if not con.confirm(statement, args.yes):
        con.err("not started")
        return REFUSED
    try:
        key = ApiKey(con.read_secret("Agent API key (hidden): "))
    except ValueError as err:
        con.err(f"error: {err}; nothing was started")
        return REFUSED
    runner = con.runner_factory(store, host)
    stop = {"requested": False}

    def request_stop() -> None:
        if not stop["requested"]:
            con.err("\nStop requested. It is recorded as a request; waiting for the runner to report each trial's outcome.")
        stop["requested"] = True

    restore = con.on_interrupt(request_stop)
    try:
        summary = runner.run(args.plan, args.sha256, key, cancel=lambda: stop["requested"])
    finally:
        restore()
        del key
    _show_summary(summary, stop["requested"], con)
    return OK if summary.status == "completed" else NOT_SUCCESS


def _show_summary(summary: RunSummary, stop_requested: bool, con: Console) -> None:
    con.out(f"run {summary.run_id if summary.run_id is not None else '(not recorded)'}: {summary.status}")
    if summary.reason:
        con.out(f"reason: {summary.reason}")
    if stop_requested:
        con.out("a stop was requested from this terminal; the outcomes below are what the runner recorded")
    for order, trial_id, state in summary.trials:
        con.out(f"slot {order}: trial {trial_id} {state.value}")
    if summary.not_started:
        con.out(f"not started: slot(s) {', '.join(map(str, summary.not_started))}")
    if summary.run_id is not None:
        con.out(f"details: thingamajig status --store <store> {summary.run_id}")


def _status(args: argparse.Namespace, con: Console) -> int:
    store = open_store(args.store)
    if args.run_id is not None:
        con.show(run_view(store, args.run_id), args.json)
        return OK
    view = store_view(store)
    if args.json:
        con.show(view, True)
        return OK
    con.out(f"store {view.root}")
    con.out("experiments:" if view.experiments else "experiments: none recorded")
    for e in view.experiments:
        con.out(f"  {e.experiment_id}  {e.trials} trial(s)  definition {e.definition_sha256[:12]}  recorded {e.recorded_at.isoformat()}")
    con.out("runs:" if view.runs else "runs: none recorded")
    for r in view.runs:
        stop = "  stop requested" if r.stop_requested else ""
        last = r.last_event_at.isoformat() if r.last_event_at else "no events"
        con.out(f"  {r.run_id}  {r.experiment_id}  {r.status}{stop}  started {r.created_at.isoformat()}  last event {last}")
        if r.reason:
            con.out(f"    {r.reason}")
    return OK


def _trial(args: argparse.Namespace, con: Console) -> int:
    con.show(trial_view(open_store(args.store), args.experiment, args.trial_id), args.json)
    return OK


def _compare(args: argparse.Namespace, con: Console) -> int:
    con.show(experiment_view(open_store(args.store), args.experiment), args.json)
    return OK


def _check(args: argparse.Namespace, con: Console) -> int:
    store = open_store(args.store)
    host = load_host(args.host)
    role, name, version = args.evaluator
    evaluator = EvaluatorRef(role=role, name=name, version=version)
    statement = (
        f"Check trial {args.trial_id} of {args.experiment}: its frozen check suite runs once, as the I-2 user {host.i2_user},"
        " in a new workspace from the trial's snapshot. No agent is invoked."
    )
    if not con.confirm(statement, args.yes):
        con.err("not started")
        return REFUSED
    result = con.check_factory(store, host).run(args.experiment, args.trial_id, evaluator=evaluator)
    con.show(result.model_dump(mode="json"), False)
    return OK if result.outcome == "pass" else NOT_SUCCESS


def _eval(args: argparse.Namespace, con: Console) -> int:
    store = open_store(args.store)
    step = args.eval_command
    if step == "status":
        con.show(evaluation_view(store, args.experiment), args.json)
        return OK
    evaluation = Evaluation(store, args.experiment)
    if step == "plan":
        limits: dict[str, int] = {}
        for item in args.time_limit:
            task, sep, seconds = item.partition("=")
            if not sep or not task or not seconds.isdigit():
                raise InputError([f"--time-limit takes TASK=SECONDS, not {item!r}"])
            limits[task] = int(seconds)
        plan = evaluation.create_plan(audit_size=args.audit_size, audit_seed=args.audit_seed, check_time_limits=limits, created_by=args.by)
        con.out(f"evaluation plan recorded: {len(plan.labels)} label(s), {len(plan.excluded)} excluded, audit sample {', '.join(plan.audit_sample)}")
    elif step == "packet":
        _packet(args, evaluation, con)
    elif step == "verdict":
        loaded = load_entry(args.input, VerdictEntry)
        entry = loaded.entry
        verdict = evaluation.record_verdict(
            args.label,
            args.pass_kind,
            reviewer=entry.reviewer,
            verdicts=entry.verdicts,
            rationale=entry.rationale,
            raw_output=loaded.read(entry.raw_output),
            blinding_limits=list(entry.blinding_limits),
        )
        con.out(f"verdict recorded for {verdict.label} ({verdict.pass_kind}), seq {verdict.seq}")
    elif step == "audit":
        audit = load_entry(args.input, AuditEntry).entry
        finding = evaluation.record_audit(args.label, auditor=audit.auditor, verdicts=audit.verdicts, rationale=audit.rationale)
        con.out(f"audit recorded for {finding.label}, seq {finding.seq}")
    elif step == "adjudicate":
        adj = load_entry(args.input, AdjudicationEntry).entry
        record = evaluation.record_adjudication(
            args.label,
            args.pass_kind,
            adjudicator=adj.adjudicator,
            dispositions=adj.dispositions,
            rationale=adj.rationale,
            evidence=list(adj.evidence),
            leakage=list(adj.leakage),
        )
        con.out(f"adjudication recorded for {record.label} ({record.pass_kind}); resolves {len(record.resolves)} trigger(s)")
        pending = evaluation.pending_triggers(args.label, args.pass_kind)
        con.out(f"still pending: {'; '.join(pending)}" if pending else "no trigger is pending")
    elif step == "interventions":
        report = evaluation.record_interventions(args.trial_id, reported_by=args.by, interventions=list(args.intervention))
        con.out(f"interventions recorded for trial {report.trial_id}: {len(report.interventions) or 'none'}")
    elif step == "unblind":
        unblinding = evaluation.unblind(unblinded_by=args.by, authority=args.authority)
        con.out(f"unblinding recorded for {unblinding.labels} label(s)")
    return OK


def _packet(args: argparse.Namespace, evaluation: Evaluation, con: Console) -> None:
    pass_kind: PassKind = args.pass_kind
    if args.redactions is not None and not args.build:
        raise InputError(["--redactions applies only with --build"])
    if args.preview:
        preview = evaluation.preview_packet(args.label, pass_kind)
        con.show(
            {
                "files": {name: f"{len(content)} bytes" for name, content in sorted(preview.files.items())},
                "cue_findings": [f"{f.file}: {f.kind} cue {f.cue!r} ({f.count}x)" for f in preview.cue_findings],
            },
            False,
        )
    elif args.build:
        given = redactions(load_entry(args.redactions, RedactionsEntry)) if args.redactions is not None else None
        packet = evaluation.build_packet(args.label, pass_kind, redactions=given)
        con.out(f"packet built: {packet.label} ({packet.pass_kind}), {len(packet.files)} file(s), {len(packet.redactions)} redaction(s)")
        for cue in packet.cue_findings:
            con.out(f"remaining cue: {cue.file}: {cue.kind} {cue.cue!r} ({cue.count}x)")
    else:
        files = evaluation.packet_files(args.label, pass_kind)
        target: Path = args.export
        target.mkdir()
        for name, content in sorted(files.items()):
            (target / name).write_bytes(content)
        con.out(f"exported {len(files)} file(s) to {target}")


COMMANDS: dict[str, Callable[[argparse.Namespace, Console], int]] = {
    "info": _info,
    "validate": _validate,
    "init": _init,
    "record": _record,
    "run": _run,
    "status": _status,
    "trial": _trial,
    "compare": _compare,
    "check": _check,
    "eval": _eval,
}

_REFUSALS = (
    DefinitionError,
    EvidenceStoreError,
    EvaluationError,
    HostError,
    InputError,
    RunPlanError,
    CheckExecutionError,
    ValidationError,
)


def cli(argv: Sequence[str] | None = None, console: Console | None = None) -> int:
    """Run one command and return its exit code."""
    con = console or Console()
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else USAGE
    try:
        return COMMANDS[args.command](args, con)
    except _REFUSALS as err:
        problems: tuple[str, ...] = getattr(err, "problems", ())
        con.err(f"error: {str(err).splitlines()[0]}")
        for problem in problems:
            con.err(f"- {problem}")
        return REFUSED
    except OSError as err:
        where = f": {err.filename}" if err.filename else ""
        con.err(f"error: {err.strerror or err}{where}")
        return REFUSED


def main() -> None:
    sys.exit(cli())


if __name__ == "__main__":
    main()
