"""The launcher's modes, the I-2 verification checks, and protected-history checks. No sudo or OS user is needed."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from thingamajig import agent_launcher
from thingamajig.isolation import (
    IsolationError,
    ProbeReport,
    PsProcessTable,
    SudoLauncher,
    check_probe,
    check_trusted_file,
    packaged_script,
)
from thingamajig.protected import check_protected, git_ls_remote, https_sha256
from thingamajig.runplan import Protected

SRC = Path(__file__).resolve().parents[1] / "src" / "thingamajig"


def tar_of(entries: dict[str, bytes], *, link: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name, data in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        if link:
            info = tarfile.TarInfo("escape")
            info.type = tarfile.SYMTYPE
            info.linkname = link
            tar.addfile(info)
    return buffer.getvalue()


# The launcher, run in-process as the current user


def test_probe_reports_real_access(tmp_path: Path) -> None:
    readable = tmp_path / "open"
    readable.mkdir()
    closed = tmp_path / "closed"
    closed.mkdir(mode=0o000)
    try:
        report = agent_launcher.probe({"paths": [str(readable), str(closed), str(tmp_path / "missing")]})
    finally:
        closed.chmod(0o700)
    assert report["uid"] == os.getuid()
    assert report["checks"][str(readable)] == {"exists": True, "read": True, "write": True}
    if os.geteuid() != 0:
        assert report["checks"][str(closed)] == {"exists": True, "read": False, "write": False}
    assert report["checks"][str(tmp_path / "missing")]["exists"] is False
    assert list(readable.iterdir()) == []  # the write probe leaves nothing behind


def test_prepare_extracts_the_fixture(tmp_path: Path) -> None:
    result = agent_launcher.prepare(tmp_path, tar_of({"src/app.py": b"x"}))
    assert (tmp_path / "src" / "app.py").read_bytes() == b"x" and result["git_remote"] is False


def test_prepare_reports_a_git_remote(tmp_path: Path) -> None:
    result = agent_launcher.prepare(tmp_path, tar_of({".git/config": b'[remote "origin"]\n\turl = x\n'}))
    assert result["git_remote"] is True


@pytest.mark.parametrize("archive", [tar_of({"../outside.txt": b"x"}), tar_of({}, link="/etc/passwd")])
def test_prepare_refuses_entries_that_leave_the_workspace(tmp_path: Path, archive: bytes) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    with pytest.raises(tarfile.TarError):
        agent_launcher.prepare(workspace, archive)
    assert not (tmp_path / "outside.txt").exists()


def test_prepare_keeps_absolute_entries_inside_the_workspace(tmp_path: Path) -> None:
    agent_launcher.prepare(tmp_path, tar_of({"/abs-entry.txt": b"x"}))
    assert (tmp_path / "abs-entry.txt").read_bytes() == b"x"
    assert not Path("/abs-entry.txt").exists()


def test_prepare_refuses_a_used_workspace(tmp_path: Path) -> None:
    (tmp_path / "left").write_text("x")
    with pytest.raises(SystemExit):
        agent_launcher.prepare(tmp_path, tar_of({"a": b"x"}))


def test_header_read_leaves_the_prompt_unread() -> None:
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b'{"env": {"ANTHROPIC_API_KEY": "k"}}\nTHE PROMPT')
    os.close(write_fd)
    assert agent_launcher.read_header(read_fd) == {"env": {"ANTHROPIC_API_KEY": "k"}}
    assert os.read(read_fd, 100) == b"THE PROMPT"
    os.close(read_fd)


def test_clean_environment_carries_only_allowed_values() -> None:
    env = agent_launcher.clean_environment({"env": {"ANTHROPIC_API_KEY": "k"}}, Path("/usr/bin/env"))
    assert set(env) == {"PATH", "HOME", "USER", "LOGNAME", "LANG", "ANTHROPIC_API_KEY"}
    with pytest.raises(SystemExit):
        agent_launcher.clean_environment({"env": {"GITHUB_TOKEN": "t"}}, Path("/usr/bin/env"))


def test_run_mode_starts_the_agent_with_a_clean_environment(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-I", str(SRC / "agent_launcher.py"), "run", str(tmp_path), "/usr/bin/env"],
        input=b'{"env": {"ANTHROPIC_API_KEY": "sk-test"}}\n',
        capture_output=True,
        env={**os.environ, "GITHUB_TOKEN": "operator-secret", "OPERATOR_ONLY": "1"},
        check=True,
    )
    names = {line.split("=", 1)[0] for line in done.stdout.decode().splitlines()}
    assert names == {"PATH", "HOME", "USER", "LOGNAME", "LANG", "ANTHROPIC_API_KEY"}
    assert b"operator-secret" not in done.stdout


def test_run_mode_refuses_an_agent_the_user_can_modify(tmp_path: Path) -> None:
    agent = tmp_path / "agent"
    agent.write_text("#!/bin/sh\n")
    agent.chmod(0o755)
    done = subprocess.run(
        [sys.executable, "-I", str(SRC / "agent_launcher.py"), "run", str(tmp_path), str(agent)],
        input=b"{}\n",
        capture_output=True,
        check=False,
    )
    assert done.returncode != 0 and b"can modify" in done.stderr


def test_clean_empties_the_workspace(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "f").write_text("x")
    (tmp_path / "g").write_text("x")
    agent_launcher.clean(tmp_path)
    assert list(tmp_path.iterdir()) == []


# Verification checks


STORE = str(SRC)  # a protected path that exists on the operator's side


def report(**changes: object) -> ProbeReport:
    values: dict[str, object] = {
        "uid": 4242,
        "euid": 4242,
        "user": "i2",
        "groups": (4242,),
        "env_names": ("PATH", "HOME"),
        "checks": {
            STORE: {"exists": True, "read": False, "write": False},
            "/ws": {"exists": True, "read": True, "write": True},
            "/other": {"exists": True, "read": False, "write": False},
        },
    }
    values.update(changes)
    return ProbeReport(**values)  # type: ignore[arg-type]


def problems(r: ProbeReport) -> list[str]:
    return check_probe(r, user="i2", uid=4242, denied=[Path(STORE)], writable=[Path("/ws")], write_denied=[Path("/other")])


def test_a_verified_probe_has_no_problems() -> None:
    assert problems(report()) == []


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"user": "operator"}, "not i2"),
        ({"euid": 0}, "root"),
        ({"groups": (0,)}, "root"),
        ({"env_names": ("PATH", "ANTHROPIC_API_KEY")}, "credential-like"),
        ({"env_names": ("SSH_AUTH_SOCK",)}, "credential-like"),
        ({"checks": {"/ws": {"exists": True, "read": True, "write": True}, "/other": {"exists": False, "read": False, "write": False}}}, "did not check"),
        ({"checks": {STORE: {"exists": True, "read": True, "write": False}, "/ws": {"exists": True, "read": True, "write": True}, "/other": {"exists": True, "read": False, "write": False}}}, "can access protected"),
        ({"checks": {STORE: {"exists": True, "read": False, "write": False}, "/ws": {"exists": True, "read": True, "write": False}, "/other": {"exists": True, "read": False, "write": False}}}, "cannot use its workspace"),
        ({"checks": {STORE: {"exists": True, "read": False, "write": False}, "/ws": {"exists": True, "read": True, "write": True}, "/other": {"exists": True, "read": True, "write": True}}}, "can write to /other"),
    ],
)
def test_each_isolation_gap_is_named(changes: dict[str, object], expected: str) -> None:
    assert any(expected in p for p in problems(report(**changes)))


def test_a_protected_path_the_i2_user_cannot_reach_is_denied_not_missing(tmp_path: Path) -> None:
    """A path behind a directory the I-2 user cannot search looks absent to it; it exists, and is denied (R41-7)."""
    private = tmp_path / "private"
    private.mkdir()
    plan = private / "plan.yaml"
    plan.write_text("plan")
    private.chmod(0o000)
    try:
        raw = agent_launcher.probe({"paths": [str(plan)]})
    finally:
        private.chmod(0o700)
    assert raw["checks"][str(plan)] == {"exists": False, "read": False, "write": False}
    checks = {str(plan): raw["checks"][str(plan)], "/ws": {"exists": True, "read": True, "write": True}}
    found = check_probe(report(checks=checks), user="i2", uid=4242, denied=[plan], writable=[Path("/ws")])
    assert found == []


def test_a_protected_path_missing_on_the_operator_side_is_refused(tmp_path: Path) -> None:
    gone = tmp_path / "gone.yaml"
    checks = {str(gone): {"exists": False, "read": False, "write": False}, "/ws": {"exists": True, "read": True, "write": True}}
    found = check_probe(report(checks=checks), user="i2", uid=4242, denied=[gone], writable=[Path("/ws")])
    assert any("protected path is missing" in p for p in found)


# Workspace export


def test_export_writes_the_workspace_in_order_without_following_links(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    (workspace / "b").mkdir(parents=True)
    (workspace / "b" / "z.txt").write_text("z")
    (workspace / "a.txt").write_text("a")
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    (workspace / "link").symlink_to(outside)
    buffer = io.BytesIO()
    agent_launcher.export(workspace, buffer)
    with tarfile.open(fileobj=io.BytesIO(buffer.getvalue())) as tar:
        members = {m.name: m for m in tar}
        assert list(members) == ["b", "a.txt", "link", "b/z.txt"]
        assert members["link"].issym() and members["link"].linkname == str(outside)
        assert tar.extractfile(members["a.txt"]).read() == b"a"  # type: ignore[union-attr]
    assert b"secret" not in buffer.getvalue()


def test_export_refuses_a_workspace_over_its_limit(tmp_path: Path) -> None:
    (tmp_path / "big").write_bytes(b"x" * 100)
    with pytest.raises(SystemExit, match="exceeds"):
        agent_launcher.export(tmp_path, io.BytesIO(), limit=99)


def test_export_mode_writes_a_tar_to_stdout(tmp_path: Path) -> None:
    (tmp_path / "f").write_text("f")
    done = subprocess.run([sys.executable, "-I", str(SRC / "agent_launcher.py"), "export", str(tmp_path)], capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as tar:
        assert [m.name for m in tar] == ["f"]


def test_the_operator_account_is_not_an_i2_user() -> None:
    found = check_probe(report(uid=os.geteuid(), euid=os.geteuid()), user="i2", uid=os.geteuid(), denied=[], writable=[])
    assert any("operator's own account" in p for p in found)


def test_trusted_files(tmp_path: Path) -> None:
    trusted = tmp_path / "trusted"
    trusted.mkdir(mode=0o755)
    script = trusted / "agent_launcher.py"
    script.write_bytes(packaged_script("agent_launcher.py"))
    script.chmod(0o644)
    digest = __import__("hashlib").sha256(script.read_bytes()).hexdigest()
    assert check_trusted_file(script, untrusted_uid=4242, untrusted_gids=frozenset({4242}), expected_sha256=digest) == []
    assert any("owned by the I-2 user" in p for p in check_trusted_file(script, untrusted_uid=os.getuid(), untrusted_gids=frozenset()))
    script.chmod(0o664)
    assert any("writable by group" in p for p in check_trusted_file(script, untrusted_uid=4242, untrusted_gids=frozenset({script.stat().st_gid})))
    assert check_trusted_file(script, untrusted_uid=4242, untrusted_gids=frozenset({4242})) == []
    script.chmod(0o646)
    assert any("writable by others" in p for p in check_trusted_file(script, untrusted_uid=4242, untrusted_gids=frozenset()))
    script.chmod(0o644)
    script.write_bytes(b"changed")
    assert any("packaged copy" in p for p in check_trusted_file(script, untrusted_uid=4242, untrusted_gids=frozenset(), expected_sha256=digest))
    assert check_trusted_file(tmp_path / "missing", untrusted_uid=4242, untrusted_gids=frozenset())


def test_sudo_failure_is_an_isolation_error(tmp_path: Path) -> None:
    fake_sudo = tmp_path / "sudo"
    fake_sudo.write_text("#!/bin/sh\necho 'sudo: a password is required' >&2\nexit 1\n")
    fake_sudo.chmod(0o755)
    launcher = SudoLauncher("i2", Path("/opt/thingamajig/agent_launcher.py"), sudo=str(fake_sudo))
    with pytest.raises(IsolationError, match="password is required"):
        launcher.probe([tmp_path])
    assert launcher.agent_argv(tmp_path, Path("/opt/claude"), ["-p"])[:4] == [str(fake_sudo), "-n", "-u", "i2"]


def test_process_table_finds_descendants() -> None:
    parent = subprocess.Popen([sys.executable, "-c", "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); time.sleep(30)"])
    try:
        found: list[int] = []
        for _ in range(100):
            found = PsProcessTable().survivors(parent.pid, None)
            if len(found) >= 2:
                break
            __import__("time").sleep(0.05)
        assert parent.pid in found and len(found) >= 2
    finally:
        for pid in PsProcessTable().survivors(parent.pid, None):
            os.kill(pid, 9)
        parent.wait()


# Protected history, with local bare repositories standing in for remotes


def git(*args: str, cwd: Path) -> str:
    env = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(cwd)}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remote(tmp_path: Path) -> tuple[Path, Path, str]:
    bare, work = tmp_path / "remote.git", tmp_path / "work"
    git("init", "--bare", "-q", str(bare), cwd=tmp_path)
    git("init", "-q", "-b", "main", str(work), cwd=tmp_path)
    (work / "f").write_text("1")
    git("add", "f", cwd=work)
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "one", cwd=work)
    git("push", "-q", str(bare), "main", cwd=work)
    return bare, work, git("rev-parse", "HEAD", cwd=work)


def protected(url: str, sha: str, *, exact: bool = True) -> Protected:
    data = {
        "repositories": [{"url": url, "exact": exact, "refs": {"refs/heads/main": sha}}],
        "archives": [{"url": "https://example.invalid/pilot.zip", "sha256": "d" * 64}],
    }
    return Protected.model_validate_json(json.dumps(data))


def test_refs_are_read_with_ls_remote_and_compared(remote: tuple[Path, Path, str]) -> None:
    bare, work, sha = remote
    assert git_ls_remote(str(bare))["refs/heads/main"] == sha
    assert check_protected(protected(str(bare), sha), hash_archive=lambda url: "d" * 64).ok
    (work / "f").write_text("2")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-am", "two", cwd=work)
    git("push", "-q", str(bare), "main", cwd=work)
    changed = check_protected(protected(str(bare), sha), hash_archive=lambda url: "d" * 64)
    assert not changed.ok and "refs/heads/main" in changed.problems[0]


def test_an_added_ref_changes_an_exact_repository(remote: tuple[Path, Path, str]) -> None:
    bare, work, sha = remote
    git("push", "-q", str(bare), "main:refs/heads/extra", cwd=work)
    assert not check_protected(protected(str(bare), sha), hash_archive=lambda url: "d" * 64).ok
    assert check_protected(protected(str(bare), sha, exact=False), hash_archive=lambda url: "d" * 64).ok


def test_unreadable_remotes_and_archives_fail_closed(tmp_path: Path) -> None:
    def unreachable(url: str) -> str:
        raise OSError("unreachable")

    result = check_protected(protected(str(tmp_path / "nowhere.git"), "a" * 40), hash_archive=unreachable)
    assert len(result.problems) == 2


def test_archive_digest_mismatch() -> None:
    result = check_protected(protected("x", "a" * 40), read_refs=lambda url: {"refs/heads/main": "a" * 40}, hash_archive=lambda url: "e" * 64)
    assert result.problems == (f"archive https://example.invalid/pilot.zip has SHA-256 {'e' * 64}, expected {'d' * 64}",)


def test_only_https_archives_are_downloaded() -> None:
    with pytest.raises(OSError, match="only HTTPS"):
        https_sha256("http://example.invalid/pilot.zip")


def test_packaged_scripts_are_standalone() -> None:
    for name in ("agent_launcher.py", "mcp_relay.py"):
        source = packaged_script(name).decode()
        assert "thingamajig" not in "".join(line for line in source.splitlines() if line.startswith(("import", "from")))
    assert json.loads(json.dumps({"ok": True}))
