"""The delivery socket boundary (R41-10), driven directly, as any local process could, without the relay."""

from __future__ import annotations

import json
import os
import selectors
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from thingamajig import delivery
from thingamajig.definition import Strategy
from thingamajig.delivery import ArmPolicy, DeliveryError, DeliveryServer, Served
from thingamajig.evidence import RequestOutcome

TRIAL = uuid.UUID("00000000-0000-4000-8000-000000000001")
SRC = Path(__file__).resolve().parents[1] / "src" / "thingamajig"


def policy(strategy: Strategy) -> ArmPolicy:
    modules = {"plan": b"PLAN\n", "build": b"BUILD\n"}
    phases = {"plan": ("plan",), "build": ("build",)} if strategy is Strategy.RULE_BASED else {}
    return ArmPolicy(arm_id="X", strategy=strategy, modules=modules if strategy is not Strategy.FULL else {}, phases=phases)


class Channel:
    def __init__(self, directory: Path, arm: ArmPolicy, peers: frozenset[int]) -> None:
        self.requests: list[tuple[int, str | None, RequestOutcome, str | None, int | None]] = []
        self.served: list[tuple[int, Served]] = []
        self.server = DeliveryServer(
            directory,
            trial_id=TRIAL,
            policy=arm,
            allowed_peers=peers,
            group=os.getgid(),
            record_request=lambda *a: self.requests.append(a),
            record_delivery=lambda n, s: self.served.append((n, s)),
        )
        self.selector = selectors.DefaultSelector()
        self.server.register(self.selector)

    def pump(self, until: Any, rounds: int = 200) -> None:
        for _ in range(rounds):
            for key, mask in self.selector.select(0.01):
                key.data(mask)
            if until():
                return
        raise AssertionError("no progress")

    def ask(self, payload: bytes) -> dict[str, Any] | None:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.connect(str(self.server.path))
        client.setblocking(False)
        pending = bytearray(payload)
        received = bytearray()

        def done() -> bool:
            if pending:
                try:
                    del pending[: client.send(pending)]
                except BlockingIOError:
                    pass
                except OSError:
                    pending.clear()  # the server closed the connection
            try:
                chunk = client.recv(65536)
            except BlockingIOError:
                return False
            if not chunk:
                return True
            received.extend(chunk)
            return received.endswith(b"\n")

        self.pump(done)
        client.close()
        return json.loads(received) if received else None

    def call(self, tool: str, arguments: Any, trial: str = str(TRIAL)) -> dict[str, Any] | None:
        return self.ask(json.dumps({"v": 1, "trial": trial, "op": "call", "tool": tool, "arguments": arguments}).encode() + b"\n")


@pytest.fixture
def runtime_dir() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="tj-", dir="/tmp"))
    os.chown(path, -1, os.getgid())  # as the runner does: on macOS a new directory takes its parent's group
    path.chmod(0o750)
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def as_peer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(delivery, "peer_uid", lambda sock: 4242)


def test_arm_b_serves_only_named_modules(runtime_dir: Path, as_peer: None) -> None:
    channel = Channel(runtime_dir, policy(Strategy.AGENT_SELECTED), frozenset({4242}))
    assert channel.call("get_module", {"id": "plan"}) == {"ok": True, "text": "PLAN\n"}
    assert channel.call("get_module", {"id": "plan"})["ok"]  # type: ignore[index]
    for arguments in ({"id": "../../etc/passwd"}, {"id": "/etc/passwd"}, {"id": "missing"}):
        assert channel.call("get_module", arguments) == {"ok": False, "error": "unknown module id"}
    assert channel.call("get_module", {"id": "plan", "path": "x"})["ok"] is False  # type: ignore[index]
    assert channel.call("enter_phase", {"name": "plan"})["ok"] is False  # type: ignore[index]
    outcomes = [r[2] for r in channel.requests]
    assert outcomes == [
        RequestOutcome.ACCEPTED,
        RequestOutcome.REPEATED,
        RequestOutcome.REJECTED,
        RequestOutcome.REJECTED,
        RequestOutcome.REJECTED,
        RequestOutcome.MALFORMED,
        RequestOutcome.REJECTED,
    ]
    assert [(n, s.material, s.trigger) for n, s in channel.served] == [
        (1, "treatments.X.modules.plan", "agent_request"),
        (2, "treatments.X.modules.plan", "agent_request"),
    ]


def test_arm_c_cannot_bypass_the_phase_rule(runtime_dir: Path, as_peer: None) -> None:
    channel = Channel(runtime_dir, policy(Strategy.RULE_BASED), frozenset({4242}))
    assert channel.call("get_module", {"id": "build"})["ok"] is False  # type: ignore[index]
    assert channel.call("enter_phase", {"name": "deploy"})["ok"] is False  # type: ignore[index]
    assert channel.call("enter_phase", {"name": "build"}) == {"ok": True, "text": "BUILD\n"}
    assert [(s.material, s.trigger) for _, s in channel.served] == [("treatments.X.modules.build", "phase_rule:build")]


