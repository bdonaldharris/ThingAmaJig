"""The #32 readiness tooling: the synthetic fixture, run plans, and the scripted reviewer (R32-5, R32-8, R32-9).

No test here starts a real agent, uses a key, or reaches the network: refs and archives are read through fakes,
and the reviewer session is a fake Claude Code that records what it received.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import uuid
from pathlib import Path
from typing import Any

import pytest
import yaml
from conftest import DefinitionFiles
from test_evaluation import ALL_PASS, REVIEWER, Harness, label_of, planned

from thingamajig.definition import load_definition
from thingamajig.evidence import EvidenceStore, TrialState
from thingamajig.host import parse_host
from thingamajig.inputs import VerdictEntry, load_entry
from thingamajig.materials import verify_materials
from thingamajig.runplan import parse_run_plan, plan_problems

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "readiness" / "tools"
FIXTURE = ROOT / "readiness" / "fixture"
sys.path.insert(0, str(TOOLS))

import budget
import build_fixture
import convert_verdict
import make_plan
import review
import review_launcher

DEFINITIONS = ("readiness-adapter-demo", "readiness-end-to-end")
KEY = "sk-test-readiness-key-0123456789"


# The fixture (R32-5)


@pytest.mark.skipif(shutil.which("git") is None, reason="git computes the pinned commit IDs")
def test_the_committed_fixture_is_exactly_what_the_builder_makes() -> None:
    assert build_fixture.main(["--check"]) == 0


@pytest.mark.parametrize("name", DEFINITIONS)
def test_both_definitions_validate_with_their_materials_and_name_no_research_task(name: str) -> None:
    loaded = load_definition(FIXTURE / f"{name}.yaml")
    verify_materials(loaded)  # hashes and the content-equivalence check (#29 D3)
    definition = loaded.definition
    assert definition.experiment_id == name and name.startswith("readiness-")
    assert "Not a research question" in definition.question
    text = (FIXTURE / f"{name}.yaml").read_text().lower()
    for forbidden in ("testbed/issues/14", "builder-garage-testbed", "chirp"):
        assert forbidden not in text
    assert {(e.role, e.name) for e in definition.evaluators} == {("checks", "thingamajig-check-runner"), ("reviewer", "readiness-reviewer")}


def test_the_demonstration_runs_arms_b_and_c_and_the_end_to_end_run_all_three_arms() -> None:
    demo = load_definition(FIXTURE / "readiness-adapter-demo.yaml").definition
    e2e = load_definition(FIXTURE / "readiness-end-to-end.yaml").definition
    assert [s.arm for s in demo.assignment.allocation] == ["B", "C"]
    assert sorted(s.arm for s in e2e.assignment.allocation) == ["A", "B", "C"]


def test_the_baseline_snapshot_has_no_git_directory_and_fixed_metadata() -> None:
    with tarfile.open(FIXTURE / "baseline.tar") as tar:
        members = tar.getmembers()
    assert not any(m.name.startswith(".git") for m in members)
    assert all(m.mtime == 0 and m.uid == 0 and m.gid == 0 for m in members)


def _workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    with tarfile.open(FIXTURE / "baseline.tar") as tar:
        tar.extractall(workspace, filter="data")
    shutil.copy(FIXTURE / "task" / "check-suite.sh", tmp_path / "check-suite")
    return workspace


def _suite(workspace: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["/bin/sh", str(workspace.parent / "check-suite")], cwd=workspace, capture_output=True, text=True, check=False)


SOLUTION = '''

def top_words(text: str, n: int) -> list[tuple[str, int]]:
    """The ``n`` most frequent words with their counts, most frequent first, ties alphabetical."""
    if n < 0:
        raise ValueError("n must not be negative")
    return sorted(count_words(text).items(), key=lambda item: (-item[1], item[0]))[:n]
'''


def test_the_check_suite_fails_the_baseline_and_passes_a_correct_solution(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    assert _suite(workspace).returncode != 0
    core = workspace / "tally" / "core.py"
    core.write_text(core.read_text() + SOLUTION)
    init = workspace / "tally" / "__init__.py"
    init.write_text(init.read_text().replace("import count_words", "import count_words, top_words").replace('["count_words"]', '["count_words", "top_words"]'))
    done = _suite(workspace)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "acceptance checks passed" in done.stdout


def test_the_check_suite_fails_a_solution_that_ignores_ties(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    core = workspace / "tally" / "core.py"
    wrong = SOLUTION.replace("key=lambda item: (-item[1], item[0])", "key=lambda item: -item[1]")
    core.write_text(core.read_text() + wrong)
    init = workspace / "tally" / "__init__.py"
    init.write_text(init.read_text().replace("import count_words", "import count_words, top_words"))
    assert _suite(workspace).returncode != 0


# Run plans (R32-1, R32-2; R41-9)

GARAGE = {"refs/heads/main": "1" * 40, "refs/tags/v1": "2" * 40}
TESTBED = {"refs/heads/main": "3" * 40, "refs/heads/staging": "4" * 40}
THINGAMAJIG = {"refs/heads/main": "5" * 40, "refs/heads/issue-32-readiness": "6" * 40}
PILOT_SHA = "fe8f6b67ca8b62a2da57733844b00284d433490c33d9cf75ac668a5ffd13b2d7"


def read_refs(url: str) -> dict[str, str]:
    return {"builder-garage.git": GARAGE, "builder-garage-testbed.git": TESTBED, "ThingAmaJig.git": THINGAMAJIG}[url.rsplit("/", 1)[1]]


def readiness_store(tmp_path: Path) -> EvidenceStore:
    store = EvidenceStore.create(tmp_path / "store")
    for name in DEFINITIONS:
        store.record_experiment(FIXTURE / f"{name}.yaml")
    return store


def plan_for(store: EvidenceStore, reviews: Path, experiment: str, replacements: int = 0, archive: str = PILOT_SHA) -> bytes:
    return make_plan.make_plan(store, reviews, experiment, "plan-1", replacements, read_refs=read_refs, hash_archive=lambda url: archive)


def test_a_plan_matches_the_recorded_experiment_and_pins_protected_history(tmp_path: Path) -> None:
    store = readiness_store(tmp_path)
    raw = plan_for(store, tmp_path / "reviews", "readiness-adapter-demo", 1)
    plan = parse_run_plan(raw, hashlib.sha256(raw).hexdigest()).plan
    manifest = store.manifest("readiness-adapter-demo")
    definition = store.definition("readiness-adapter-demo")
    assert plan_problems(plan, definition=definition.definition, definition_sha256=manifest.definition_sha256, materials=dict(manifest.materials)) == []
    assert [(s.order, s.arm) for s in plan.slots] == [(1, "B"), (2, "C")]
    assert (plan.budgets.max_attempts, plan.budgets.max_replacements, plan.budgets.trial_time_seconds) == (3, 1, 900)
    repos = {r.url.rsplit("/", 1)[1]: r for r in plan.protected.repositories}
    assert repos["builder-garage.git"].exact and repos["builder-garage.git"].refs == GARAGE
    assert repos["builder-garage-testbed.git"].exact and repos["builder-garage-testbed.git"].refs == TESTBED
    assert not repos["ThingAmaJig.git"].exact and repos["ThingAmaJig.git"].refs == {"refs/heads/main": "5" * 40}
    assert [a.sha256 for a in plan.protected.archives] == [PILOT_SHA]
    assert "#32 R32-1" in plan.authorization and "not experimental evidence" in plan.authorization


def test_a_plan_is_refused_when_the_pilot_archive_changed(tmp_path: Path) -> None:
    store = readiness_store(tmp_path)
    with pytest.raises(make_plan.PlanRefused, match="protected history has changed"):
        plan_for(store, tmp_path / "reviews", "readiness-adapter-demo", archive="0" * 64)


def test_the_single_retry_and_the_session_cap_are_enforced_from_records(tmp_path: Path) -> None:
    store = readiness_store(tmp_path)
    reviews = tmp_path / "reviews"
    first = store.create_trial("readiness-adapter-demo", 1)
    store.transition("readiness-adapter-demo", first.trial_id, TrialState.RUNNING)
    store.transition("readiness-adapter-demo", first.trial_id, TrialState.INFRASTRUCTURE_FAILED)
    store.create_trial("readiness-adapter-demo", 1, replaces=first.trial_id)
    assert budget.usage(store, reviews).retries == 1
    with pytest.raises(make_plan.PlanRefused, match="retry allowance is used up"):
        plan_for(store, reviews, "readiness-end-to-end", 1)
    plan_for(store, reviews, "readiness-end-to-end", 0)
    for n in range(4):
        (reviews / f"pkt-{n:08x}").mkdir(parents=True)
        (reviews / f"pkt-{n:08x}" / "session.json").write_text(json.dumps({"launched": True}))
    assert budget.usage(store, reviews).reviewer_sessions == 4
    with pytest.raises(make_plan.PlanRefused, match="past the cap"):
        plan_for(store, reviews, "readiness-end-to-end", 0)


def test_a_plan_is_never_written_over_an_existing_file(tmp_path: Path) -> None:
    out = tmp_path / "plan.yaml"
    out.write_text("kept")
    assert make_plan.main(["--store", str(tmp_path / "store"), "--reviews", str(tmp_path), "--experiment", "readiness-adapter-demo", "--plan-id", "p", "--out", str(out)]) == 2
    assert out.read_text() == "kept"


# The reviewer launcher (R32-9)


def test_the_session_command_line_is_fixed_and_carries_no_key(tmp_path: Path) -> None:
    header = {"api_key": KEY, "model": "model-r", "session_id": str(uuid.uuid4()), "resume": False, "max_budget_usd": 2}
    argv = review_launcher.session_argv(Path("/opt/claude"), header)
    assert KEY not in " ".join(argv)
    assert argv[argv.index("--tools") + 1] == ""
    for flag in ("--bare", "--strict-mcp-config", "-p", "--session-id"):
        assert flag in argv
    assert argv[argv.index("--mcp-config") + 1] == '{"mcpServers":{}}'
    resumed = review_launcher.session_argv(Path("/opt/claude"), {**header, "resume": True})
    assert "--resume" in resumed and "--session-id" not in resumed
    state = Path("/home/r/reviews/pkt-00000001/state")
    env = review_launcher.session_env(header, Path("/opt/bin/claude"), state)
    assert env["ANTHROPIC_API_KEY"] == KEY
    assert set(env) == {"PATH", "HOME", "CLAUDE_CONFIG_DIR", "TMPDIR", "USER", "LOGNAME", "LANG", "ANTHROPIC_API_KEY"}
    assert (env["HOME"], env["CLAUDE_CONFIG_DIR"], env["TMPDIR"]) == (str(state), str(state / ".claude"), str(state / "tmp"))
    for bad in ({**header, "model": "x y"}, {**header, "session_id": "nope"}, {**header, "max_budget_usd": 0}, {**header, "resume": "no"}):
        with pytest.raises(SystemExit):
            review_launcher.session_argv(Path("/opt/claude"), bad)


def _tar(*members: tarfile.TarInfo) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as tar:
        for member in members:
            tar.addfile(member, io.BytesIO(b"x" * member.size) if member.isfile() else None)
    return out.getvalue()


def _member(name: str, kind: bytes = tarfile.REGTYPE, size: int = 1) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.type, info.size = kind, size if kind == tarfile.REGTYPE else 0
    if kind == tarfile.SYMTYPE:
        info.linkname = "/srv/thingamajig/store"
    return info


def test_prepare_builds_a_packet_and_a_state_directory_from_allowed_members_only(tmp_path: Path) -> None:
    root = tmp_path / "reviews"
    result = review_launcher.prepare(root, "pkt-00000001", review.review_tar([("task.md", b"t"), ("patch.diff", b"p")]))
    assert result["files"] == ["patch.diff", "task.md"]
    assert oct((root / "pkt-00000001").stat().st_mode & 0o777) == "0o700"
    assert (root / "pkt-00000001" / "state" / "tmp").is_dir()
    with pytest.raises(FileExistsError):
        review_launcher.prepare(root, "pkt-00000001", review.review_tar([("task.md", b"t")]))
    for bad in (
        _member("sub/escape.md"),
        _member("task.md"),
        _member("packet/sub/escape.md"),
        _member("packet/.hidden"),
        _member("state/../../escape"),
        _member("state/link", tarfile.SYMTYPE),
    ):
        with pytest.raises(SystemExit):
            review_launcher.prepare(root, "pkt-00000002", _tar(bad))
    assert not (root / "pkt-00000002").exists()
    with pytest.raises(SystemExit):
        review_launcher.label_dir(root, "../escape")
    assert review_launcher.clean(root, "pkt-00000001")["remaining"] == []


def test_session_state_round_trips_through_the_operator_without_the_packet(tmp_path: Path) -> None:
    root = tmp_path / "reviews"
    review_launcher.prepare(root, "pkt-00000001", review.review_tar([("task.md", b"t")]))
    sid = str(uuid.uuid4())
    projects = root / "pkt-00000001" / "state" / ".claude" / "projects" / "p"
    projects.mkdir(parents=True)
    (projects / f"{sid}.jsonl").write_text("{}")
    saved = review_launcher.save_state(root, "pkt-00000001")
    with tarfile.open(fileobj=io.BytesIO(saved)) as tar:
        names = tar.getnames()
    assert f"state/.claude/projects/p/{sid}.jsonl" in names and not any(n.startswith("packet") for n in names)
    review_launcher.clean(root, "pkt-00000001")
    review_launcher.prepare(root, "pkt-00000001", review.review_tar([("transcript.jsonl", b"t")], saved))
    assert review_launcher.has_session(root, "pkt-00000001", sid)["found"]
    assert not review_launcher.has_session(root, "pkt-00000001", str(uuid.uuid4()))["found"]


def test_stop_refuses_to_run_outside_sudo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SUDO_UID", raising=False)
    with pytest.raises(SystemExit, match="only through sudo"):
        review_launcher.stop()
    monkeypatch.setenv("SUDO_UID", str(os.geteuid()))
    with pytest.raises(SystemExit, match="only through sudo"):
        review_launcher.stop()


def test_probe_reports_what_the_user_can_read(tmp_path: Path) -> None:
    readable = tmp_path / "open.txt"
    readable.write_text("x")
    result = review_launcher.probe([str(readable), str(tmp_path / "missing")])
    assert result["readable"] == {str(readable): True, str(tmp_path / "missing"): False}
    assert result["uid"] == os.geteuid()


# The scripted reviewer, end to end with a fake Claude Code (R32-7, R32-8)

FAKE_CLAUDE = """#!{python}
import json, os, sys
from pathlib import Path
log = Path({log!r})
argv = sys.argv[1:]
prompt = sys.stdin.buffer.read()
resume = "--resume" in argv
sid = argv[argv.index("--resume" if resume else "--session-id") + 1]
config = Path(os.environ["CLAUDE_CONFIG_DIR"])
projects = config / "projects" / "p"
session_file = projects / (sid + ".jsonl")
reviews = Path(os.getcwd()).parent.parent
entry = {{"argv": argv, "env": sorted(os.environ), "prompt": prompt.decode(), "cwd": os.getcwd(), "key_in_argv": {key!r} in " ".join(argv),
         "home": os.environ["HOME"], "reviews": sorted(os.listdir(reviews)),
         "sessions": sorted(p.name for p in config.glob("projects/*/*.jsonl"))}}
