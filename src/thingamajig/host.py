"""The operator's I-2 host file (#31 R31-3).

One small, versioned YAML file describes the host the runner and the check runner use: the I-2 user, the trusted
launcher and relay, the agent executable and the paths the I-2 user must not reach. It holds no credential: the
agent's API key is read at a hidden prompt when a run starts (R31-2, R41-8), and the contract has no field for one.

The file is parsed with the definition's strict safe loader and validated strictly (R30-2). The engine verifies
the host it describes before every run and check (#41); this module only reads the file and assembles the
engine's own runners from it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from thingamajig.checks import CheckConfig, CheckRunner
from thingamajig.claude_code import ClaudeCodeAdapter
from thingamajig.evidence import EvidenceStore
from thingamajig.inputs import InputError, parse_yaml_contract
from thingamajig.isolation import PsProcessTable, SudoLauncher
from thingamajig.runner import Runner, RunnerConfig

__all__ = ["HostConfig", "HostError", "build_check_runner", "build_runner", "load_host", "parse_host"]

Text = Annotated[str, StringConstraints(min_length=1)]
Seconds = Annotated[float, Field(gt=0, le=600)]


class HostError(Exception):
    """The host file could not be read or is invalid. ``problems`` names each one."""

    def __init__(self, problems: list[str] | tuple[str, ...]) -> None:
        self.problems = tuple(problems)
        super().__init__("invalid host file:\n" + "\n".join(f"- {p}" for p in self.problems))


class HostConfig(BaseModel):
    """The operator's description of the I-2 host. Every path is absolute; no field holds a credential."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    schema_version: Literal[1]
    i2_user: Text
    i2_uid: Annotated[int, Field(ge=1)]
    run_group: Annotated[int, Field(ge=0)]
    workspaces_root: Path
    runtime_root: Path
    launcher_path: Path
    relay_python: Path
    relay_path: Path
    agent_executable: Path
    agent_bare: bool = True
    check_shell: Path = Path("/bin/sh")
    protected_paths: tuple[Path, ...] = ()
    stop_grace_seconds: Seconds = 10.0
    stop_confirm_seconds: Seconds = 10.0

    @field_validator(
        "workspaces_root",
        "runtime_root",
        "launcher_path",
        "relay_python",
        "relay_path",
        "agent_executable",
        "check_shell",
    )
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        return _absolute_path(value)

    @field_validator("protected_paths")
    @classmethod
    def _absolute_all(cls, value: tuple[Path, ...]) -> tuple[Path, ...]:
        return tuple(_absolute_path(item) for item in value)

    def runner_config(self) -> RunnerConfig:
        return RunnerConfig(
            workspaces_root=self.workspaces_root,
            runtime_root=self.runtime_root,
            run_group=self.run_group,
            i2_uid=self.i2_uid,
            launcher_path=self.launcher_path,
            relay_python=self.relay_python,
            relay_path=self.relay_path,
            protected_paths=self.protected_paths,
            stop_grace_seconds=self.stop_grace_seconds,
            stop_confirm_seconds=self.stop_confirm_seconds,
        )

    def check_config(self) -> CheckConfig:
        return CheckConfig(
            workspaces_root=self.workspaces_root,
            runtime_root=self.runtime_root,
            run_group=self.run_group,
            i2_uid=self.i2_uid,
            launcher_path=self.launcher_path,
            shell=self.check_shell,
            protected_paths=self.protected_paths,
            stop_confirm_seconds=self.stop_confirm_seconds,
        )


def _absolute_path(path: Path) -> Path:
    if not path.is_absolute():
        raise ValueError(f"must be an absolute path, not {str(path)!r}")
    return path


def parse_host(raw: bytes) -> HostConfig:
    """Validate a host file from its bytes."""
    try:
        return parse_yaml_contract(raw, HostConfig)
    except InputError as err:
        raise HostError(err.problems) from err


def load_host(path: Path) -> HostConfig:
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise HostError([f"cannot read the host file {path}: {err.strerror or err}"]) from err
    return parse_host(raw)


def build_runner(store: EvidenceStore, host: HostConfig) -> Runner:
    """The engine's runner for this host: sudo to the I-2 user, Claude Code, and the real process table."""
    return Runner(
        store,
        host.runner_config(),
        launcher=SudoLauncher(host.i2_user, host.launcher_path),
        adapter=ClaudeCodeAdapter(host.agent_executable, bare=host.agent_bare),
        processes=PsProcessTable(),
    )


def build_check_runner(store: EvidenceStore, host: HostConfig) -> CheckRunner:
    """The engine's check runner for this host."""
    return CheckRunner(store, SudoLauncher(host.i2_user, host.launcher_path), host.check_config(), processes=PsProcessTable())
