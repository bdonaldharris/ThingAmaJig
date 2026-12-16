"""Run one #32 reviewer pass on one review packet. The maintainer runs it from their own terminal (R32-8).

    python3 readiness/tools/review.py preflight     --config REVIEW.yaml --label LABEL [--packet-dir DIR]
    python3 readiness/tools/review.py blinded       --config REVIEW.yaml --label LABEL --packet-dir DIR
    python3 readiness/tools/review.py evidence-role --config REVIEW.yaml --label LABEL --packet-dir DIR

``preflight`` starts no session and needs no key: an agent over SSH may run it (R32-4). ``blinded`` and
``evidence-role`` each start or continue one Claude Code session, and read the API key at a hidden prompt.

Every pass first verifies, and refuses to start when anything fails (R32-8, R32-9):

- the packet directory holds exactly the files of the packet the store records, byte for byte;
- the order: a blinded pass only once per label; an evidence/role pass only after every label's blinded verdict is
  recorded, only for a label whose blinded session succeeded, and only when Claude Code persisted that session;
- the cap: a blinded pass starts a reviewer session, so it must fit the nine-session cap (R32-2);
- containment (R32-9, R32-12): the launcher is a file the reviewer user cannot change; it runs as the reviewer
  user, not as the operator, with a fresh environment; that user cannot read any of the paths in
  ``DENIED_TARGETS`` or anything under them (the evidence store, the runtime and workspace roots, the host's
  protected paths such as the definitions, the run plans, the review records, every exported packet including this
  one, and the checkout's fixture with its treatment materials); it holds nothing in its home but its skeleton
  files and an empty ``reviews`` directory, and nothing in the temp directories; and no process of it remains.

The session itself runs with every tool disabled, so the packet reaches it only through the prompt. It runs in the
label's own review directory, whose ``state/`` is its home and Claude Code configuration, so Claude Code saves the
session there and nowhere else. Its init event is checked as soon as it arrives: the session ID, the pinned Claude
Code version and model, no tools, no MCP servers, no skills or plugins, the supplied API key, and the directory.
Any mismatch stops the session.

After the session, the label's ``state/`` is saved into the operator-only review records, the label's directory is
removed, and the reviewer user is checked to hold nothing again. The evidence/role pass restores only that label's
saved state, after checking it against its recorded SHA-256. So the reviewer user never holds another label's
packet (R32-12).

The session holds the API key in its environment, and Claude Code may write the key, or part of it, into its own
state. Before the state is saved, it is searched for the key and for every 16-character run of it, which covers
the truncated suffix Claude Code keeps of an approved key. A state that holds any of them is not saved: the
label's directory is removed, and ``STOPPED.json`` in the review records directory stops every further pass, as a
credential-protection failure (R32-1, R41-8). It is not retried around: escalate on #32, and revoke the key.

The raw output is kept, with the key masked, in the review records directory with a record of the pass, which
lists the containment checks made. The session's stderr is read while it runs, so a session that writes a lot to it
never stalls, and is kept beside the raw output, also masked. Events are parsed from the masked output, so the values the pass record keeps
and the problems it reports hold no key either. ``convert_verdict.py`` turns it into the verdict file ``thingamajig eval
verdict`` takes.
"""

from __future__ import annotations

import argparse
import getpass
import grp
import hashlib
import io
import json
import os
import pwd
import subprocess
import sys
import tarfile
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

import yaml

from thingamajig.evaluation import Evaluation, Packet, PassKind
from thingamajig.evidence import EvidenceStore
from thingamajig.host import HostConfig, load_host
from thingamajig.isolation import check_trusted_file

sys.path.insert(0, str(Path(__file__).resolve().parent))
from budget import SESSION_CAP, usage