def test_arm_a_lists_no_tools_and_serves_nothing(runtime_dir: Path, as_peer: None) -> None:
    channel = Channel(runtime_dir, policy(Strategy.FULL), frozenset({4242}))
    assert channel.ask(json.dumps({"v": 1, "trial": str(TRIAL), "op": "list_tools"}).encode() + b"\n") == {"ok": True, "tools": []}
    assert channel.call("get_module", {"id": "plan"})["ok"] is False  # type: ignore[index]
    assert channel.served == []


@pytest.mark.parametrize(
    "payload",
    [
        b"not json\n",
        b"[1, 2]\n",
        json.dumps({"v": 2, "trial": str(TRIAL), "op": "list_tools"}).encode() + b"\n",
        json.dumps({"v": 1, "trial": str(uuid.uuid4()), "op": "call", "tool": "get_module", "arguments": {"id": "plan"}}).encode() + b"\n",
        json.dumps({"v": 1, "trial": str(TRIAL), "op": "write", "path": "/store/evidence", "data": "x"}).encode() + b"\n",
        json.dumps({"v": 1, "trial": str(TRIAL), "op": "call", "tool": "get_module", "arguments": "plan"}).encode() + b"\n",
        b"x" * (delivery.MAX_REQUEST_BYTES + 10) + b"\n",
    ],
)
def test_malformed_requests_are_refused_and_recorded(runtime_dir: Path, as_peer: None, payload: bytes) -> None:
    channel = Channel(runtime_dir, policy(Strategy.AGENT_SELECTED), frozenset({4242}))
    reply = channel.ask(payload)
    assert reply is not None and reply["ok"] is False
    assert channel.requests[0][2] is RequestOutcome.MALFORMED
    assert channel.served == []


def test_unpermitted_peers_are_refused(runtime_dir: Path) -> None:
    channel = Channel(runtime_dir, policy(Strategy.AGENT_SELECTED), frozenset({os.geteuid() + 1}))
    assert channel.call("get_module", {"id": "plan"}) is None
    assert channel.requests[0][2] is RequestOutcome.REJECTED and channel.requests[0][3] == "connection from an unpermitted peer"
    assert channel.requests[0][4] == os.geteuid()  # the kernel's answer, not the client's claim
    assert channel.served == []


def test_socket_is_restricted_and_removed_when_closed(runtime_dir: Path) -> None:
    channel = Channel(runtime_dir, policy(Strategy.AGENT_SELECTED), frozenset({4242}))
    info = channel.server.path.stat()
    assert stat.S_ISSOCK(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o660 and info.st_gid == os.getgid()
    channel.server.close()
    assert not channel.server.path.exists()


def test_an_open_directory_is_refused(runtime_dir: Path) -> None:
    runtime_dir.chmod(0o757)
    with pytest.raises(DeliveryError, match="closed to others"):
        Channel(runtime_dir, policy(Strategy.AGENT_SELECTED), frozenset({4242}))


def test_the_relay_speaks_mcp_and_forwards_to_the_runner(runtime_dir: Path, as_peer: None) -> None:
    channel = Channel(runtime_dir, policy(Strategy.AGENT_SELECTED), frozenset({4242}))
    relay = subprocess.Popen(
        [sys.executable, "-I", str(SRC / "mcp_relay.py"), str(channel.server.path), str(TRIAL)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    assert relay.stdin is not None and relay.stdout is not None
    os.set_blocking(relay.stdout.fileno(), False)
    replies: list[dict[str, Any]] = []
    buffer = bytearray()

    def exchange(message: dict[str, Any]) -> dict[str, Any]:
        assert relay.stdin is not None and relay.stdout is not None
        relay.stdin.write(json.dumps(message).encode() + b"\n")
        relay.stdin.flush()

        def answered() -> bool:
            try:
                chunk = os.read(relay.stdout.fileno(), 65536)  # type: ignore[union-attr]
            except BlockingIOError:
                return False
            buffer.extend(chunk)
            while b"\n" in buffer:
                line, _, rest = bytes(buffer).partition(b"\n")
                buffer[:] = rest
                replies.append(json.loads(line))
            return bool(replies)

        channel.pump(answered)
        return replies.pop()

    try:
        assert exchange({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})["result"]["serverInfo"]
        tools = exchange({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        assert [t["name"] for t in tools] == ["get_module"]
        result = exchange({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_module", "arguments": {"id": "plan"}}})
        assert result["result"]["content"][0]["text"] == "PLAN\n"
        refused = exchange({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "enter_phase", "arguments": {"name": "x"}}})
        assert refused["result"]["isError"] is True
        assert exchange({"jsonrpc": "2.0", "id": 5, "method": "resources/read"})["error"]["code"] == -32601
    finally:
        relay.stdin.close()
        relay.wait(timeout=10)
    assert len(channel.served) == 1
