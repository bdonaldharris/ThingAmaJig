"""Comparing a trial's workspace snapshot with the baseline fixture (#29 item 5, C5)."""

from __future__ import annotations

import io
import tarfile

import pytest

from thingamajig.output import OutputError, compare_workspace


def tar_of(files: dict[str, bytes], *, links: dict[str, str] | None = None, modes: dict[str, int] | None = None) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = (modes or {}).get(name, 0o644)
            tar.addfile(info, io.BytesIO(data))
        for name, target in (links or {}).items():
            info = tarfile.TarInfo(name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)
    return buffer.getvalue()


BASE = tar_of({"app.py": b"a\nb\n", "keep.txt": b"same\n", "gone.txt": b"bye\n"})


def test_added_modified_and_deleted_files_with_a_unified_diff() -> None:
    after = tar_of({"app.py": b"a\nc\n", "keep.txt": b"same\n", "new/n.py": b"n\n"})
    out = compare_workspace(BASE, after)
    assert (out.added, out.modified, out.deleted, out.changed) == (("new/n.py",), ("app.py",), ("gone.txt",), 3)
    patch = out.patch.decode()
    assert "--- a/app.py\n+++ b/app.py\n" in patch and "-b\n+c\n" in patch
    assert "--- a/gone.txt\n+++ /dev/null\n" in patch and "--- /dev/null\n+++ b/new/n.py\n" in patch
    assert "keep.txt" not in patch


def test_leading_dot_slash_names_compare_equal() -> None:
    assert compare_workspace(tar_of({"./app.py": b"x"}), tar_of({"app.py": b"x"})).changed == 0


def test_binary_files_are_named_not_diffed() -> None:
    out = compare_workspace(tar_of({"img": b"\0\1"}), tar_of({"img": b"\0\2"}))
    assert out.modified == ("img",) and out.patch == b"Binary files a/img and b/img differ\n"


def test_an_executable_bit_change_is_a_modification() -> None:
    out = compare_workspace(tar_of({"run.sh": b"x\n"}), tar_of({"run.sh": b"x\n"}, modes={"run.sh": 0o755}))
    assert out.modified == ("run.sh",) and b"mode 644 -> 755" in out.patch


def test_symlinks_are_compared_by_target_and_never_followed() -> None:
    out = compare_workspace(tar_of({}, links={"l": "a"}), tar_of({}, links={"l": "/etc/passwd"}))
    assert out.modified == ("l",) and b"+symlink -> /etc/passwd" in out.patch


def test_a_missing_final_newline_is_marked() -> None:
    out = compare_workspace(tar_of({"f": b"a\n"}), tar_of({"f": b"a\nb"}))
    assert out.patch.endswith(b"+b\n\\ No newline at end of file\n")


@pytest.mark.parametrize("name", ["../escape", "a/../../escape"])
def test_entries_that_leave_the_workspace_are_refused(name: str) -> None:
    with pytest.raises(OutputError, match="leaves the workspace"):
        compare_workspace(BASE, tar_of({name: b"x"}))


def test_an_unreadable_archive_is_refused() -> None:
    with pytest.raises(OutputError, match="workspace archive could not be read"):
        compare_workspace(BASE, b"not a tar archive")