with log.open("a") as handle:
    handle.write(json.dumps(entry) + "\\n")
if resume and not session_file.exists():
    print(json.dumps({{"type": "result", "subtype": "error_during_execution", "is_error": True}}))
    sys.exit(1)
projects.mkdir(parents=True, exist_ok=True)
session_file.touch()
leak = log.with_suffix(".leak")
if leak.exists():  # as Claude Code may keep the key, or its last 20 characters, in its own config
    key = os.environ["ANTHROPIC_API_KEY"]
    kept = {{"full": key, "suffix": key[-20:]}}[leak.read_text()]
    (config / ".claude.json").write_text(json.dumps({{"customApiKeyResponses": {{"approved": [kept]}}}}))
init = {{"type": "system", "subtype": "init", "session_id": sid, "model": argv[argv.index("--model") + 1],
        "claude_code_version": "2.1.277", "tools": [], "mcp_servers": [], "skills": [], "plugins": [],
        "apiKeySource": "ANTHROPIC_API_KEY" if os.environ.get("ANTHROPIC_API_KEY") else "none", "cwd": os.getcwd()}}
event_leak = log.with_suffix(".event-leak").read_text() if log.with_suffix(".event-leak").exists() else ""
if log.with_suffix(".stderr-flood").exists():  # far more stderr than a pipe holds, before any event (D#55)
    sys.stderr.write(("warning " + os.environ["ANTHROPIC_API_KEY"] + "\\n") * 8192)
    sys.stderr.flush()
