#!/usr/bin/env python3
"""The #32 reviewer launcher: runs as the dedicated reviewer OS user, through one narrow sudoers rule (R32-9).

The operator installs a root-owned copy, for example at ``/usr/local/libexec/thingamajig/review-launcher``, that
the reviewer user cannot change, and allows only it::

    operator ALL=(tj-reviewer) NOPASSWD: /usr/local/libexec/thingamajig/review-launcher

``review.py`` calls it as ``sudo -n -u tj-reviewer <launcher> MODE ...``. It uses the standard library only, and
works only inside ``~/reviews`` of the user it runs as. Each label has one directory there, ``~/reviews/LABEL``
(mode 0700), with two parts:

- ``packet/``: the files the session is reviewing. The session runs here.
- ``state/``: the session's own home, Claude Code configuration (``state/.claude``) and temporary directory
  (``state/tmp``). Claude Code saves the session, including its prompt, here and nowhere else (R32-12).

After each pass, ``review.py`` saves ``state/`` into the operator-only review records, and removes the label's
directory. For the label's evidence/role pass it restores that state, and only that state. So the reviewer user
never holds another label's packet, saved or not.

Modes:

    probe PATH...             report the identity and environment, and whether each PATH can be read
    list                      list the review directories that exist
    inventory                 list what this user holds: its home's entries, and its entries in the temp directories
    prepare LABEL             create ``~/reviews/LABEL`` from a tar on stdin: ``packet/NAME`` files and, for a
                              continued session, ``state/...``
    session LABEL CLAUDE      read one JSON header line from stdin, then run Claude Code in ``LABEL/packet``,
                              with the rest of stdin as its prompt
    has-session LABEL ID      report whether ``LABEL/state`` holds session ID
    save-state LABEL          write ``LABEL/state`` to stdout as a tar
    clean LABEL               remove ``~/reviews/LABEL``
    stop                      stop every other process of this user, then report what remains

The session is fixed here, not by the caller: ``-p --output-format stream-json --verbose --bare --tools ""
--strict-mcp-config --mcp-config '{"mcpServers":{}}' --max-turns 1``, plus ``--model``, ``--session-id`` or
``--resume``, and ``--max-budget-usd`` from the header. With every tool disabled, the packet reaches the session
only through its prompt. The API key arrives only in the header on stdin, never in an argument, and the session's
environment is built fresh: nothing is inherited.
"""

from __future__ import annotations

import io
import json
import os
import pwd
import re
import shutil
import signal
import sys
import tarfile
import time
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

MAX_HEADER_BYTES = 64 * 1024
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
SAFE_PATH = "/usr/local/bin:/usr/bin:/bin"
LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
EMPTY_MCP = '{"mcpServers":{}}'
TEMP_DIRS = (Path("/tmp"), Path("/var/tmp"), Path("/dev/shm"))


def home() -> Path:
    return Path(pwd.getpwuid(os.geteuid()).pw_dir)


def default_root() -> Path:
    return home() / "reviews"


def is_uuid(value: object) -> bool:
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def label_dir(root: Path, label: str) -> Path:
    if not LABEL.fullmatch(label):
        raise SystemExit(f"invalid label: {label!r}")
    return root / label


def probe(paths: list[str]) -> dict[str, Any]:
    entry = pwd.getpwuid(os.geteuid())
    readable = {}
    for name in paths:
        path = Path(name)
        try:
            if path.is_dir():
                next(iter(path.iterdir()), None)
            else:
                with path.open("rb") as handle:
                    handle.read(1)
            readable[name] = True
        except OSError:
            readable[name] = False
    return {"uid": os.geteuid(), "user": entry.pw_name, "home": entry.pw_dir, "env_names": sorted(os.environ), "readable": readable}


def listing(root: Path) -> list[str]:
    return sorted(p.name for p in root.iterdir()) if root.is_dir() else []


def inventory(temp_dirs: tuple[Path, ...] | None = None) -> dict[str, Any]:
    """What this user holds outside a review directory: its home's entries, and what it owns in each temp directory."""
    owned = []
    for directory in TEMP_DIRS if temp_dirs is None else temp_dirs:
        try:
            entries = list(directory.iterdir())
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.lstat().st_uid == os.geteuid():
                    owned.append(str(entry))
            except OSError:
                continue
    return {"home": listing(home()), "reviews": listing(default_root()), "temp": sorted(owned)}


