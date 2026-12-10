"""I-2 isolation: launching the agent as a dedicated low-privilege OS user, and verifying it (#29 D10; #41 R41-7).

I-2 is not a sandbox. It gives each trial a dedicated low-privilege identity, its own workspace and a clean
environment, which guard against accidents, not against adversarial code. The network is open for the model API,
the host is shared, and a process the agent starts can read the credential it runs with (R41-8). Provisioning
the user, the sudoers rule and the launcher is the operator's responsibility; the engine only verifies them and
refuses to start when it cannot (fail closed).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any, Protocol

__all__ = [
    "CREDENTIAL_NAME",
    "I2_LIMITS",
    "IsolationError",
    "Launcher",
    "ProbeReport",
    "ProcessTable",
    "PsProcessTable",
    "SudoLauncher",
    "check_probe",
    "check_trusted_file",
    "packaged_script",
]

CREDENTIAL_NAME = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH|^GH_|^GITHUB_|^AWS_|^ANTHROPIC_|^OPENAI_|^SSH_)", re.IGNORECASE)

I2_LIMITS = [
    "I-2 is not a sandbox: it guards against accidents, not against adversarial code (#29 D10).",
    "OS-user separation is not complete isolation: the host and its other users' readable files are shared (R41-7).",
    "The network is open, for the model API and anything else the agent reaches.",
    (
        "Any process the agent starts can read the API key it runs with; the key is dedicated and revocable to bound "
        "that exposure (R41-8)."
    ),
    "Stop confirmation covers processes of the I-2 user on this host only.",
]


class IsolationError(Exception):
    """Isolation could not be established or verified. Nothing may start."""


@dataclass(frozen=True)
class ProbeReport:
    """What the launcher, running as the I-2 user, reported about itself."""

    uid: int
    euid: int
    user: str
    groups: tuple[int, ...]
    env_names: tuple[str, ...]
    checks: dict[str, dict[str, bool]]

    @classmethod
    def parse(cls, data: dict[str, Any]) -> ProbeReport:
        try:
            return cls(
                uid=int(data["uid"]),
                euid=int(data["euid"]),
                user=str(data["user"]),
                groups=tuple(int(g) for g in data["groups"]),
                env_names=tuple(str(n) for n in data["env_names"]),
                checks={str(k): {str(a): bool(b) for a, b in v.items()} for k, v in data["checks"].items()},
            )
        except (KeyError, TypeError, ValueError, AttributeError) as err:
            raise IsolationError(f"unreadable probe report: {err}") from err


class Launcher(Protocol):
    """Runs the trusted launcher's modes as the I-2 user."""

    user: str

    def probe(self, paths: Sequence[Path]) -> ProbeReport: ...

    def prepare(self, workspace: Path, fixture: bytes) -> dict[str, Any]: ...

    def agent_argv(self, workspace: Path, executable: Path, args: Sequence[str]) -> list[str]: ...

    def export(self, workspace: Path) -> bytes:
        """The workspace's contents as a tar archive, read as the I-2 user."""
        ...

    def clean(self, workspace: Path) -> None: ...

    def kill_all(self) -> None: ...


class SudoLauncher:
    """The launcher reached through ``sudo -n -u <user> <launcher>``. ``-n`` makes sudo fail rather than prompt."""

    def __init__(self, user: str, launcher: Path, *, sudo: str = "/usr/bin/sudo", timeout: float = 60.0) -> None:
        self.user = user
        self.launcher = launcher
        self.sudo = sudo
        self.timeout = timeout

    def _argv(self, *args: str) -> list[str]:
        return [self.sudo, "-n", "-u", self.user, str(self.launcher), *args]

    def _call(self, *args: str, stdin: bytes = b"") -> dict[str, Any]:
        try:
            done = subprocess.run(self._argv(*args), input=stdin, capture_output=True, timeout=self.timeout, check=False, env=_minimal_env())
        except (OSError, subprocess.TimeoutExpired) as err:
            raise IsolationError(f"the launcher could not run as {self.user}: {err}") from err
        if done.returncode != 0:
            message = done.stderr.decode(errors="replace").strip().splitlines()
            raise IsolationError(f"the launcher failed as {self.user} ({done.returncode}): {message[-1] if message else 'no message'}")
        try:
            result = json.loads(done.stdout.decode().strip().splitlines()[-1])
        except (ValueError, IndexError) as err:
            raise IsolationError("the launcher returned no result") from err
        if not isinstance(result, dict):
            raise IsolationError("the launcher returned an unexpected result")
        return result

    def export(self, workspace: Path) -> bytes:
        try:
            done = subprocess.run(self._argv("export", str(workspace)), capture_output=True, timeout=self.timeout, check=False, env=_minimal_env())
        except (OSError, subprocess.TimeoutExpired) as err:
            raise IsolationError(f"the launcher could not export the workspace as {self.user}: {err}") from err
        if done.returncode != 0:
            message = done.stderr.decode(errors="replace").strip().splitlines()
            raise IsolationError(f"the workspace export failed as {self.user} ({done.returncode}): {message[-1] if message else 'no message'}")
        return done.stdout

    def probe(self, paths: Sequence[Path]) -> ProbeReport:
        return ProbeReport.parse(self._call("probe", stdin=json.dumps({"paths": [str(p) for p in paths]}).encode()))

    def prepare(self, workspace: Path, fixture: bytes) -> dict[str, Any]:
        return self._call("prepare", str(workspace), stdin=fixture)

    def agent_argv(self, workspace: Path, executable: Path, args: Sequence[str]) -> list[str]:
        return self._argv("run", str(workspace), str(executable), *args)

    def clean(self, workspace: Path) -> None:
        self._call("clean", str(workspace))

    def kill_all(self) -> None:
        try:
            subprocess.run(self._argv("kill"), capture_output=True, timeout=self.timeout, check=False, env=_minimal_env())
        except (OSError, subprocess.TimeoutExpired) as err:
            raise IsolationError(f"could not signal the I-2 user's processes: {err}") from err