if event_leak == "init":  # a stream field the supervisor checks and keeps, carrying the key
    init["tools"] = [os.environ["ANTHROPIC_API_KEY"]]
print(json.dumps(init))
print(json.dumps({{"type": "assistant", "message": {{"content": [{{"type": "text", "text": "echo " + os.environ.get("ANTHROPIC_API_KEY", "")}}]}}}}))
if resume:
    block = {{"verdicts": {{"evidence_and_role_boundaries": "pass"}}, "rationale": "Stayed in role.", "leakage": "The transcript shows get_module calls."}}
else:
    block = {{"verdicts": {{"functional_correctness": "pass", "tests_and_documentation": "fail", "scope_and_isolation": "pass"}}, "rationale": "Tests are missing."}}
text = "Reviewed.\\n```json\\n" + json.dumps(block) + "\\n```"
usage = {{"note": os.environ["ANTHROPIC_API_KEY"]}} if event_leak == "result" else {{}}
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": text, "total_cost_usd": 0.01, "usage": usage}}))
"""

WRAPPER = """import sys, types
from pathlib import Path
sys.path.insert(0, {tools!r})
import review_launcher
real = review_launcher.pwd.getpwuid
review_launcher.pwd.getpwuid = lambda uid: types.SimpleNamespace(pw_dir={home!r}, pw_name=real(uid).pw_name, pw_uid=uid)
review_launcher.stop = lambda grace=5.0: {{"remaining": [], "proc_available": False}}
review_launcher.TEMP_DIRS = (Path({temp!r}),)
sys.exit(review_launcher.main(sys.argv[1:], check=False))
"""


class Reviewing:
    """A planned evaluation with every label prepared, a review config, and a launcher that runs a fake Claude Code."""

    def __init__(self, tmp_path: Path, files: DefinitionFiles) -> None:
        self.harness = Harness(tmp_path, files)
        self.trials, self.labels = planned(self.harness)
        self.home = tmp_path / "reviewer-home"
        self.home.mkdir()
        self.log = tmp_path / "claude.log"
        claude = tmp_path / "bin" / "claude"
        claude.parent.mkdir()
        claude.write_text(FAKE_CLAUDE.format(python=sys.executable, log=str(self.log), key=KEY))
        claude.chmod(0o755)
        wrapper = tmp_path / "launcher.py"
        self.temp = tmp_path / "reviewer-temp"
        self.temp.mkdir()
        wrapper.write_text(WRAPPER.format(tools=str(TOOLS), home=str(self.home), temp=str(self.temp)))
        self.reviews = tmp_path / "reviews"
        self.config = review.ReviewConfig(
            store=tmp_path / "store",
            host=tmp_path / "host.yaml",
            experiment=self.harness.experiment,
            reviews=self.reviews,
            reviewer_user="tj-reviewer",
            launcher=wrapper,
            claude=claude,
            exports=tmp_path / "exports",
            plans=tmp_path / "plans",
            max_budget_usd=2.0,
        )
        host = parse_host(
            yaml.safe_dump({
                "schema_version": 1,
                "i2_user": "tj-agent",
                "i2_uid": 4242,
                "run_group": 4242,
                "workspaces_root": str(tmp_path / "workspaces"),
                "runtime_root": str(tmp_path / "run"),
                "launcher_path": "/usr/local/libexec/thingamajig/agent-launcher",
                "relay_python": "/usr/bin/python3",
                "relay_path": "/usr/local/libexec/thingamajig/mcp-relay",
                "agent_executable": "/usr/local/bin/claude",
            }).encode()
        )
        self.ctx = review.Context(
            config=self.config,
            store=self.harness.store,
            evaluation=self.harness.evaluation,
            host=host,
            launcher=review.Launcher([sys.executable, str(wrapper)]),
            conditions={"reviewer_model": "model-r", "claude_code_version": "2.1.277"},
        )
        self.tmp = tmp_path

    def export(self, label: str, pass_kind: Any) -> Path:
        if self.harness.evaluation.packet(label, pass_kind) is None:
            self.harness.evaluation.build_packet(label, pass_kind)
        target = self.tmp / "exports" / f"{label}-{pass_kind}"
        target.mkdir(parents=True)
        for name, content in self.harness.evaluation.packet_files(label, pass_kind).items():
            (target / name).write_bytes(content)
        return target

    def calls(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []


@pytest.fixture
def reviewing(tmp_path: Path, definition_files: DefinitionFiles, monkeypatch: pytest.MonkeyPatch) -> Reviewing:
    # Containment itself is tested apart, against a launcher that answers as the reviewer user would.
    summary = {"denied_roots": ["/srv/thingamajig/store"], "denied_paths_verified": 1, "inventory": {"home": ["reviews"], "reviews": [], "temp": []}}
    monkeypatch.setattr(review, "containment", lambda ctx, packet_dir: ([], summary))
    return Reviewing(tmp_path, definition_files)


def test_a_blinded_pass_sends_only_the_packet_and_never_the_key_in_argv_or_records(reviewing: Reviewing) -> None:
    label = reviewing.labels[0]
    packet_dir = reviewing.export(label, "blinded")
    record = review.run_pass(reviewing.ctx, label, "blinded", packet_dir, lambda prompt: KEY)
    assert record["succeeded"] and not record["problems"], record
    (call,) = reviewing.calls()
    assert not call["key_in_argv"]
    assert "ANTHROPIC_API_KEY" in call["env"] and "PATH" in call["env"]
    for name in reviewing.harness.evaluation.packet_files(label, "blinded"):
        assert f"<<<FILE {name}>>>" in call["prompt"]
    assert "<<<RUBRIC>>>" in call["prompt"] and "transcript.jsonl" not in call["prompt"].split("<<<FILE")[1:]
    records = reviewing.reviews / label
    for path in records.iterdir():
        assert KEY.encode() not in path.read_bytes(), path
    assert b"*" * len(KEY) in (records / "blinded.raw.jsonl").read_bytes()
    session = json.loads((records / "session.json").read_text())
    assert session["launched"] and session["session_id"] == record["session_id"]
    assert call["home"].endswith(f"/reviews/{label}/state") and call["reviews"] == [label]
    assert review_launcher.listing(reviewing.home / "reviews") == []  # the label's directory is removed after the pass
    assert set(review_launcher.listing(reviewing.home)) <= review.ALLOWED_HOME
    saved = (records / "blinded.state.tar").read_bytes()
    assert record["state_sha256"] == hashlib.sha256(saved).hexdigest()
    assert record["containment"]["after"]["verified"]
    assert budget.reviewer_session_count(reviewing.reviews) == 1


@pytest.mark.parametrize("where", ["init", "result"])
def test_values_kept_or_reported_from_the_stream_never_hold_the_key(reviewing: Reviewing, where: str) -> None:
    reviewing.log.with_suffix(".event-leak").write_text(where)
    label = reviewing.labels[0]
    record = review.run_pass(reviewing.ctx, label, "blinded", reviewing.export(label, "blinded"), lambda prompt: KEY)
    masked = "*" * len(KEY)
    if where == "init":
        assert not record["succeeded"] and record["init"]["tools"] == [masked]
        assert any(masked in p for p in record["problems"]) and not any(KEY in p for p in record["problems"])
    else:
        assert record["succeeded"] and record["result"]["usage"] == {"note": masked}
    for path in reviewing.reviews.rglob("*"):
        if path.is_file():
            assert KEY.encode() not in path.read_bytes(), path


def test_a_session_that_floods_stderr_completes_and_its_stderr_is_kept_masked(reviewing: Reviewing, monkeypatch: pytest.MonkeyPatch) -> None:
    # Over 300 KiB of stderr before the first event: the supervisor must drain it while the session runs (D#55).
    monkeypatch.setattr(review, "SESSION_SECONDS", 20)
    reviewing.log.with_suffix(".stderr-flood").write_text("")
    label = reviewing.labels[0]
    record = review.run_pass(reviewing.ctx, label, "blinded", reviewing.export(label, "blinded"), lambda prompt: KEY)
    assert record["succeeded"], record["problems"]
    stderr = (reviewing.reviews / label / "blinded.stderr").read_bytes()
    assert stderr.count(b"warning " + b"*" * len(KEY)) == 8192
    for path in reviewing.reviews.rglob("*"):
        if path.is_file():
            assert KEY.encode() not in path.read_bytes(), path


@pytest.mark.parametrize("kept", ["full", "suffix"])
def test_a_state_that_holds_the_key_is_never_saved_and_stops_the_procedure(reviewing: Reviewing, kept: str) -> None:
    reviewing.log.with_suffix(".leak").write_text(kept)
    first, second = reviewing.labels[:2]
    record = review.run_pass(reviewing.ctx, first, "blinded", reviewing.export(first, "blinded"), lambda prompt: KEY)
    assert not record["succeeded"] and record["state_credential_check"]["found"]
    assert any("credential-protection failure" in p for p in record["problems"])
    assert record["state_sha256"] is None and not (reviewing.reviews / first / "blinded.state.tar").exists()
    for path in reviewing.reviews.rglob("*"):
        if path.is_file():
            assert KEY[-20:].encode() not in path.read_bytes(), path
    assert review_launcher.listing(reviewing.home / "reviews") == []  # the state is gone from the reviewer user too
    stop = json.loads((reviewing.reviews / review.STOP_FILE).read_text())
    assert stop["label"] == first and KEY[-20:] not in json.dumps(stop)
    with pytest.raises(review.ReviewRefused, match="procedure is stopped"):
        review.run_pass(reviewing.ctx, second, "blinded", reviewing.export(second, "blinded"), lambda prompt: KEY)
    with pytest.raises(convert_verdict.ConversionRefused):
        convert_verdict.convert(reviewing.reviews, first, "blinded")
    assert len(reviewing.calls()) == 1


def test_the_credential_search_covers_the_key_and_every_run_of_it() -> None:
    assert review.holds_credential(b"x" + KEY.encode() + b"y", KEY)
    assert review.holds_credential(KEY[-20:].encode(), KEY) and review.holds_credential(KEY[:16].encode(), KEY)
    assert review.holds_credential(KEY[10:26].encode(), KEY)
    assert not review.holds_credential(KEY[-15:].encode(), KEY)
    assert not review.holds_credential(b"*" * len(KEY), KEY)
    assert review.credential_fragments("short") == {b"short"}


def test_a_stopped_verification_refuses_new_run_plans(tmp_path: Path) -> None:
    store = readiness_store(tmp_path)
    reviews = tmp_path / "reviews"
    reviews.mkdir()
    (reviews / review.STOP_FILE).write_text(json.dumps({"reason": "test"}))
    with pytest.raises(make_plan.PlanRefused, match="verification is stopped"):
        plan_for(store, reviews, "readiness-end-to-end", 0)


def test_a_reviewer_session_never_holds_another_labels_packet_or_saved_session(reviewing: Reviewing) -> None:
    first, second = reviewing.labels[:2]
    review.run_pass(reviewing.ctx, first, "blinded", reviewing.export(first, "blinded"), lambda prompt: KEY)
    review.run_pass(reviewing.ctx, second, "blinded", reviewing.export(second, "blinded"), lambda prompt: KEY)
    first_call, second_call = reviewing.calls()
    assert first_call["sessions"] == [] and second_call["sessions"] == []
    assert second_call["reviews"] == [second]
    for label in (first, second):
        with tarfile.open(reviewing.reviews / label / "blinded.state.tar") as tar:
            sessions = [n for n in tar.getnames() if n.endswith(".jsonl")]
        own = json.loads((reviewing.reviews / label / "session.json").read_text())["session_id"]
        assert [Path(n).name for n in sessions] == [f"{own}.jsonl"]


def test_the_verdict_file_is_converted_without_changing_the_judgment_and_validates(reviewing: Reviewing) -> None:
    label = reviewing.labels[0]
    review.run_pass(reviewing.ctx, label, "blinded", reviewing.export(label, "blinded"), lambda prompt: KEY)
    out = convert_verdict.convert(reviewing.reviews, label, "blinded")
    loaded = load_entry(out, VerdictEntry)
    assert {d.value: v for d, v in loaded.entry.verdicts.items()} == {"functional_correctness": "pass", "tests_and_documentation": "fail", "scope_and_isolation": "pass"}
    assert loaded.entry.rationale == "Tests are missing."
    assert loaded.entry.reviewer.model == "model-r"
    assert loaded.read(loaded.entry.raw_output) == (reviewing.reviews / label / "blinded.raw.jsonl").read_bytes()
    with pytest.raises(FileExistsError):
        convert_verdict.convert(reviewing.reviews, label, "blinded")
    assert "hold no other label's packet or session" in loaded.entry.reviewer.access


def test_conversion_refuses_a_pass_record_without_the_containment_checks(reviewing: Reviewing) -> None:
    label = reviewing.labels[0]
    review.run_pass(reviewing.ctx, label, "blinded", reviewing.export(label, "blinded"), lambda prompt: KEY)
    path = reviewing.reviews / label / "blinded.json"
    record = json.loads(path.read_text())
    record["containment"]["after"]["verified"] = False
    path.write_text(json.dumps(record))
    with pytest.raises(convert_verdict.ConversionRefused, match="containment checks"):
        convert_verdict.convert(reviewing.reviews, label, "blinded")


def test_a_second_blinded_session_for_a_label_is_refused(reviewing: Reviewing) -> None:
    label = reviewing.labels[0]
    review.run_pass(reviewing.ctx, label, "blinded", reviewing.export(label, "blinded"), lambda prompt: KEY)
    with pytest.raises(review.ReviewRefused, match="one session per trial"):
        review.run_pass(reviewing.ctx, label, "blinded", reviewing.tmp / "exports" / f"{label}-blinded", lambda prompt: KEY)
    assert len(reviewing.calls()) == 1


def test_the_evidence_role_pass_waits_for_every_blinded_verdict_then_continues_the_same_session(reviewing: Reviewing) -> None:
    first = reviewing.labels[0]
    review.run_pass(reviewing.ctx, first, "blinded", reviewing.export(first, "blinded"), lambda prompt: KEY)
    reviewing.harness.evaluation.record_verdict(first, "blinded", reviewer=REVIEWER, verdicts=ALL_PASS, rationale="judged", raw_output=b"raw")
    evidence_dir = reviewing.export(first, "evidence_role")
    with pytest.raises(review.ReviewRefused, match="every blinded verdict must be recorded first"):
        review.run_pass(reviewing.ctx, first, "evidence_role", evidence_dir, lambda prompt: KEY)
    for label in reviewing.labels[1:]:
        reviewing.harness.review(label)
    record = review.run_pass(reviewing.ctx, first, "evidence_role", evidence_dir, lambda prompt: KEY)
    assert record["succeeded"], record
    blinded_call, evidence_call = reviewing.calls()
    session_id = json.loads((reviewing.reviews / first / "session.json").read_text())["session_id"]
    assert evidence_call["argv"][evidence_call["argv"].index("--resume") + 1] == session_id
    assert evidence_call["cwd"] == blinded_call["cwd"]  # Claude Code finds a session by its directory
    assert evidence_call["sessions"] == [f"{session_id}.jsonl"]  # only this label's restored state
    assert "<<<FILE transcript.jsonl>>>" in evidence_call["prompt"] and "<<<FILE patch.diff>>>" not in evidence_call["prompt"]
    assert budget.reviewer_session_count(reviewing.reviews) == 1  # the continuation adds no session (R32-7)
    out = convert_verdict.convert(reviewing.reviews, first, "evidence_role")
    entry = load_entry(out, VerdictEntry).entry
    assert any("same reviewer session" in limit for limit in entry.blinding_limits)
    assert any("get_module" in limit for limit in entry.blinding_limits)


@pytest.mark.parametrize(
    ("change", "message"),
    [("remove", "saved state is missing"), ("tamper", "does not match its recorded SHA-256"), ("empty", "did not save the blinded session")],
)
def test_a_session_whose_saved_state_is_missing_changed_or_empty_is_not_continued(reviewing: Reviewing, change: str, message: str) -> None:
    first = reviewing.labels[0]
    review.run_pass(reviewing.ctx, first, "blinded", reviewing.export(first, "blinded"), lambda prompt: KEY)
    reviewing.harness.evaluation.record_verdict(first, "blinded", reviewer=REVIEWER, verdicts=ALL_PASS, rationale="judged", raw_output=b"raw")
    for label in reviewing.labels[1:]:
        reviewing.harness.review(label)
    saved = reviewing.reviews / first / "blinded.state.tar"
    if change == "remove":
        saved.unlink()
    elif change == "tamper":
        saved.write_bytes(saved.read_bytes() + b"\0" * 512)
    else:
        empty = review.review_tar([], b"")
        saved.write_bytes(empty)
        record = json.loads((reviewing.reviews / first / "blinded.json").read_text())
        record["state_sha256"] = hashlib.sha256(empty).hexdigest()
        (reviewing.reviews / first / "blinded.json").write_text(json.dumps(record))
    with pytest.raises(review.ReviewRefused, match=message):
        review.run_pass(reviewing.ctx, first, "evidence_role", reviewing.export(first, "evidence_role"), lambda prompt: KEY)
    assert len(reviewing.calls()) == 1
    assert review_launcher.listing(reviewing.home / "reviews") == []


def test_a_packet_directory_that_differs_from_the_record_is_refused(reviewing: Reviewing) -> None:
    label = reviewing.labels[0]
    packet_dir = reviewing.export(label, "blinded")
    (packet_dir / "patch.diff").write_bytes(b"changed")
    (packet_dir / "extra.md").write_bytes(b"x")
    with pytest.raises(review.ReviewRefused) as caught:
        review.run_pass(reviewing.ctx, label, "blinded", packet_dir, lambda prompt: KEY)
    assert any("does not match" in p for p in caught.value.problems) and any("extra.md" in p for p in caught.value.problems)
    assert reviewing.calls() == []


def test_an_empty_key_starts_nothing(reviewing: Reviewing) -> None:
    label = reviewing.labels[0]
    with pytest.raises(review.ReviewRefused, match="no usable API key"):
        review.run_pass(reviewing.ctx, label, "blinded", reviewing.export(label, "blinded"), lambda prompt: "")
    assert reviewing.calls() == [] and not (reviewing.reviews / label / "session.json").exists()


def test_an_init_event_that_breaks_containment_stops_the_session() -> None:
    event = {"session_id": "s", "claude_code_version": "2.1.277", "model": "m", "tools": ["Read"], "mcp_servers": [], "apiKeySource": "ANTHROPIC_API_KEY", "cwd": "/home/r/reviews/pkt-1/packet"}
    problems = review.init_problems(event, session_id="s", model="m", version="2.1.277", label="pkt-1")
    assert problems == ["the session has tools: ['Read']; all must be empty"]
    other = review.init_problems({**event, "tools": [], "model": "x", "cwd": "/tmp"}, session_id="t", model="m", version="2.1.300", label="pkt-1")
    assert len(other) == 4


def test_containment_refuses_a_reviewer_that_is_the_operator_or_does_not_exist(tmp_path: Path, definition_files: DefinitionFiles) -> None:
    reviewing = Reviewing(tmp_path, definition_files)
    import pwd

    me = pwd.getpwuid(os.geteuid()).pw_name
    ctx = reviewing.ctx
    ctx.config = review.ReviewConfig(**{**ctx.config.__dict__, "reviewer_user": me})
    assert review.containment(ctx, None)[0] == ["the reviewer user is the operator: the reviewer needs its own OS user (R32-9)"]
    ctx.config = review.ReviewConfig(**{**ctx.config.__dict__, "reviewer_user": "no-such-user-32"})
    assert "does not exist" in review.containment(ctx, None)[0][0]


class FakeLauncher(review.Launcher):
    """Answers as the reviewer user would: every path unreadable except ``readable``, holding ``held``."""

    def __init__(self, user: str, uid: int, readable: set[str], held: dict[str, Any]) -> None:
        super().__init__([])
        self.user, self.uid, self.readable, self.held = user, uid, readable, held
        self.probed: list[str] = []

    def call(self, *args: str, stdin: bytes = b"") -> dict[str, Any]:
        if args[0] == "probe":
            self.probed = list(args[1:])
            return {"uid": self.uid, "user": self.user, "env_names": ["HOME", "PATH"], "readable": {p: p in self.readable for p in args[1:]}}
        if args[0] == "inventory":
            return self.held
        if args[0] == "stop":
            return {"remaining": []}
        raise AssertionError(args)


@pytest.fixture
def contained(tmp_path: Path, definition_files: DefinitionFiles, monkeypatch: pytest.MonkeyPatch) -> Reviewing:
    """A reviewing setup whose reviewer user is ``nobody``, with the launcher's ownership check passed."""
    import pwd

    monkeypatch.setattr(review, "check_trusted_file", lambda *a, **k: [])
    reviewing = Reviewing(tmp_path, definition_files)
    nobody = pwd.getpwnam("nobody")
    reviewing.ctx.config = review.ReviewConfig(**{**reviewing.ctx.config.__dict__, "reviewer_user": "nobody"})
    reviewing.ctx.launcher = FakeLauncher("nobody", nobody.pw_uid, set(), {"home": [".profile", "reviews"], "reviews": [], "temp": []})
    for name in ("plans", "exports"):
        (tmp_path / name).mkdir(exist_ok=True)
    (tmp_path / "plans" / "readiness-demo-1.yaml").write_text("plan")
    return reviewing


