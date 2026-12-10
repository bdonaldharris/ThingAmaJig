"""A trial's output: what the agent changed in its workspace, against the baseline fixture (#29 item 5, C5).

Both archives are read in memory as untrusted data and never extracted. The comparison covers files and
symbolic links; directories carry no content of their own. The patch is a unified diff for text files, and names
each binary file that changed.
"""

from __future__ import annotations

import difflib
import hashlib
import io
import posixpath
import tarfile
from dataclasses import dataclass

__all__ = ["OutputError", "WorkspaceOutput", "compare_workspace"]

MAX_TEXT_DIFF_BYTES = 1024 * 1024


class OutputError(Exception):
    """An archive could not be read, or holds an entry that leaves the workspace."""


@dataclass(frozen=True)
class _Entry:
    kind: str  # "file" or "symlink"
    digest: str  # the file's SHA-256, or the link's target
    executable: bool
    content: bytes | None  # a file's bytes, when small enough to diff as text


@dataclass(frozen=True)
class WorkspaceOutput:
    added: tuple[str, ...]
    modified: tuple[str, ...]
    deleted: tuple[str, ...]
    patch: bytes

    @property
    def changed(self) -> int:
        return len(self.added) + len(self.modified) + len(self.deleted)


def _name(raw: str) -> str:
    name = posixpath.normpath(raw.lstrip("/")) if raw not in ("", ".") else "."
    if name == ".." or name.startswith("../"):
        raise OutputError(f"archive entry leaves the workspace: {raw!r}")
    return name


def _entries(archive: bytes, what: str) -> dict[str, _Entry]:
    entries: dict[str, _Entry] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:*") as tar:
            for member in tar:
                name = _name(member.name)
                if name == "." or member.isdir():
                    continue
                if member.issym() or member.islnk():
                    entries[name] = _Entry("symlink" if member.issym() else "hardlink", member.linkname, False, member.linkname.encode())
                elif member.isfile():
                    handle = tar.extractfile(member)
                    data = handle.read() if handle is not None else b""
                    entries[name] = _Entry(
                        "file",
                        hashlib.sha256(data).hexdigest(),
                        bool(member.mode & 0o111),
                        data if len(data) <= MAX_TEXT_DIFF_BYTES else None,
                    )
                else:
                    entries[name] = _Entry("special", member.type.decode(errors="replace"), False, None)
    except (tarfile.TarError, OSError, EOFError) as err:
        raise OutputError(f"the {what} archive could not be read: {err}") from err
    return entries


def _text(entry: _Entry | None) -> list[str] | None:
    if entry is None:
        return []
    if entry.content is None or b"\0" in entry.content:
        return None
    try:
        text = entry.content.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if entry.kind != "file":
        text = f"{entry.kind} -> {text}\n"
    return text.splitlines(keepends=True)


def _diff(name: str, before: _Entry | None, after: _Entry | None) -> str:
    old, new = _text(before), _text(after)
    a = f"a/{name}" if before is not None else "/dev/null"
    b = f"b/{name}" if after is not None else "/dev/null"
    if old is None or new is None:
        return f"Binary files {a} and {b} differ\n"
    lines = list(difflib.unified_diff(old, new, fromfile=a, tofile=b))
    if not lines:  # same content, so only the executable bit changed
        mode_before = "755" if before is not None and before.executable else "644"
        mode_after = "755" if after is not None and after.executable else "644"
        return f"--- {a}\n+++ {b}\nmode {mode_before} -> {mode_after}\n"
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in lines)


def compare_workspace(fixture: bytes, snapshot: bytes) -> WorkspaceOutput:
    """What changed between the baseline fixture and the workspace snapshot taken after the trial."""
    before, after = _entries(fixture, "baseline fixture"), _entries(snapshot, "workspace")
    added = sorted(set(after) - set(before))
    deleted = sorted(set(before) - set(after))
    modified = sorted(
        name
        for name in set(before) & set(after)
        if (before[name].kind, before[name].digest, before[name].executable) != (after[name].kind, after[name].digest, after[name].executable)
    )
    patch = "".join(_diff(name, before.get(name), after.get(name)) for name in sorted([*added, *deleted, *modified]))
    return WorkspaceOutput(tuple(added), tuple(modified), tuple(deleted), patch.encode())
