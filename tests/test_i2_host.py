"""Checks of a real I-2 host setup. They never start an agent.

CI cannot create OS users or sudoers rules, so these run only on a host the operator has set up
(docs/engine/operator-setup.md), with:

    THINGAMAJIG_I2_USER       the dedicated I-2 user
    THINGAMAJIG_I2_LAUNCHER   the installed launcher, e.g. /usr/local/libexec/thingamajig/agent_launcher.py
    THINGAMAJIG_I2_WORKSPACES the operator-owned workspaces root
    THINGAMAJIG_I2_PROTECTED  a directory the I-2 user must not read, such as the evidence store

The result of a manual run is recorded on the governing issue, not inferred from CI.
"""

from __future__ import annotations

import io
import os
import pwd
import tarfile
import uuid
from pathlib import Path

import pytest

from thingamajig.isolation import SudoLauncher, check_probe, check_trusted_file, packaged_script

USER = os.environ.get("THINGAMAJIG_I2_USER")
pytestmark = pytest.mark.skipif(
    USER is None,
    reason="needs a provisioned I-2 user, sudoers rule and launcher; CI cannot create OS users (see docs/engine/operator-setup.md)",
)


def env_path(name: str) -> Path:
    return Path(os.environ[name])


@pytest.fixture
def launcher() -> SudoLauncher:
    assert USER is not None
    return SudoLauncher(USER, env_path("THINGAMAJIG_I2_LAUNCHER"))


def test_launcher_is_trusted() -> None:
    assert USER is not None
    entry = pwd.getpwnam(USER)
    path = env_path("THINGAMAJIG_I2_LAUNCHER")
    digest = __import__("hashlib").sha256(packaged_script("agent_launcher.py")).hexdigest()
    groups = frozenset(g for g in os.getgrouplist(USER, entry.pw_gid))
    assert check_trusted_file(path, untrusted_uid=entry.pw_uid, untrusted_gids=groups, expected_sha256=digest) == []


def test_identity_environment_and_protected_access(launcher: SudoLauncher) -> None:
    assert USER is not None
    protected = env_path("THINGAMAJIG_I2_PROTECTED")
    workspaces = env_path("THINGAMAJIG_I2_WORKSPACES")
    report = launcher.probe([protected, workspaces])
    problems = check_probe(report, user=USER, uid=pwd.getpwnam(USER).pw_uid, denied=[protected], writable=[], write_denied=[workspaces])
    assert problems == []


def test_two_workspaces_are_isolated_from_each_other(launcher: SudoLauncher) -> None:
    assert USER is not None
    root = env_path("THINGAMAJIG_I2_WORKSPACES")
    group = root.stat().st_gid
    first, second = root / f"check-{uuid.uuid4()}", root / f"check-{uuid.uuid4()}"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        info = tarfile.TarInfo("f")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    try:
        for workspace in (first, second):
            workspace.mkdir(mode=0o700)
            os.chown(workspace, -1, group)
            os.chmod(workspace, 0o2770)
            launcher.prepare(workspace, buffer.getvalue())
        launcher.clean(first)
        os.chmod(first, 0o700)  # what the runner does after a trial: removed, or quarantined
        report = launcher.probe([first, second])
        assert report.checks[str(first)]["write"] is False
        assert report.checks[str(second)]["write"] is True
    finally:
        for workspace in (first, second):
            if workspace.exists():
                os.chmod(workspace, 0o2770)
                launcher.clean(workspace)
                workspace.rmdir()