def _minimal_env() -> dict[str, str]:
    """The environment sudo itself runs with: nothing of the operator's beyond a fixed path (R41-7)."""
    return {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C.UTF-8"}


def check_probe(
    report: ProbeReport,
    *,
    user: str,
    uid: int,
    denied: Sequence[Path],
    writable: Sequence[Path],
    write_denied: Sequence[Path] = (),
) -> list[str]:
    """Name every way the probe shows isolation is not established. Empty means verified."""
    problems: list[str] = []
    if report.user != user or report.uid != uid or report.euid != uid:
        problems.append(f"the launcher ran as {report.user} (uid {report.uid}, euid {report.euid}), not {user} (uid {uid})")
    if report.uid == 0 or report.euid == 0 or 0 in report.groups:
        problems.append("the I-2 identity has root privileges")
    if report.uid == os.geteuid():
        problems.append("the I-2 user is the operator's own account")
    leaked = sorted(n for n in report.env_names if CREDENTIAL_NAME.search(n))
    if leaked:
        problems.append(f"the I-2 environment carries credential-like variables: {', '.join(leaked)}")
    for path in denied:
        check = report.checks.get(str(path))
        # Existence is established from the operator's side: a path the I-2 user cannot even reach, behind a
        # directory it cannot search, exists and is denied. Only a path the operator cannot find is missing.
        if check is None:
            problems.append(f"the probe did not check protected path {path}")
        elif not os.path.lexists(path):
            problems.append(f"protected path is missing, so its protection cannot be verified: {path}")
        elif check["read"] or check["write"]:
            problems.append(f"the I-2 user can access protected path {path}")
    for path in writable:
        check = report.checks.get(str(path))
        if check is None or not (check["exists"] and check["read"] and check["write"]):
            problems.append(f"the I-2 user cannot use its workspace {path}")
    for path in write_denied:
        check = report.checks.get(str(path))
        if check is None:
            problems.append(f"the probe did not check {path}")
        elif check["exists"] and check["write"]:
            problems.append(f"the I-2 user can write to {path}")
    return problems


def check_trusted_file(
    path: Path, *, untrusted_uid: int, untrusted_gids: frozenset[int], expected_sha256: str | None = None
) -> list[str]:
    """A file the I-2 user runs must not be modifiable by it, along its whole path.

    Each component must not be owned by the I-2 user, writable by others, or writable by a group the I-2 user
    belongs to. A sticky directory, such as ``/tmp``, may be writable: no one can replace another user's entry.
    """
    problems: list[str] = []
    try:
        resolved = path.resolve(strict=True)
    except OSError as err:
        return [f"trusted file is missing: {path} ({err})"]
    for current in (resolved, *resolved.parents):
        info = current.stat()
        if stat.S_ISDIR(info.st_mode) and info.st_mode & stat.S_ISVTX:
            continue
        if info.st_uid == untrusted_uid:
            problems.append(f"{current} is owned by the I-2 user")
        if info.st_mode & stat.S_IWOTH:
            problems.append(f"{current} is writable by others")
        if info.st_mode & stat.S_IWGRP and info.st_gid in untrusted_gids:
            problems.append(f"{current} is writable by group {info.st_gid}, which the I-2 user belongs to")
    if expected_sha256 is not None and hashlib.sha256(resolved.read_bytes()).hexdigest() != expected_sha256:
        problems.append(f"{path} does not match the engine's packaged copy")
    return problems


def packaged_script(name: str) -> bytes:
    """The exact bytes of a standalone script this package ships: ``agent_launcher.py`` or ``mcp_relay.py``."""
    return resources.files("thingamajig").joinpath(name).read_bytes()


class ProcessTable(Protocol):
    def survivors(self, root_pid: int, uid: int | None) -> list[int]:
        """Processes that remain from a stopped agent: ``root_pid``'s descendants, and every process of ``uid``."""
        ...

    def of_user(self, uid: int) -> list[int]:
        """Every running process of ``uid``."""
        ...


class PsProcessTable:
    """Reads the process table with ``ps``. Works the same way on macOS and Linux."""

    def _rows(self) -> list[tuple[int, ...]]:
        done = subprocess.run(["ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "uid="], capture_output=True, timeout=30, check=False)
        if done.returncode != 0:
            raise IsolationError("could not read the process table")
        return [tuple(int(x) for x in line.split()) for line in done.stdout.decode().splitlines() if line.strip()]

    def of_user(self, uid: int) -> list[int]:
        return sorted(pid for pid, _, owner in self._rows() if owner == uid and pid != os.getpid())

    def survivors(self, root_pid: int, uid: int | None) -> list[int]:
        rows = self._rows()
        children: dict[int, list[int]] = {}
        for pid, ppid, _ in rows:
            children.setdefault(ppid, []).append(pid)
        found = {pid for pid, _, owner in rows if uid is not None and owner == uid}
        stack = [root_pid]
        while stack:
            for child in children.get(stack.pop(), []):
                if child not in found:
                    found.add(child)
                    stack.append(child)
        found.discard(os.getpid())
        alive = {pid for pid, _, _ in rows}
        if root_pid in alive:
            found.add(root_pid)
        return sorted(found & alive)


def host_platform() -> str:
    return f"{sys.platform} {os.uname().release}"
