import json
from pathlib import Path
from typing import Any

from thingamajig.adapter import ApiKey, LaunchSpec
from thingamajig.claude_code import ClaudeCodeAdapter
from thingamajig.evidence import EvidenceClass

SPEC = LaunchSpec(
    workspace=Path("/work/trial"),
    mcp_config=Path("/run/trial/mcp.json"),
    server_name="thingamajig",
    tools=("get_module",),
    model="claude-opus-4-8",
    runtime_version="2.1.277",
    tool_permissions=("Read", "Edit"),
    max_turns=40,
)


def init(**changes: Any) -> bytes:
    event: dict[str, Any] = {
        "type": "system",
        "subtype": "init",
        "claude_code_version": "2.1.277",
        "model": "claude-opus-4-8",
        "skills": [],
        "plugins": [],
        "mcp_servers": [{"name": "thingamajig", "status": "connected"}],
        "apiKeySource": "ANTHROPIC_API_KEY",
        "cwd": "/work/trial",
        "tools": ["Read", "mcp__thingamajig__get_module"],
        "memory_paths": {"auto": "/home/i2/.claude/memory"},
    }
    event.update(changes)
    return json.dumps(event).encode()


def test_arguments_follow_the_verified_invocation() -> None:
    args = ClaudeCodeAdapter(Path("/opt/claude")).args(SPEC)
    assert args[:5] == ["-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    assert "--strict-mcp-config" in args and "--bare" in args and "--max-turns" in args
    assert args[args.index("--allowedTools") + 1 :] == ["Read", "Edit", "mcp__thingamajig__get_module"]
    fallback = ClaudeCodeAdapter(Path("/opt/claude"), bare=False).args(SPEC)
    assert "--bare" not in fallback and "--disable-slash-commands" in fallback


def test_the_key_is_only_in_the_environment() -> None:
    adapter = ClaudeCodeAdapter(Path("/opt/claude"))
    key = ApiKey("sk-secret")
    assert "sk-secret" not in json.dumps([adapter.args(SPEC), adapter.mcp_config(["/usr/bin/python3", "relay"]), adapter.describe()])
    assert adapter.env(key) == {"ANTHROPIC_API_KEY": "sk-secret"}
    assert "sk-secret" not in repr(key) and "sk-secret" not in str(key)


def test_arm_a_gets_no_mcp_server() -> None:
    assert ClaudeCodeAdapter(Path("/opt/claude")).mcp_config(None) == {"mcpServers": {}}


def test_a_clean_session_passes_preflight() -> None:
    session = ClaudeCodeAdapter(Path("/opt/claude")).session(SPEC)
    [observation] = session.feed(init())
    assert observation.kind == "init" and observation.problems == ()
    assert observation.detail["mcp_servers"] == ["thingamajig:connected"]


def test_every_contamination_is_named() -> None:
    session = ClaudeCodeAdapter(Path("/opt/claude")).session(SPEC)
    [observation] = session.feed(
        init(
            skills=["code-review"],
            plugins=[{"name": "warp"}],
            mcp_servers=[{"name": "thingamajig", "status": "connected"}, {"name": "gmail", "status": "connected"}],
            claude_code_version="2.2.0",
            model="claude-other",
            apiKeySource="/login managed key",
            cwd="/elsewhere",
        )
    )
    assert len(observation.problems) == 7


def test_a_failed_server_connection_is_contamination() -> None:
    session = ClaudeCodeAdapter(Path("/opt/claude")).session(SPEC)
    [observation] = session.feed(init(mcp_servers=[{"name": "thingamajig", "status": "failed"}]))
    assert observation.problems


def test_only_delivery_tool_results_are_reported() -> None:
    session = ClaudeCodeAdapter(Path("/opt/claude")).session(SPEC)
    session.feed(init())
    use = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "a", "name": "mcp__thingamajig__get_module"}, {"type": "tool_use", "id": "b", "name": "Read"}]}}
    session.feed(json.dumps(use).encode())
    results = {
        "type": "user",
        "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": [{"type": "text", "text": "MODULE"}]}, {"type": "tool_result", "tool_use_id": "b", "content": "file"}]},
    }
    observations = session.feed(json.dumps(results).encode())
    assert [(o.kind, o.text) for o in observations] == [("tool_result", "MODULE")]


def test_measurements_with_and_without_a_result() -> None:
    session = ClaudeCodeAdapter(Path("/opt/claude")).session(SPEC)
    session.feed(init())
    missing = {m.name: m for m in session.measurements()}
    assert missing["output_tokens"].evidence_class is EvidenceClass.UNAVAILABLE and missing["output_tokens"].value is None
    assert missing["cost_usd"].evidence_class is EvidenceClass.UNAVAILABLE
    assert not session.reported_result and not session.succeeded
    result = {"type": "result", "subtype": "success", "is_error": False, "usage": {"input_tokens": 6, "output_tokens": 274}, "total_cost_usd": 0.37, "duration_ms": 6614, "num_turns": 4}
    session.feed(json.dumps(result).encode())
    found = {m.name: m for m in session.measurements()}
    assert found["input_tokens"].evidence_class is EvidenceClass.ASSERTION and found["input_tokens"].value == 6
    assert found["cache_read_input_tokens"].evidence_class is EvidenceClass.UNAVAILABLE
    assert found["cost_usd"].evidence_class is EvidenceClass.ESTIMATE
    assert found["runtime_duration_api_ms"].evidence_class is EvidenceClass.UNAVAILABLE
    assert session.succeeded


def test_non_json_output_is_ignored() -> None:
    session = ClaudeCodeAdapter(Path("/opt/claude")).session(SPEC)
    assert [o.kind for o in session.feed(b"warning: something")] == ["other"]
