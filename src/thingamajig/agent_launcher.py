#!/usr/bin/env python3
"""Trusted launcher, run as the I-2 user through ``sudo -n -u`` (#41 R41-7, R41-8).

The operator installs this standalone, standard-library script where the I-2 user cannot modify it, and grants
the runner's operator account a sudoers rule to run only this script, non-interactively, as the I-2 user. It is
not a sandbox: it gives the agent a dedicated low-privilege identity, a workspace and a clean environment.

Modes, each run as the I-2 user::

    probe                                   report identity and filesystem access for paths given on stdin
    prepare <workspace>                     extract the baseline fixture (tar bytes on stdin) into the workspace
    run <workspace> <executable> [args...]  start the agent with a clean environment (header line on stdin)
    export <workspace>                      write the workspace's contents to stdout as a tar archive
    clean <workspace>                       remove the workspace's contents
    kill                                    send SIGKILL to every process of the I-2 user

``run`` reads one JSON header line from stdin, byte by byte, so nothing after it is consumed: the rest of stdin
is the agent's prompt. The header carries the environment values the agent needs, such as its API key. They are
never placed on a command line, and only the names in ``ALLOWED_ENV`` are accepted.
"""

from __future__ import annotations

import io
import json
import os
import pwd
import shutil
import signal
import sys
import tarfile
from pathlib import Path
from typing import Any

ALLOWED_ENV = frozenset({"ANTHROPIC_API_KEY"})
SAFE_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
MAX_HEADER_BYTES = 64 * 1024
MAX_EXPORT_BYTES = 1024 * 1024 * 1024  # a workspace larger than this is retained, not captured


def _check_read(path: Path) -> bool:
    try:
        if path.is_dir():
            os.listdir(path)
        else:
            with open(path, "rb") as handle:
                handle.read(1)
        return True
    except OSError:
        return False


def _check_write(path: Path) -> bool:
    target = path / f".i2-probe-{os.getpid()}" if path.is_dir() else path
    try:
        if path.is_dir():
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
            os.unlink(target)
        else:
            fd = os.open(target, os.O_WRONLY | os.O_APPEND)
            os.close(fd)
        return True
    except OSError:
        return False


def probe(request: dict[str, Any]) -> dict[str, Any]:
    """Report who this process is and what it can actually read and write. Checks open files; never trusts mode bits."""
    entry = pwd.getpwuid(os.geteuid())
    checks: dict[str, dict[str, bool]] = {}
    for raw in request.get("paths", []):
        path = Path(raw)
        exists = os.path.lexists(path)
        checks[raw] = {
            "exists": exists,
            "read": exists and _check_read(path),
            "write": exists and _check_write(path),
        }
    return {
        "uid": os.getuid(),
        "euid": os.geteuid(),
        "gid": os.getgid(),
        "groups": sorted(os.getgroups()),
        "user": entry.pw_name,
        "home": entry.pw_dir,
        "env_names": sorted(os.environ),
        "checks": checks,
    }


def prepare(workspace: Path, archive: bytes) -> dict[str, Any]:
    """Extract the fixture into an empty workspace, refusing links and paths that leave it."""
    if any(workspace.iterdir()):
        raise SystemExit(f"workspace is not empty: {workspace}")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:*") as tar:
        tar.extractall(workspace, filter="data")
    git_config = workspace / ".git" / "config"
    has_remote = git_config.is_file() and "[remote" in git_config.read_text(errors="replace")
    return {"files": sum(1 for _ in workspace.rglob("*")), "git_remote": has_remote}


def read_header(fd: int = 0) -> dict[str, Any]:
    """Read one line from ``fd`` without buffering past it."""
    data = bytearray()
    while True:
        byte = os.read(fd, 1)
        if not byte or byte == b"\n":
            break
        data += byte
        if len(data) > MAX_HEADER_BYTES:
            raise SystemExit("launch header too long")
    header = json.loads(data or b"{}")
    if not isinstance(header, dict):
        raise SystemExit("launch header must be a JSON object")
    return header