def prepare(root: Path, label: str, archive: bytes) -> dict[str, Any]:
    """Create the label's directory from ``packet/NAME`` files and, for a continued session, ``state/...``."""
    if len(archive) > MAX_ARCHIVE_BYTES:
        raise SystemExit("the archive is too large")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
        members = tar.getmembers()
        for member in members:
            parts = PurePosixPath(member.name).parts
            if member.name.startswith("/") or ".." in parts or not parts:
                raise SystemExit(f"refusing archive member {member.name!r}")
            if parts[0] == "packet":
                if not member.isfile() or len(parts) != 2 or parts[1].startswith("."):
                    raise SystemExit(f"a packet holds only top-level regular files: {member.name!r}")
            elif parts[0] == "state":
                if not (member.isfile() or member.isdir()):
                    raise SystemExit(f"session state holds only files and directories: {member.name!r}")
            else:
                raise SystemExit(f"refusing archive member {member.name!r}")
        root.mkdir(mode=0o700, exist_ok=True)
        os.chmod(root, 0o700)
        target = label_dir(root, label)
        target.mkdir(mode=0o700)
        tar.extractall(target, members=members, filter="data")
    for part in ("packet", "state", "state/tmp"):
        (target / part).mkdir(mode=0o700, exist_ok=True)
    return {"directory": str(target), "files": listing(target / "packet")}


def read_header(fd: int = 0) -> dict[str, Any]:
    """Read one line from ``fd`` without buffering past it, so the rest of stdin stays for the session."""
    data = bytearray()
    while True:
        byte = os.read(fd, 1)
        if not byte or byte == b"\n":
            break
        data += byte
        if len(data) > MAX_HEADER_BYTES:
            raise SystemExit("header too long")
    header = json.loads(data or b"{}")
    if not isinstance(header, dict):
        raise SystemExit("the header must be a JSON object")
    return header


def check_executable(executable: Path) -> None:
    """Claude Code must be an absolute path this user cannot modify, along its whole path."""
    if not executable.is_absolute():
        raise SystemExit("the Claude Code executable must be an absolute path")
    resolved = executable.resolve()
    for path in (resolved, *resolved.parents):
        if os.access(path, os.W_OK):
            raise SystemExit(f"refusing a Claude Code executable this user can modify: {path}")


def session_argv(executable: Path, header: dict[str, Any]) -> list[str]:
    model, session_id, resume, budget = header.get("model"), header.get("session_id"), header.get("resume"), header.get("max_budget_usd")
    if not isinstance(model, str) or not MODEL.fullmatch(model):
        raise SystemExit("the header needs a model name")
    if not isinstance(session_id, str) or not is_uuid(session_id):
        raise SystemExit("the header needs a session_id UUID")
    if not isinstance(resume, bool):
        raise SystemExit("the header needs resume: true or false")
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 < budget <= 100:
        raise SystemExit("the header needs max_budget_usd above 0 and at most 100")
    argv = [str(executable), "-p", "--output-format", "stream-json", "--verbose", "--bare", "--tools", ""]
    argv += ["--strict-mcp-config", "--mcp-config", EMPTY_MCP, "--max-turns", "1", "--model", model]
    argv += ["--resume", session_id] if resume else ["--session-id", session_id]
    argv += ["--max-budget-usd", f"{float(budget):.2f}"]
    return argv


def session_env(header: dict[str, Any], executable: Path, state: Path) -> dict[str, str]:
    """A fresh environment whose home, Claude Code configuration and temp directory are the label's own state."""
    key = header.get("api_key")
    if not isinstance(key, str) or not key or any(c.isspace() for c in key):
        raise SystemExit("the header needs the API key")
    entry = pwd.getpwuid(os.geteuid())
    return {
        "PATH": f"{executable.parent}:{SAFE_PATH}",
        "HOME": str(state),
        "CLAUDE_CONFIG_DIR": str(state / ".claude"),
        "TMPDIR": str(state / "tmp"),
        "USER": entry.pw_name,
        "LOGNAME": entry.pw_name,
        "LANG": "C.UTF-8",
        "ANTHROPIC_API_KEY": key,
    }