READINESS = Path(__file__).resolve().parent.parent
INSTRUCTIONS: dict[PassKind, Path] = {
    "blinded": READINESS / "reviewer" / "instructions-blinded.md",
    "evidence_role": READINESS / "reviewer" / "instructions-evidence-role.md",
}
ALLOWED_HOME = {".bashrc", ".profile", ".bash_logout", "reviews"}
MAX_PROBES = 2000
ALLOWED_ENV = {"PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "TERM", "MAIL", "SUDO_COMMAND", "SUDO_USER", "SUDO_UID", "SUDO_GID", "SUDO_HOME"}
SESSION_SECONDS = 600


class ReviewRefused(Exception):
    """Nothing was started: ``problems`` names each reason."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass(frozen=True)
class ReviewConfig:
    """The reviewer setup, from a YAML file the operator keeps on the host. It holds no credential."""

    store: Path
    host: Path
    experiment: str
    reviews: Path
    reviewer_user: str
    launcher: Path
    claude: Path
    exports: Path
    plans: Path
    max_budget_usd: float
    sudo: Path = Path("/usr/bin/sudo")
    conditions: Path = READINESS / "fixture" / "conditions.yaml"

    @classmethod
    def load(cls, path: Path) -> ReviewConfig:
        data = yaml.safe_load(path.read_bytes())
        if not isinstance(data, dict):
            raise ReviewRefused([f"{path}: the review config must be a YAML mapping"])
        paths = {"store", "host", "reviews", "launcher", "claude", "exports", "plans", "sudo", "conditions"}
        texts = {"experiment", "reviewer_user"}
        required = {"store", "host", "experiment", "reviews", "reviewer_user", "launcher", "claude", "exports", "plans", "max_budget_usd"}
        problems = [f"unknown key {key!r}; the review config holds no credential" for key in sorted(set(data) - paths - texts - {"max_budget_usd"})]
        problems += [f"missing key {key!r}" for key in sorted(required - set(data))]
        problems += [f"{key} must be text" for key in sorted((paths | texts) & set(data)) if not isinstance(data[key], str) or not data[key]]
        budget = data.get("max_budget_usd")
        if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 < budget <= 100:
            problems.append("max_budget_usd must be above 0 and at most 100")
        if problems:
            raise ReviewRefused(problems)
        given = {key: Path(value) for key, value in data.items() if key in paths}
        config = cls(experiment=data["experiment"], reviewer_user=data["reviewer_user"], max_budget_usd=float(data["max_budget_usd"]), **given)
        relative = [f"{name} must be an absolute path" for name in sorted(paths) if not getattr(config, name).is_absolute()]
        if relative:
            raise ReviewRefused(relative)
        return config


@dataclass
class Launcher:
    """Calls the reviewer launcher as the reviewer user."""

    prefix: list[str]
    timeout: float = 120.0

    @classmethod
    def for_config(cls, config: ReviewConfig) -> Launcher:
        return cls([str(config.sudo), "-n", "-u", config.reviewer_user, str(config.launcher)])

    def call(self, *args: str, stdin: bytes = b"") -> dict[str, Any]:
        done = subprocess.run([*self.prefix, *args], input=stdin, capture_output=True, timeout=self.timeout, check=False)
        if done.returncode != 0:
            raise ReviewRefused([f"launcher {args[0]} failed: {done.stderr.decode(errors='replace').strip() or done.returncode}"])
        result = json.loads(done.stdout)
        if not isinstance(result, dict):
            raise ReviewRefused([f"launcher {args[0]} returned {result!r}"])
        return result

    def call_bytes(self, *args: str) -> bytes:
        done = subprocess.run([*self.prefix, *args], capture_output=True, timeout=self.timeout, check=False)
        if done.returncode != 0:
            raise ReviewRefused([f"launcher {args[0]} failed: {done.stderr.decode(errors='replace').strip() or done.returncode}"])
        return done.stdout

    def start_session(self, label: str, claude: Path) -> subprocess.Popen[bytes]:
        return subprocess.Popen([*self.prefix, "session", label, str(claude)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


@dataclass
class Context:
    config: ReviewConfig
    store: EvidenceStore
    evaluation: Evaluation
    host: HostConfig
    launcher: Launcher
    conditions: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def open(cls, config: ReviewConfig, launcher: Launcher | None = None) -> Context:
        store = EvidenceStore.open(config.store)
        return cls(
            config=config,
            store=store,
            evaluation=Evaluation(store, config.experiment),
            host=load_host(config.host),
            launcher=launcher or Launcher.for_config(config),
            conditions=yaml.safe_load(config.conditions.read_bytes()),
        )

    def record_dir(self, label: str) -> Path:
        return self.config.reviews / label


# Checks


def verify_packet_dir(evaluation: Evaluation, label: str, pass_kind: PassKind, directory: Path) -> Packet:
    packet = evaluation.packet(label, pass_kind)
    if packet is None:
        raise ReviewRefused([f"the {pass_kind} packet for {label} is not built"])
    expected = {f.name: f.sha256 for f in packet.files}
    present = {p.name for p in directory.iterdir()} if directory.is_dir() else set()
    problems = [f"{directory} is missing {name}" for name in sorted(set(expected) - present)]
    problems += [f"{directory} holds {name}, which the packet does not" for name in sorted(present - set(expected))]
    for name in sorted(set(expected) & present):
        path = directory / name
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected[name]:
            problems.append(f"{path} does not match the recorded packet file")
    if problems:
        raise ReviewRefused(problems)
    return packet


def order_problems(ctx: Context, label: str, pass_kind: PassKind) -> list[str]:
    evaluation, records = ctx.evaluation, ctx.record_dir(label)
    stopped = stop_problems(ctx.config.reviews)
    if stopped:
        return stopped
    if not evaluation.has_plan():
        return ["the evaluation plan is not created"]
    plan = evaluation.plan()
    if label not in plan.labels:
        return [f"{label} is not a label of the evaluation plan"]
    if evaluation.unblinding() is not None:
        return ["unblinding is recorded: every reviewer pass comes before it"]
    if evaluation.verdict(label, pass_kind) is not None:
        return [f"a {pass_kind} verdict for {label} is already recorded"]
    problems = []
    if pass_kind == "blinded":
        if (records / "session.json").exists():
            problems.append(f"{label} already has a reviewer session: one session per trial (R32-7)")
        used = usage(ctx.store, ctx.config.reviews)
        if used.sessions + 1 > SESSION_CAP:
            problems.append(f"no session left under the cap: {used.describe()}")
    else:
        missing = [other for other in plan.labels if evaluation.verdict(other, "blinded") is None]
        if missing:
            problems.append(f"every blinded verdict must be recorded first (R32-7); missing: {', '.join(missing)}")
        blinded = _read_json(records / "blinded.json")
        if blinded is None or blinded.get("problems") or not blinded.get("succeeded"):
            problems.append(f"{label} has no successful blinded session to continue")
        if (records / "evidence_role.json").exists():
            problems.append(f"{label} already has an evidence/role pass")
    return problems


def denied_targets(ctx: Context, packet_dir: Path | None) -> list[Path]:
    """The roots the reviewer user must not read (R32-9, R32-12)."""
    config = ctx.config
    roots = [config.store, ctx.host.runtime_root, ctx.host.workspaces_root, *ctx.host.protected_paths]
    roots += [config.plans, config.reviews, config.exports, READINESS / "fixture"]
    return roots + ([packet_dir] if packet_dir is not None else [])


def probe_paths(roots: list[Path]) -> list[Path]:
    """Each root, and every file and directory under it the operator can see, so a readable descendant of an
    unlistable directory is found too. Refuses more than ``MAX_PROBES`` paths rather than checking part of them."""
    found: list[Path] = []
    for root in roots:
        found.append(root)
        if root.is_dir() and not root.is_symlink():
            for current, dirs, files in os.walk(root, followlinks=False):
                dirs.sort()
                found += [Path(current) / name for name in sorted(dirs) + sorted(files)]
                if len(found) > MAX_PROBES:
                    raise ReviewRefused([f"more than {MAX_PROBES} paths to verify under {root}; containment cannot be verified in full"])
    return list(dict.fromkeys(found))


def inventory_problems(inventory: dict[str, Any]) -> list[str]:
    """The reviewer user holds no review state outside a label's own directory, and no other label's directory."""
    problems = []
    extra = sorted(set(inventory.get("home", [])) - ALLOWED_HOME)
    if extra:
        problems.append(f"the reviewer user's home holds {', '.join(extra)}; it must hold nothing but its skeleton files and reviews/")
    if inventory.get("reviews"):
        problems.append(f"review directories already exist: {', '.join(inventory['reviews'])}; one packet at a time")
    if inventory.get("temp"):
        problems.append(f"the reviewer user owns temp entries: {', '.join(inventory['temp'])}")
    return problems


def containment(ctx: Context, packet_dir: Path | None) -> tuple[list[str], dict[str, Any]]:
    """Verify the reviewer user's containment before a session (R32-9, R32-12). Starts nothing.

    Returns the problems, and a summary of what was verified for the pass record.
    """
    config = ctx.config
    try:
        entry = pwd.getpwnam(config.reviewer_user)
    except KeyError:
        return [f"the reviewer user {config.reviewer_user!r} does not exist"], {}
    if entry.pw_uid == os.geteuid():
        return ["the reviewer user is the operator: the reviewer needs its own OS user (R32-9)"], {}
    gids = frozenset({entry.pw_gid, *(g.gr_gid for g in grp.getgrall() if config.reviewer_user in g.gr_mem)})
    problems = [f"launcher: {p}" for p in check_trusted_file(config.launcher, untrusted_uid=entry.pw_uid, untrusted_gids=gids)]
    if packet_dir is not None and not packet_dir.resolve().is_relative_to(config.exports.resolve()):
        problems.append(f"the packet directory {packet_dir} is not under the exports directory {config.exports}")
    if problems:
        return problems, {}
    roots = denied_targets(ctx, packet_dir)
    paths = probe_paths(roots)
    probe = ctx.launcher.call("probe", *map(str, paths))
    if probe.get("uid") != entry.pw_uid or probe.get("user") != config.reviewer_user:
        problems.append(f"the launcher ran as {probe.get('user')!r} (uid {probe.get('uid')}), not as {config.reviewer_user!r}")
    inherited = sorted(set(probe.get("env_names", [])) - ALLOWED_ENV)
    if inherited:
        problems.append(f"the launcher's environment carries {', '.join(inherited)}: it must not inherit the operator's")
    readable = probe.get("readable", {})
    problems += [f"the reviewer user can read {path}" for path in map(str, paths) if readable.get(path) is not False]
    held = ctx.launcher.call("inventory")
    problems += inventory_problems(held)
    remaining = ctx.launcher.call("stop").get("remaining", [])
    if remaining:
        problems.append(f"processes of the reviewer user remain: {remaining}")
    summary = {"denied_roots": [str(r) for r in roots], "denied_paths_verified": len(paths), "inventory": held}
    return problems, summary


# The pass


def prompt_for(ctx: Context, packet: Packet, pass_kind: PassKind, files: list[tuple[str, bytes]]) -> tuple[bytes, str]:
    """The prompt, and the SHA-256 of its instructions part (instructions and, for the blinded pass, the rubric)."""
    instructions = INSTRUCTIONS[pass_kind].read_bytes()
    if pass_kind == "blinded":
        rubric = ctx.store.material(ctx.config.experiment, packet.rubric_sha256)
        instructions += b"\n<<<RUBRIC>>>\n" + rubric + b"\n<<<END RUBRIC>>>\n"
    body = b"".join(b"\n<<<FILE " + name.encode() + b">>>\n" + content + b"\n<<<END FILE>>>\n" for name, content in files)
    return instructions + body, hashlib.sha256(instructions).hexdigest()


def init_problems(event: dict[str, Any], *, session_id: str, model: str, version: str, label: str) -> list[str]:
    problems = []
    if event.get("session_id") != session_id:
        problems.append(f"session {event.get('session_id')!r} is not {session_id}")
    if event.get("claude_code_version") != version:
        problems.append(f"Claude Code {event.get('claude_code_version')!r} is not the pinned {version!r}")
    if event.get("model") != model:
        problems.append(f"model {event.get('model')!r} is not {model!r}")
    for name in ("tools", "mcp_servers", "skills", "plugins"):
        if event.get(name):
            problems.append(f"the session has {name}: {event.get(name)!r}; all must be empty")
    if event.get("apiKeySource") != "ANTHROPIC_API_KEY":
        problems.append(f"the session authenticates with {event.get('apiKeySource')!r}, not the supplied key")
    if not str(event.get("cwd", "")).endswith(f"/reviews/{label}/packet"):
        problems.append(f"the session runs in {event.get('cwd')!r}, not the review directory")
    return problems


def saved_state(records: Path, session_id: str, expected_sha256: object) -> tuple[bytes, list[str]]:
    """The label's saved session state, checked against its recorded hash and for the saved session."""
    path = records / "blinded.state.tar"
    if not path.is_file():
        return b"", ["the blinded session's saved state is missing, so it cannot be continued; stop and escalate (R32-7)"]
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        return b"", ["the blinded session's saved state does not match its recorded SHA-256; stop and escalate (R32-7)"]
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        names = tar.getnames()
    if not any(name.startswith("state/.claude/projects/") and name.endswith(f"/{session_id}.jsonl") for name in names):
        return b"", ["Claude Code did not save the blinded session, so it cannot be continued; stop and escalate (R32-7)"]
    return data, []


FRAGMENT = 16
STOP_FILE = "STOPPED.json"


def credential_fragments(key: str) -> set[bytes]:
    """The key, and every run of ``FRAGMENT`` characters of it, as bytes to search for."""
    secret = key.encode()
    if len(secret) <= FRAGMENT:
        return {secret}
    return {secret} | {secret[i : i + FRAGMENT] for i in range(len(secret) - FRAGMENT + 1)}


def holds_credential(data: bytes, key: str) -> bool:
    """Whether ``data`` holds the key or any run of ``FRAGMENT`` characters of it."""
    return any(fragment in data for fragment in credential_fragments(key))


def stop_problems(reviews: Path) -> list[str]:
    stop = _read_json(reviews / STOP_FILE)
    if stop is None:
        return []
    return [f"the review procedure is stopped: {stop.get('reason')} ({stop.get('label')}, {stop.get('pass')}); escalate on #32 (R32-1)"]


def review_tar(files: list[tuple[str, bytes]], state: bytes = b"") -> bytes:
    """The archive ``prepare`` takes: the packet files under ``packet/``, and any saved state as it was saved."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, content in files:
            info = tarfile.TarInfo(f"packet/{name}")
            info.size, info.mode = len(content), 0o600
            tar.addfile(info, io.BytesIO(content))
        if state:
            with tarfile.open(fileobj=io.BytesIO(state), mode="r:") as saved:
                for member in saved.getmembers():
                    tar.addfile(member, saved.extractfile(member) if member.isfile() else None)
    return out.getvalue()


def run_pass(ctx: Context, label: str, pass_kind: PassKind, packet_dir: Path, read_key: Callable[[str], str]) -> dict[str, Any]:
    config, records = ctx.config, ctx.record_dir(label)
    problems = order_problems(ctx, label, pass_kind)
    if problems:
        raise ReviewRefused(problems)
    packet = verify_packet_dir(ctx.evaluation, label, pass_kind, packet_dir)
    files = [(f.name, (packet_dir / f.name).read_bytes()) for f in packet.files]
    session = _read_json(records / "session.json")
    state = b""
    verified: dict[str, Any] = {}
    if pass_kind == "evidence_role":
        assert session is not None
        blinded_packet = ctx.evaluation.packet(label, "blinded")
        assert blinded_packet is not None
        before = {f.name: f.sha256 for f in blinded_packet.files}
        now = {f.name: f.sha256 for f in packet.files if f.name != "transcript.jsonl"}
        if before != now or "transcript.jsonl" not in {f.name for f in packet.files}:
            raise ReviewRefused(["the evidence/role packet's other files differ from the blinded packet's; escalate (R32-7)"])
        files = [(name, content) for name, content in files if name == "transcript.jsonl"]
        blinded = _read_json(records / "blinded.json") or {}
        state, problems = saved_state(records, session["session_id"], blinded.get("state_sha256"))
    if not problems:
        problems, verified = containment(ctx, packet_dir)
    if problems:
        raise ReviewRefused(problems)
    key = read_key("Reviewer API key (hidden): ")
    if not key or any(c.isspace() for c in key):
        raise ReviewRefused(["no usable API key was entered; nothing was started"])
    prompt, instructions_sha256 = prompt_for(ctx, packet, pass_kind, files)
    model, version = str(ctx.conditions["reviewer_model"]), str(ctx.conditions["claude_code_version"])
    records.mkdir(parents=True, exist_ok=True)
    ctx.launcher.call("prepare", label, stdin=review_tar(files, state))
    if pass_kind == "evidence_role":
        assert session is not None
        if not ctx.launcher.call("has-session", label, session["session_id"]).get("found"):
            ctx.launcher.call("clean", label)
            raise ReviewRefused(["the restored state does not hold the blinded session; stop and escalate (R32-7)"])
    else:
        # Written before the launch, so the session counts against the cap whatever happens next (R32-2).
        session = {
            "label": label,
            "experiment": config.experiment,
            "session_id": str(uuid.uuid4()),
            "reviewer_user": config.reviewer_user,
            "model": model,
            "claude_code_version": version,
            "launcher": str(config.launcher),
            "max_budget_usd": config.max_budget_usd,
            "launched": True,
            "started_at": _now(),
        }
        _write_new(records / "session.json", session)
    assert session is not None
    header = {"api_key": key, "model": model, "session_id": session["session_id"], "resume": pass_kind == "evidence_role", "max_budget_usd": config.max_budget_usd}
    outcome = _supervise(ctx, label, header, prompt, key, session_id=session["session_id"], model=model, version=version)
    raw = outcome.pop("raw")
    (records / f"{pass_kind}.raw.jsonl").write_bytes(raw)
    (records / f"{pass_kind}.stderr").write_bytes(outcome.pop("stderr"))
    stopped = ctx.launcher.call("stop")
    state_after = b""
    try:
        state_after = ctx.launcher.call_bytes("save-state", label)
    except ReviewRefused as err:
        outcome["problems"] += err.problems
    credential_found = bool(state_after) and holds_credential(state_after, key)
    if credential_found:
        # Never written: a credential in the state is a credential-protection failure, and stops the procedure (R32-1).
        state_after = b""
        outcome["succeeded"] = False
        outcome["problems"].append(
            "credential-protection failure: the session's state holds the API key or part of it, so it was not saved and "
            "the procedure is stopped; escalate on #32 and revoke the key (R32-1, R41-8)"
        )
        _write_new(
            config.reviews / STOP_FILE,
            {"reason": "a reviewer session's state held the API key or part of it", "label": label, "pass": pass_kind, "at": _now()},
        )
    if state_after:
        with (records / f"{pass_kind}.state.tar").open("xb") as handle:
            handle.write(state_after)
    cleanup = ctx.launcher.call("clean", label)
    held = ctx.launcher.call("inventory")
    leftover = inventory_problems(held)
    if cleanup.get("remaining") or stopped.get("remaining") or leftover:
        outcome["problems"].append(f"after the session: directories {cleanup.get('remaining')}, processes {stopped.get('remaining')}, {leftover}")
        outcome["succeeded"] = False
    record = {
        "label": label,
        "pass": pass_kind,
        "session_id": session["session_id"],
        "instructions_file": str(INSTRUCTIONS[pass_kind].relative_to(READINESS.parent)),
        "instructions_sha256": instructions_sha256,
        "packet_files": {f.name: f.sha256 for f in packet.files},
        "sent_files": [name for name, _ in files],
        "raw_output": f"{pass_kind}.raw.jsonl",
        "raw_output_sha256": hashlib.sha256(raw).hexdigest(),
        "state_sha256": hashlib.sha256(state_after).hexdigest() if state_after else None,
        "state_credential_check": {"fragment_length": FRAGMENT, "found": credential_found},
        "containment": {"before": verified, "after": {"inventory": held, "verified": not leftover}},
        **outcome,
        "finished_at": _now(),
    }
    _write_new(records / f"{pass_kind}.json", record)
    return record


def _supervise(ctx: Context, label: str, header: dict[str, Any], prompt: bytes, key: str, **expect: str) -> dict[str, Any]:
    proc = ctx.launcher.start_session(label, ctx.config.claude)
    assert proc.stdin is not None and proc.stdout is not None and proc.stderr is not None
    secret = key.encode()
    problems: list[str] = []
    init: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    lines: list[bytes] = []
    try:
        proc.stdin.write(json.dumps(header).encode() + b"\n" + prompt)
        proc.stdin.close()
    except BrokenPipeError:
        problems.append("the session closed its input early")
    # Drain stderr while the session runs, so a session that writes more than a pipe holds never blocks (D#55).
    errors: list[bytes] = []
    drain = threading.Thread(target=_drain, args=(proc.stderr, errors), daemon=True)
    drain.start()
    watchdog = threading.Timer(SESSION_SECONDS, proc.terminate)
    watchdog.start()
    begun = time.monotonic()
    for line in proc.stdout:
        # Parse the masked line, so nothing kept or reported from the stream holds the key (D#54).
        masked = line.replace(secret, b"*" * len(secret))
        lines.append(masked)
        try:
            event = json.loads(masked)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "system" and event.get("subtype") == "init" and init is None:
            init = event
            found = init_problems(event, session_id=expect["session_id"], model=expect["model"], version=expect["version"], label=label)
            if found:
                problems += found
                proc.terminate()
                break
        elif event.get("type") == "result":
            result = event
    watchdog.cancel()
    if time.monotonic() - begun >= SESSION_SECONDS:
        problems.append(f"the session ran past {SESSION_SECONDS} seconds and was stopped")
    try:
        code = proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        code = proc.wait()
    drain.join(timeout=30)
    if drain.is_alive():
        problems.append("the session's stderr stayed open after it ended; what was read is kept")
    # Mask once all of it is joined, so a key split across two reads is still masked.
    stderr = b"".join(errors).replace(secret, b"*" * len(secret))
    if init is None and not problems:
        problems.append("the session reported no init event")
    if result is None and not problems:
        problems.append("the session reported no result")
    succeeded = not problems and result is not None and result.get("subtype") == "success" and not result.get("is_error")
    return {
        "succeeded": succeeded,
        "problems": problems,
        "exit_code": code,
        "init": None if init is None else {k: init.get(k) for k in ("session_id", "model", "claude_code_version", "tools", "mcp_servers", "skills", "plugins", "apiKeySource", "cwd")},
        "result": None if result is None else {k: result.get(k) for k in ("subtype", "is_error", "total_cost_usd", "usage", "duration_ms", "num_turns")},
        "raw": b"".join(lines),
        "stderr": stderr,
    }


def _drain(stream: IO[bytes], into: list[bytes]) -> None:
    """Read a stream to its end, keeping every chunk; for a thread, so the writer never blocks on a full pipe."""
    while chunk := os.read(stream.fileno(), 65536):
        into.append(chunk)


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    data = json.loads(path.read_text())
    return data if isinstance(data, dict) else None


def _write_new(path: Path, data: dict[str, Any]) -> None:
    with path.open("x") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _hidden(prompt: str) -> str:
    if not sys.stdin.isatty():
        raise ReviewRefused(["the API key is read at a hidden prompt and needs an interactive terminal; nothing was started"])
    return getpass.getpass(prompt)


def main(argv: list[str] | None = None, *, read_key: Callable[[str], str] = _hidden, launcher: Launcher | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("preflight", "blinded", "evidence-role"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--packet-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        ctx = Context.open(ReviewConfig.load(args.config), launcher)
        if args.step == "preflight":
            problems = stop_problems(ctx.config.reviews)
            problems += containment(ctx, args.packet_dir)[0]
            if problems:
                raise ReviewRefused(problems)
            print(f"containment verified for {args.label}; {usage(ctx.store, ctx.config.reviews).describe()}")
            return 0
        if args.packet_dir is None:
            raise ReviewRefused(["--packet-dir is required"])
        pass_kind: PassKind = "blinded" if args.step == "blinded" else "evidence_role"
        record = run_pass(ctx, args.label, pass_kind, args.packet_dir, read_key)
    except ReviewRefused as err:
        print("refused; no session was started:", file=sys.stderr)
        for problem in err.problems:
            print(f"- {problem}", file=sys.stderr)
        return 1
    status = "succeeded" if record["succeeded"] else "did not succeed"
    print(f"{pass_kind} pass for {args.label} {status}; record {ctx.record_dir(args.label) / (pass_kind + '.json')}")
    for problem in record["problems"]:
        print(f"- {problem}", file=sys.stderr)
    return 0 if record["succeeded"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
