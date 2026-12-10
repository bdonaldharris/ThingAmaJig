"""Protected-history checks: refs by read-only ``git ls-remote``, archives by SHA-256 (#29 C8; #41 R41-9).

The checks use no GitHub API and no credentials: ``git ls-remote`` reads refs over the public protocol, and an
archive is downloaded over HTTPS with the standard library. Any mismatch, or any check that cannot complete, is a
failure: the caller refuses to start, or stops and escalates (fail closed).
"""

from __future__ import annotations

import hashlib
import subprocess
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from thingamajig.runplan import Protected

__all__ = [
    "ArchiveHasher",
    "ProtectedCheck",
    "RefReader",
    "check_protected",
    "git_ls_remote",
    "https_sha256",
]

RefReader = Callable[[str], dict[str, str]]
ArchiveHasher = Callable[[str], str]

MAX_ARCHIVE_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True)
class ProtectedCheck:
    """The outcome of one protected-history check."""

    problems: tuple[str, ...]
    checked: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.problems


def git_ls_remote(url: str, *, timeout: float = 60.0) -> dict[str, str]:
    """Every ref the remote lists, read-only. Prompts and credential helpers are disabled."""
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "/bin/false"}
    done = subprocess.run(
        ["git", "-c", "credential.helper=", "ls-remote", "--", url],
        capture_output=True,
        timeout=timeout,
        check=False,
        env=env,
    )
    if done.returncode != 0:
        raise OSError(f"git ls-remote failed for {url}: {done.stderr.decode(errors='replace').strip()}")
    refs: dict[str, str] = {}
    for line in done.stdout.decode().splitlines():
        sha, _, name = line.partition("\t")
        if name:
            refs[name] = sha
    return refs


def https_sha256(url: str, *, timeout: float = 60.0) -> str:
    """The SHA-256 of the resource at ``url``, streamed; only HTTPS is accepted."""
    if not url.startswith("https://"):
        raise OSError(f"only HTTPS archives are checked: {url}")
    digest = hashlib.sha256()
    total = 0
    request = urllib.request.Request(url, headers={"User-Agent": "thingamajig-protected-check"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        while chunk := response.read(1 << 20):
            total += len(chunk)
            if total > MAX_ARCHIVE_BYTES:
                raise OSError(f"archive exceeds the size limit: {url}")
            digest.update(chunk)
    return digest.hexdigest()


def check_protected(protected: Protected, *, read_refs: RefReader = git_ls_remote, hash_archive: ArchiveHasher = https_sha256) -> ProtectedCheck:
    """Compare every protected ref and archive with the plan's expected values."""
    problems: list[str] = []
    checked: list[str] = []
    for repository in protected.repositories:
        try:
            refs = read_refs(repository.url)
        except (OSError, subprocess.TimeoutExpired) as err:
            problems.append(f"could not read refs of {repository.url}: {err}")
            continue
        for name, expected in sorted(repository.refs.items()):
            checked.append(f"{repository.url} {name}")
            actual = refs.get(name)
            if actual != expected:
                problems.append(f"{repository.url} {name} is {actual or 'missing'}, expected {expected}")
        if repository.exact:
            extra = sorted(set(refs) - set(repository.refs))
            if extra:
                problems.append(f"{repository.url} lists refs the plan does not: {', '.join(extra)}")
    for archive in protected.archives:
        checked.append(archive.url)
        try:
            actual = hash_archive(archive.url)
        except OSError as err:
            problems.append(f"could not hash archive {archive.url}: {err}")
            continue
        if actual != archive.sha256:
            problems.append(f"archive {archive.url} has SHA-256 {actual}, expected {archive.sha256}")
    return ProtectedCheck(problems=tuple(problems), checked=tuple(checked))