def run_session(root: Path, label: str, executable: Path, *, check: bool = True) -> None:
    header = read_header()
    if check:
        check_executable(executable)
    directory = label_dir(root, label)
    if not (directory / "packet").is_dir() or not (directory / "state").is_dir():
        raise SystemExit(f"no prepared review directory: {directory}")
    argv = session_argv(executable, header)
    env = session_env(header, executable, directory / "state")
    os.chdir(directory / "packet")
    os.execve(argv[0], argv, env)


def has_session(root: Path, label: str, session_id: str) -> dict[str, Any]:
    """Whether the label's own state holds the session Claude Code saved."""
    if not is_uuid(session_id):
        raise SystemExit("invalid session id")
    base = label_dir(root, label) / "state" / ".claude" / "projects"
    found = sorted(str(p) for p in base.glob(f"*/{session_id}.jsonl")) if base.is_dir() else []
    return {"session_id": session_id, "found": found}


def save_state(root: Path, label: str) -> bytes:
    """The label's ``state/`` as a tar, in a fixed order, never following links."""
    state = label_dir(root, label) / "state"
    if not state.is_dir():
        raise SystemExit(f"no session state for {label}")
    out = io.BytesIO()
    total = 0
    with tarfile.open(fileobj=out, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for current, dirs, files in os.walk(state, followlinks=False):
            dirs.sort()
            base = Path(current)
            arc = Path("state") / base.relative_to(state)
            folder = tarfile.TarInfo(str(arc))
            folder.type, folder.mode = tarfile.DIRTYPE, 0o700
            tar.addfile(folder)
            for name in sorted(files):
                path = base / name
                if path.is_symlink() or not path.is_file():
                    continue
                data = path.read_bytes()
                total += len(data)
                if total > MAX_ARCHIVE_BYTES:
                    raise SystemExit("the session state is too large")
                # No owner names or times: the state is this user's own, restored as it.
                info = tarfile.TarInfo(str(arc / name))
                info.size, info.mode = len(data), 0o600
                tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def clean(root: Path, label: str) -> dict[str, Any]:
    target = label_dir(root, label)
    if target.exists():
        shutil.rmtree(target)
    return {"removed": str(target), "remaining": listing(root)}


def stop(grace: float = 5.0) -> dict[str, Any]:
    """Stop every other process of this user (best effort), then list what remains.

    Only through sudo, as a user other than the one who called sudo: it must never stop the operator's processes.
    """
    caller = os.environ.get("SUDO_UID")
    if caller is None or caller == str(os.geteuid()):
        raise SystemExit("stop runs only through sudo, as the reviewer user")
    me = os.getpid()
    parents = {me, os.getppid()}

    def others() -> list[int]:
        found = []
        for entry in Path("/proc").iterdir() if Path("/proc").is_dir() else []:
            if entry.name.isdigit() and int(entry.name) not in parents:
                try:
                    if entry.stat().st_uid == os.geteuid():
                        found.append(int(entry.name))
                except OSError:
                    continue
        return found

    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in others():
            try:
                os.kill(pid, sig)
            except OSError:
                pass
        deadline = time.monotonic() + grace
        while others() and time.monotonic() < deadline:
            time.sleep(0.1)
    return {"remaining": others(), "proc_available": Path("/proc").is_dir()}


def main(argv: list[str] | None = None, *, root: Path | None = None, check: bool = True) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        raise SystemExit("usage: review-launcher MODE ...")
    mode, rest = args[0], args[1:]
    base = root if root is not None else default_root()
    result: dict[str, Any]
    if mode == "probe":
        result = probe(rest)
    elif mode == "list" and not rest:
        result = {"directories": listing(base)}
    elif mode == "inventory" and not rest:
        result = inventory()
    elif mode == "prepare" and len(rest) == 1:
        result = prepare(base, rest[0], sys.stdin.buffer.read(MAX_ARCHIVE_BYTES + 1))
    elif mode == "session" and len(rest) == 2:
        run_session(base, rest[0], Path(rest[1]), check=check)
        return 1  # not reached: run_session replaces this process
    elif mode == "has-session" and len(rest) == 2:
        result = has_session(base, rest[0], rest[1])
    elif mode == "save-state" and len(rest) == 1:
        sys.stdout.buffer.write(save_state(base, rest[0]))
        sys.stdout.buffer.flush()
        return 0
    elif mode == "clean" and len(rest) == 1:
        result = clean(base, rest[0])
    elif mode == "stop" and not rest:
        result = stop()
    else:
        raise SystemExit(f"unknown mode or arguments: {args!r}")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
