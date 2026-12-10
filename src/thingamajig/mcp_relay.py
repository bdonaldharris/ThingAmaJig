"""Per-trial MCP stdio relay to the runner's delivery socket (#41 R41-6, R41-10).

Claude Code starts this script as its own child, so it runs as the I-2 user. It holds no guidance material and
writes no evidence: it speaks MCP (newline-delimited JSON-RPC) on stdin and stdout, and forwards each tool listing
and tool call to the runner's socket, which decides, serves and logs. It is a standalone script with the Python
standard library only, so the operator can install it where the I-2 user cannot modify it::

    python3 -I mcp_relay.py <socket path> <trial id>
"""

from __future__ import annotations

import json
import socket
import sys
from typing import Any

PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "thingamajig"


class Upstream:
    """The runner's socket. One request at a time, one reply line each."""

    def __init__(self, path: str, trial: str) -> None:
        self.trial = trial
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(path)
        self.reader = self.sock.makefile("rb")

    def ask(self, request: dict[str, Any]) -> dict[str, Any]:
        self.sock.sendall(json.dumps({"v": 1, "trial": self.trial, **request}).encode() + b"\n")
        line = self.reader.readline()
        if not line:
            raise ConnectionError("the runner closed the delivery socket")
        reply = json.loads(line)
        if not isinstance(reply, dict):
            raise ConnectionError("unexpected reply from the runner")
        return reply


def _write(message: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def _result(request_id: Any, result: dict[str, Any]) -> None:
    _write({"jsonrpc": "2.0", "id": request_id, "result": result})


def _error(request_id: Any, code: int, message: str) -> None:
    _write({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def handle(message: dict[str, Any], upstream: Upstream | None) -> None:
    method, request_id = message.get("method"), message.get("id")
    if request_id is None:
        return  # a notification: nothing to answer
    if method == "initialize":
        params = message.get("params") or {}
        version = params.get("protocolVersion", PROTOCOL_VERSION) if isinstance(params, dict) else PROTOCOL_VERSION
        _result(request_id, {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": {"name": SERVER_NAME, "version": "1"}})
    elif method == "ping":
        _result(request_id, {})
    elif method == "tools/list":
        listing = upstream.ask({"op": "list_tools"}) if upstream else {"ok": False}
        _result(request_id, {"tools": listing.get("tools", []) if listing.get("ok") else []})
    elif method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name") if isinstance(params, dict) else None
        arguments = params.get("arguments", {}) if isinstance(params, dict) else None
        if upstream is None:
            reply: dict[str, Any] = {"ok": False, "error": "the delivery channel is unavailable"}
        else:
            reply = upstream.ask({"op": "call", "tool": name, "arguments": arguments})
        if reply.get("ok") and isinstance(reply.get("text"), str):
            _result(request_id, {"content": [{"type": "text", "text": reply["text"]}]})
        else:
            _result(request_id, {"content": [{"type": "text", "text": str(reply.get("error", "refused"))}], "isError": True})
    else:
        _error(request_id, -32601, "method not found")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        sys.stderr.write("usage: mcp_relay.py <socket path> <trial id>\n")
        return 2
    try:
        upstream: Upstream | None = Upstream(argv[1], argv[2])
    except OSError:
        upstream = None  # every tool call then fails visibly; the runner records no delivery
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            _error(None, -32700, "parse error")
            continue
        if not isinstance(message, dict):
            _error(None, -32600, "invalid request")
            continue
        try:
            handle(message, upstream)
        except (OSError, ConnectionError, ValueError):
            upstream = None
            if message.get("id") is not None:
                _error(message["id"], -32603, "the delivery channel failed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
