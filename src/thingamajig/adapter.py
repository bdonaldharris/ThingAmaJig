"""The adapter boundary between the runner and one agent runtime (#5 record; #41).

An adapter translates: it builds the runtime's command line from the trial's frozen conditions, and reads the
runtime's output into observations. It never chooses modules, judges adherence or decides outcomes, so neither
loading strategy becomes harness policy. The runner owns the process, delivery, evidence and every gate.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

from thingamajig.evidence import DetailValue, EvidenceClass

__all__ = [
    "Adapter",
    "AdapterSession",
    "ApiKey",
    "Capability",
    "LaunchSpec",
    "Measurement",
    "Observation",
]

Capability = Literal["supported", "unsupported", "unavailable", "unknown"]


class ApiKey:
    """A model-API credential, supplied at execution time and never persisted (R41-8).

    Acquiring it is the caller's, provider-specific concern. Its ``repr`` and ``str`` never show the value.
    """

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        if not value or "\n" in value:
            raise ValueError("an API key must be one non-empty line")
        self._value = value

    def reveal(self) -> str:
        return self._value

    def redact(self, data: bytes) -> bytes:
        """``data`` with every occurrence of the key replaced."""
        return data.replace(self._value.encode(), b"[REDACTED]")

    def mask(self, data: bytes) -> bytes:
        """``data`` with every occurrence of the key overwritten in place, keeping its length.

        For structured bytes such as a tar archive, whose recorded sizes must stay valid.
        """
        secret = self._value.encode()
        return data.replace(secret, b"*" * len(secret))

    def __repr__(self) -> str:
        return "ApiKey([REDACTED])"

    __str__ = __repr__

    def __reduce__(self) -> Any:
        raise TypeError("an API key cannot be pickled")


@dataclass(frozen=True)
class LaunchSpec:
    """What the runner tells the adapter about one trial's launch."""

    workspace: Path
    mcp_config: Path
    server_name: str
    tools: tuple[str, ...]
    model: str
    runtime_version: str
    tool_permissions: tuple[str, ...]
    max_turns: int | None


@dataclass(frozen=True)
class Measurement:
    """A value the adapter read, with how it was obtained (#29 item 5)."""

    name: str
    evidence_class: EvidenceClass
    value: int | float | str | None
    unit: str | None
    source: str
    unavailable_reason: str | None = None


@dataclass(frozen=True)
class Observation:
    """One thing the runtime's output showed.

    - ``init``: the runtime's session metadata; ``problems`` lists every contamination or mismatch found.
    - ``tool_result``: text a delivery tool returned to the agent, as the runtime reports it.
    - ``result``: the runtime's final report.
    """

    kind: Literal["init", "tool_result", "result", "other"]
    detail: dict[str, DetailValue] = field(default_factory=dict)
    problems: tuple[str, ...] = ()
    text: str | None = None


class AdapterSession(Protocol):
    def feed(self, line: bytes) -> list[Observation]: ...

    @property
    def succeeded(self) -> bool: ...

    @property
    def reported_result(self) -> bool: ...

    def measurements(self) -> list[Measurement]: ...


class Adapter(Protocol):
    name: str
    executable: Path

    def describe(self) -> dict[str, DetailValue]: ...

    def args(self, spec: LaunchSpec) -> list[str]: ...

    def mcp_config(self, relay_argv: Sequence[str] | None) -> dict[str, Any]: ...

    def env(self, key: ApiKey) -> dict[str, str]: ...

    def session(self, spec: LaunchSpec) -> AdapterSession: ...