def clean_environment(header: dict[str, Any], executable: Path) -> dict[str, str]:
    """A fresh environment: nothing inherited, plus only the allowed values from the header."""
    entry = pwd.getpwuid(os.geteuid())
    supplied = header.get("env", {})
    if not isinstance(supplied, dict) or not set(supplied) <= ALLOWED_ENV or not all(isinstance(v, str) for v in supplied.values()):
        raise SystemExit(f"launch header env may name only {sorted(ALLOWED_ENV)}")
    return {
        "PATH": f"{executable.parent}:{SAFE_PATH}",
        "HOME": entry.pw_dir,
        "USER": entry.pw_name,
        "LOGNAME": entry.pw_name,
        "LANG": "C.UTF-8",
        **supplied,
    }


def check_executable(executable: Path) -> None:
    """The agent executable must be absolute and not modifiable by this (I-2) user."""
    if not executable.is_absolute():
        raise SystemExit("the agent executable must be an absolute path")
    resolved = executable.resolve()
    for path in (resolved, *resolved.parents):
        if os.access(path, os.W_OK):
            raise SystemExit(f"refusing an agent executable the I-2 user can modify: {path}")


def run(workspace: Path, executable: Path, args: list[str]) -> None:
    header = read_header()
    check_executable(executable)
    env = clean_environment(header, executable)
    os.chdir(workspace)
    os.execve(str(executable), [str(executable), *args], env)


def export(workspace: Path, out: Any, limit: int = MAX_EXPORT_BYTES) -> None:
    """Write the workspace's files to ``out`` as a tar archive, in a fixed order, never following links.

    Run after the agent's stop is confirmed, so the contents no longer change. A workspace whose files exceed
    ``limit`` bytes is refused, so the runner retains it instead of capturing it.
    """
    total = 0
    with tarfile.open(fileobj=out, mode="w|", format=tarfile.PAX_FORMAT) as tar:
        for root, dirs, files in os.walk(workspace, followlinks=False):
            dirs.sort()
            for name in [*dirs, *sorted(files)]:
                path = Path(root) / name
                info = tar.gettarinfo(str(path), arcname=str(path.relative_to(workspace)))
                total += info.size if info.isfile() else 0
                if total > limit:
                    raise SystemExit(f"workspace output exceeds {limit} bytes")
                if info.isfile():
                    with path.open("rb") as handle:
                        tar.addfile(info, handle)
                else:
                    tar.addfile(info)


def clean(workspace: Path) -> dict[str, Any]:
    for child in workspace.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    return {"cleaned": str(workspace)}


def kill_all() -> dict[str, Any]:
    sys.stdout.write(json.dumps({"killed": True}) + "\n")
    sys.stdout.flush()
    os.kill(-1, signal.SIGKILL)
    return {"killed": True}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        sys.stderr.write(__doc__ or "")
        return 2
    mode, rest = argv[1], argv[2:]
    if mode == "probe" and not rest:
        result = probe(json.loads(sys.stdin.buffer.read() or b"{}"))
    elif mode == "prepare" and len(rest) == 1:
        result = prepare(Path(rest[0]), sys.stdin.buffer.read())
    elif mode == "run" and len(rest) >= 2:
        run(Path(rest[0]), Path(rest[1]), rest[2:])
        return 1  # not reached: execve replaces this process
    elif mode == "export" and len(rest) == 1:
        export(Path(rest[0]), sys.stdout.buffer)
        sys.stdout.buffer.flush()
        return 0
    elif mode == "clean" and len(rest) == 1:
        result = clean(Path(rest[0]))
    elif mode == "kill" and not rest:
        result = kill_all()
    else:
        sys.stderr.write(f"unknown mode or arguments: {mode}\n")
        return 2
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
