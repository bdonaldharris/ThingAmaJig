"""The Claude Code subprocess adapter (#41 R41-5).

Claude Code runs non-interactively (``claude -p --output-format stream-json --verbose``), with the prompt on
stdin. As the discovery verified on version 2.1.277:

- the ``system``/``init`` event reports the resolved model, version, skills, plugins and MCP servers;
- the ``result`` event reports provider usage, a list-price cost estimate and timings;
- MCP tools reach the agent only from the ``--mcp-config`` file under ``--strict-mcp-config``.

Isolation uses ``--bare`` (R41-8) or, without it, ``--disable-slash-commands --setting-sources project``.
Whichever is used, the init event is the evidence: a session is refused unless it shows no skills, no plugins
and no MCP servers beyond the arm's, the pinned version and model, and the supplied API key (fail closed).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from thingamajig.adapter import ApiKey, LaunchSpec, Measurement, Observation
from thingamajig.evidence import DetailValue, EvidenceClass

__all__ = ["ClaudeCodeAdapter", "ClaudeCodeSession"]

SOURCE_INIT = "claude-code stream-json system/init event"
SOURCE_RESULT = "claude-code stream-json result event"
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


class ClaudeCodeAdapter:
    """Builds Claude Code's command line and reads its stream-json output."""

    name = "claude-code"

    def __init__(self, executable: Path, *, bare: bool = True) -> None:
        self.executable = executable
        self.bare = bare

    def describe(self) -> dict[str, DetailValue]:
        """The adapter and its capability states (#5: supported, unsupported, unavailable or unknown)."""
        return {
            "adapter": self.name,
            "executable": str(self.executable),
            "isolation_flags": "--bare" if self.bare else "--disable-slash-commands --setting-sources project",
            "capability.mediated_delivery": "supported",
            "capability.phase_signal": "supported",
            "capability.token_usage": "supported",
            "capability.token_usage.evidence": "assertion: provider-reported usage from the result event",
            "capability.cost": "supported",
            "capability.cost.evidence": "estimate: list-price total_cost_usd from the result event",
            "capability.cancellation": "supported",
            "capability.cancellation.evidence": "direct observation: the process table shows no survivor",
            "capability.model_revision": "unavailable",
        }

    def args(self, spec: LaunchSpec) -> list[str]:
        args = ["-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
        args += ["--model", spec.model, "--strict-mcp-config", "--mcp-config", str(spec.mcp_config)]
        args += ["--bare"] if self.bare else ["--disable-slash-commands", "--setting-sources", "project"]
        if spec.max_turns is not None:
            args += ["--max-turns", str(spec.max_turns)]
        allowed = [*spec.tool_permissions, *(f"mcp__{spec.server_name}__{tool}" for tool in spec.tools)]
        if allowed:
            args += ["--allowedTools", *allowed]
        return args

    def mcp_config(self, relay_argv: Sequence[str] | None) -> dict[str, Any]:
        """The MCP configuration: the relay for arms B and C, and no server at all for Arm A (R41-6)."""
        if relay_argv is None:
            return {"mcpServers": {}}
        command, *rest = relay_argv
        return {"mcpServers": {"thingamajig": {"type": "stdio", "command": command, "args": list(rest), "env": {}}}}

    def env(self, key: ApiKey) -> dict[str, str]:
        return {"ANTHROPIC_API_KEY": key.reveal()}

    def session(self, spec: LaunchSpec) -> ClaudeCodeSession:
        return ClaudeCodeSession(spec)


class ClaudeCodeSession:
    """Reads one trial's stream-json output."""

    def __init__(self, spec: LaunchSpec) -> None:
        self.spec = spec
        self.init: dict[str, Any] | None = None
        self.result: dict[str, Any] | None = None
        self._delivery_calls: set[str] = set()

    def feed(self, line: bytes) -> list[Observation]:
        try:
            event = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            return [Observation("other")]
        if not isinstance(event, dict):
            return [Observation("other")]
        kind, subtype = event.get("type"), event.get("subtype")
        if kind == "system" and subtype == "init" and self.init is None:
            self.init = event
            detail, problems = self._check_init(event)
            return [Observation("init", detail=detail, problems=tuple(problems))]
        if kind == "assistant":
            for item in _content(event):
                if item.get("type") == "tool_use" and str(item.get("name", "")).startswith(f"mcp__{self.spec.server_name}__"):
                    self._delivery_calls.add(str(item.get("id")))
            return [Observation("other")]
        if kind == "user":
            found = []
            for item in _content(event):
                if item.get("type") == "tool_result" and str(item.get("tool_use_id")) in self._delivery_calls:
                    found.append(Observation("tool_result", text=_result_text(item.get("content"))))
            return found or [Observation("other")]
        if kind == "result":
            self.result = event
            return [Observation("result", detail={"subtype": str(subtype), "is_error": bool(event.get("is_error"))})]
        return [Observation("other")]

    def _check_init(self, event: dict[str, Any]) -> tuple[dict[str, DetailValue], list[str]]:
        spec = self.spec
        skills = [str(s) for s in event.get("skills") or []]
        plugins = [str(p.get("name", p)) if isinstance(p, dict) else str(p) for p in event.get("plugins") or []]
        servers = event.get("mcp_servers") or []
        server_states = [f"{s.get('name')}:{s.get('status')}" for s in servers if isinstance(s, dict)]
        expected_servers = [f"{spec.server_name}:connected"] if spec.tools else []
        problems: list[str] = []
        if event.get("claude_code_version") != spec.runtime_version:
            problems.append(f"runtime version {event.get('claude_code_version')!r} is not the pinned {spec.runtime_version!r}")
        if event.get("model") != spec.model:
            problems.append(f"resolved model {event.get('model')!r} is not the frozen {spec.model!r}")
        if skills:
            problems.append(f"skills are loaded: {', '.join(skills)}")
        if plugins:
            problems.append(f"plugins are loaded: {', '.join(plugins)}")
        if sorted(server_states) != expected_servers:
            problems.append(f"MCP servers are {server_states}, expected {expected_servers}")
        if event.get("apiKeySource") != "ANTHROPIC_API_KEY":
            problems.append(f"the session authenticates with {event.get('apiKeySource')!r}, not the supplied API key")
        if str(event.get("cwd")) != str(spec.workspace):
            problems.append(f"the session runs in {event.get('cwd')!r}, not the trial workspace")
        detail: dict[str, DetailValue] = {
            "source": SOURCE_INIT,
            "claude_code_version": str(event.get("claude_code_version")),
            "model": str(event.get("model")),
            "skills": skills,
            "plugins": plugins,
            "mcp_servers": server_states,
            "tools": [str(t) for t in event.get("tools") or []],
            "api_key_source": str(event.get("apiKeySource")),
            "permission_mode": str(event.get("permissionMode")),
            "memory_paths": json.dumps(event.get("memory_paths"), sort_keys=True),
            "cwd": str(event.get("cwd")),
        }
        return detail, problems

    @property
    def succeeded(self) -> bool:
        return self.result is not None and self.result.get("subtype") == "success" and not self.result.get("is_error")

    @property
    def reported_result(self) -> bool:
        return self.result is not None

    def measurements(self) -> list[Measurement]:
        """Tokens and runtime timings as provider assertions, cost as an estimate, or each as unavailable."""
        found: list[Measurement] = []
        if self.init is not None:
            found.append(Measurement("runtime_version", EvidenceClass.ASSERTION, str(self.init.get("claude_code_version")), None, SOURCE_INIT))
            found.append(Measurement("model", EvidenceClass.ASSERTION, str(self.init.get("model")), None, SOURCE_INIT))
        else:
            reason = "the runtime reported no session metadata"
            found.append(Measurement("runtime_version", EvidenceClass.UNAVAILABLE, None, None, SOURCE_INIT, reason))
            found.append(Measurement("model", EvidenceClass.UNAVAILABLE, None, None, SOURCE_INIT, reason))
        found.append(
            Measurement("model_revision", EvidenceClass.UNAVAILABLE, None, None, SOURCE_INIT, "Claude Code does not expose a model revision")
        )
        usage = (self.result or {}).get("usage")
        missing = "no result event: the session ended before reporting" if self.result is None else None
        for name in TOKEN_FIELDS:
            value = usage.get(name) if isinstance(usage, dict) else None
            if isinstance(value, int) and not isinstance(value, bool):
                found.append(Measurement(name, EvidenceClass.ASSERTION, value, "tokens", f"{SOURCE_RESULT} usage (provider-reported)"))
            else:
                found.append(Measurement(name, EvidenceClass.UNAVAILABLE, None, "tokens", SOURCE_RESULT, missing or f"usage.{name} was not reported"))
        cost = (self.result or {}).get("total_cost_usd")
        if isinstance(cost, (int, float)) and not isinstance(cost, bool):
            found.append(Measurement("cost_usd", EvidenceClass.ESTIMATE, float(cost), "USD", f"{SOURCE_RESULT} total_cost_usd (list-price estimate)"))
        else:
            found.append(Measurement("cost_usd", EvidenceClass.UNAVAILABLE, None, "USD", SOURCE_RESULT, missing or "total_cost_usd was not reported"))
        for name, unit in (("duration_ms", "ms"), ("duration_api_ms", "ms"), ("num_turns", "turns")):
            value = (self.result or {}).get(name)
            if isinstance(value, int) and not isinstance(value, bool):
                found.append(Measurement(f"runtime_{name}", EvidenceClass.ASSERTION, value, unit, SOURCE_RESULT))
            else:
                found.append(Measurement(f"runtime_{name}", EvidenceClass.UNAVAILABLE, None, unit, SOURCE_RESULT, missing or f"{name} was not reported"))
        return found


def _content(event: dict[str, Any]) -> list[dict[str, Any]]:
    message = event.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [item for item in content if isinstance(item, dict)] if isinstance(content, list) else []


def _result_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(str(item.get("text", "")) for item in content if isinstance(item, dict) and item.get("type") == "text")
    return ""