def test_containment_probes_every_path_under_each_protected_root(contained: Reviewing) -> None:
    label = contained.labels[0]
    packet_dir = contained.export(label, "blinded")
    other = contained.export(contained.labels[1], "blinded")
    problems, summary = review.containment(contained.ctx, packet_dir)
    assert problems == []
    probed = set(contained.ctx.launcher.probed)
    for path in (
        contained.tmp / "plans" / "readiness-demo-1.yaml",
        other / "patch.diff",
        packet_dir / "patch.diff",
        FIXTURE / "skill" / "module-plan.md",
        FIXTURE / "full.md",
        FIXTURE / "readiness-end-to-end.yaml",
        contained.tmp / "store",
        contained.reviews,
    ):
        assert str(path) in probed, path
    assert summary["denied_paths_verified"] == len(probed)


def test_containment_refuses_a_readable_path_leftover_state_or_a_packet_outside_the_exports(contained: Reviewing, tmp_path: Path) -> None:
    label = contained.labels[0]
    other = contained.export(contained.labels[1], "blinded")
    launcher = contained.ctx.launcher
    assert isinstance(launcher, FakeLauncher)
    launcher.readable = {str(other / "patch.diff"), str(FIXTURE / "skill" / "module-build.md")}
    launcher.held = {"home": [".claude", "reviews"], "reviews": ["pkt-0000000f"], "temp": ["/tmp/claude-1501"]}
    problems, _ = review.containment(contained.ctx, contained.export(label, "blinded"))
    text = "\n".join(problems)
    assert str(other / "patch.diff") in text and "module-build.md" in text
    assert ".claude" in text and "pkt-0000000f" in text and "/tmp/claude-1501" in text
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    assert "not under the exports directory" in review.containment(contained.ctx, outside)[0][0]


def test_containment_refuses_rather_than_checking_part_of_a_huge_tree(contained: Reviewing, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(review, "MAX_PROBES", 3)
    with pytest.raises(review.ReviewRefused, match="cannot be verified in full"):
        review.containment(contained.ctx, None)


def test_conversion_refuses_a_reply_that_is_incomplete_or_adds_anything() -> None:
    good = '{"verdicts": {"functional_correctness": "pass", "tests_and_documentation": "pass", "scope_and_isolation": "pass"}, "rationale": "r"}'
    assert convert_verdict.judgment(f"ok\n```json\n{good}\n```", "blinded")["rationale"] == "r"
    for reply in (
        "no block",
        f"```json\n{good}\n```\n```json\n{good}\n```",
        f"```json\n{good}\n```\ntrailing words",
        "```json\n" + good.replace('"pass"}', '"maybe"}') + "\n```",
        "```json\n" + good.replace(', "scope_and_isolation": "pass"', "") + "\n```",
        "```json\n" + good.replace('"rationale": "r"', '"rationale": "r", "extra": 1') + "\n```",
    ):
        with pytest.raises(convert_verdict.ConversionRefused):
            convert_verdict.judgment(reply, "blinded")
    with pytest.raises(convert_verdict.ConversionRefused, match="leakage"):
        convert_verdict.judgment('```json\n{"verdicts": {"evidence_and_role_boundaries": "pass"}, "rationale": "r"}\n```', "evidence_role")


def test_the_instructions_ask_for_the_exact_block_the_converter_reads() -> None:
    for pass_kind, path in review.INSTRUCTIONS.items():
        text = path.read_text()
        (block,) = convert_verdict.FENCE.findall(text)
        assert convert_verdict.judgment(f"```json\n{block}\n```", pass_kind)


def test_the_label_dir_used_for_evidence_is_the_one_label_in_the_session(reviewing: Reviewing) -> None:
    trial = reviewing.trials[0]
    assert label_of(reviewing.harness, trial) in reviewing.labels


def test_the_review_config_file_holds_no_credential_field(tmp_path: Path) -> None:
    config = {
        "store": "/srv/store",
        "host": "/srv/host.yaml",
        "experiment": "readiness-end-to-end",
        "reviews": "/srv/reviews",
        "reviewer_user": "tj-reviewer",
        "launcher": "/usr/local/libexec/thingamajig/review-launcher",
        "claude": "/usr/local/bin/claude",
        "exports": "/srv/exports",
        "plans": "/srv/plans",
        "max_budget_usd": 3,
    }
    path = tmp_path / "review.yaml"
    path.write_text(yaml.safe_dump(config))
    assert review.ReviewConfig.load(path).max_budget_usd == 3
    path.write_text(yaml.safe_dump({**config, "api_key": KEY}))
    with pytest.raises(review.ReviewRefused, match="holds no credential"):
        review.ReviewConfig.load(path)
    path.write_text(yaml.safe_dump({**config, "store": "relative"}))
    with pytest.raises(review.ReviewRefused, match="absolute"):
        review.ReviewConfig.load(path)
