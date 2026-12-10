"""Runner-owned guidance delivery over a per-trial Unix socket (#41 R41-6, R41-10).

The agent reaches guidance modules only through tools that a thin MCP relay forwards to this socket. The runner,
not the relay, holds the module bytes, decides what the trial's arm permits, logs every request and delivery,
and owns the evidence. Every request is untrusted, whether it came through the relay or not: it is bound to the
socket's one trial and arm, validated, and answered only from the arm's frozen materials held in memory. No
request names a file, so the socket exposes no filesystem access.

The protocol is one JSON object per line, in both directions::

    -> {"v": 1, "trial": "<trial id>", "op": "list_tools"}
    -> {"v": 1, "trial": "<trial id>", "op": "call", "tool": "<name>", "arguments": {...}}
    <- {"ok": true, "tools": [...]} | {"ok": true, "text": "..."} | {"ok": false, "error": "..."}

The server is single-threaded: the runner drives it from the same selector loop that reads the agent's output.
"""

from __future__ import annotations

import json
import os
import selectors
import socket
import stat
import struct
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from thingamajig.definition import Arm, Strategy
from thingamajig.evidence import RequestOutcome

__all__ = [
    "MAX_REQUEST_BYTES",
    "ArmPolicy",
    "DeliveryError",
    "DeliveryServer",
    "Served",
    "peer_uid",
]

MAX_REQUEST_BYTES = 64 * 1024

GET_MODULE = "get_module"
ENTER_PHASE = "enter_phase"

_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    GET_MODULE: {
        "name": GET_MODULE,
        "description": "Fetch one guidance module by the id the index lists. Returns the module's text.",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    },
    ENTER_PHASE: {
        "name": ENTER_PHASE,
        "description": "Signal that you are entering a workflow phase, by name. Returns that phase's guidance.",
        "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    },
}


class DeliveryError(Exception):
    """The delivery channel could not be established; the trial must not start (fail closed)."""


@dataclass(frozen=True)
class Served:
    """One material served in answer to a request."""

    material: str
    trigger: str
    content: bytes


@dataclass
class ArmPolicy:
    """What one arm's delivery channel permits, with the arm's frozen module bytes (#29 item 2, D14).

    ``modules`` maps a module id to its verified bytes. ``phases`` is the Arm C phase rule, in order.
    """

    arm_id: str
    strategy: Strategy
    modules: dict[str, bytes]
    phases: dict[str, tuple[str, ...]]
    _requested: set[str] = field(default_factory=set)

    @classmethod
    def for_arm(cls, arm: Arm, contents: dict[str, bytes]) -> ArmPolicy:
        """Build the policy from an arm and the verified material bytes keyed by SHA-256."""
        modules = {m.id: contents[m.material.sha256] for m in arm.modules or ()}
        phases = {p.name: p.modules for p in arm.phase_rule.phases} if arm.phase_rule else {}
        return cls(arm_id=arm.id, strategy=arm.strategy, modules=modules, phases=phases)

    @property
    def tools(self) -> tuple[str, ...]:
        """The arm's tools: none for full loading, ``get_module`` for B, ``enter_phase`` for C (R41-6)."""
        return {Strategy.FULL: (), Strategy.AGENT_SELECTED: (GET_MODULE,), Strategy.RULE_BASED: (ENTER_PHASE,)}[self.strategy]

    def material_key(self, module_id: str) -> str:
        return f"treatments.{self.arm_id}.modules.{module_id}"

    def call(self, tool: str, arguments: dict[str, Any]) -> tuple[RequestOutcome, str | None, list[Served]]:
        """Answer one call: its outcome, a reason when refused, and what to serve."""
        if tool not in self.tools:
            return RequestOutcome.REJECTED, f"tool {tool!r} is not permitted for arm {self.arm_id}", []
        if tool == GET_MODULE:
            module_id = _single_string(arguments, "id")
            if module_id is None:
                return RequestOutcome.MALFORMED, "get_module takes exactly one string argument, id", []
            if module_id not in self.modules:
                return RequestOutcome.REJECTED, "unknown module id", []
            outcome = RequestOutcome.REPEATED if f"module:{module_id}" in self._requested else RequestOutcome.ACCEPTED
            self._requested.add(f"module:{module_id}")
            return outcome, None, [Served(self.material_key(module_id), "agent_request", self.modules[module_id])]
        name = _single_string(arguments, "name")
        if name is None:
            return RequestOutcome.MALFORMED, "enter_phase takes exactly one string argument, name", []
        if name not in self.phases:
            return RequestOutcome.REJECTED, "unknown phase", []
        outcome = RequestOutcome.REPEATED if f"phase:{name}" in self._requested else RequestOutcome.ACCEPTED
        self._requested.add(f"phase:{name}")
        served = [Served(self.material_key(m), f"phase_rule:{name}", self.modules[m]) for m in self.phases[name]]
        return outcome, None, served


def _single_string(arguments: dict[str, Any], key: str) -> str | None:
    value = arguments.get(key)
    if set(arguments) != {key} or not isinstance(value, str):
        return None
    return value


# Recorder callbacks, so the server never touches the store itself.
RecordRequest = Callable[[int, "str | None", RequestOutcome, "str | None", "int | None"], None]
RecordDelivery = Callable[[int, Served], None]


@dataclass
class _Connection:
    sock: socket.socket
    peer: int | None
    buffer: bytearray = field(default_factory=bytearray)
    outgoing: bytearray = field(default_factory=bytearray)
    pending: list[tuple[int, list[Served]]] = field(default_factory=list)
    discarding: bool = False


class DeliveryServer:
    """A per-trial delivery socket, driven by the runner's selector loop."""

    def __init__(
        self,
        directory: Path,
        *,
        trial_id: uuid.UUID,
        policy: ArmPolicy,
        allowed_peers: frozenset[int],
        group: int,
        record_request: RecordRequest,
        record_delivery: RecordDelivery,
    ) -> None:
        self.trial_id = trial_id
        self.policy = policy
        self.allowed_peers = allowed_peers
        self._record_request = record_request
        self._record_delivery = record_delivery
        self._requests = 0
        self._connections: dict[int, _Connection] = {}
        self._selector: selectors.BaseSelector | None = None
        self.path = directory / "delivery.sock"
        _check_private_directory(directory, group)
        self._listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self._listener.bind(str(self.path))
            # Only the owner and the shared group may connect (R41-10: an access-restricted socket per trial).
            os.chown(self.path, -1, group)
            os.chmod(self.path, 0o660)
            self._listener.listen(4)
            self._listener.setblocking(False)
        except OSError as err:
            self.close()
            raise DeliveryError(f"could not create the delivery socket at {self.path}: {err}") from err

    def register(self, selector: selectors.BaseSelector) -> None:
        self._selector = selector
        selector.register(self._listener, selectors.EVENT_READ, self._accept)

    def _accept(self, mask: int) -> None:
        try:
            sock, _ = self._listener.accept()
        except BlockingIOError:
            return
        sock.setblocking(False)
        try:
            peer: int | None = peer_uid(sock)
        except OSError:
            peer = None
        if peer is None or peer not in self.allowed_peers:
            # The connection itself is refused; record it as a rejected request so it is visible in evidence.
            self._requests += 1
            self._record_request(self._requests, None, RequestOutcome.REJECTED, "connection from an unpermitted peer", peer)
            sock.close()
            return
        connection = _Connection(sock, peer)
        self._connections[sock.fileno()] = connection
        assert self._selector is not None
        self._selector.register(sock, selectors.EVENT_READ, lambda m, c=connection: self._service(c, m))

    def _service(self, connection: _Connection, mask: int) -> None:
        if mask & selectors.EVENT_READ:
            try:
                chunk = connection.sock.recv(65536)
            except BlockingIOError:
                chunk = None
            except OSError:
                chunk = b""
            if chunk == b"":
                self._drop(connection)
                return
            if chunk:
                self._receive(connection, chunk)
        if mask & selectors.EVENT_WRITE:
            self._flush(connection)

    def _receive(self, connection: _Connection, chunk: bytes) -> None:
        connection.buffer += chunk
        while True:
            end = connection.buffer.find(b"\n")
            if end < 0:
                if len(connection.buffer) > MAX_REQUEST_BYTES:
                    connection.buffer.clear()
                    connection.discarding = True
                    self._answer(connection, self._malformed(connection, "request exceeds the size limit"))
                return
            line = bytes(connection.buffer[:end])
            del connection.buffer[: end + 1]
            if connection.discarding:
                connection.discarding = False  # the tail of an oversized request, already answered
                continue
            self._answer(connection, self._handle(connection, line))
            if connection.sock.fileno() < 0:
                return

    def _malformed(self, connection: _Connection, reason: str) -> dict[str, Any]:
        self._requests += 1
        self._record_request(self._requests, None, RequestOutcome.MALFORMED, reason, connection.peer)
        return {"ok": False, "error": reason}

    def _handle(self, connection: _Connection, line: bytes) -> dict[str, Any]:
        if len(line) > MAX_REQUEST_BYTES:
            return self._malformed(connection, "request exceeds the size limit")
        try:
            request = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            return self._malformed(connection, "not a JSON object")
        if not isinstance(request, dict) or request.get("v") != 1:
            return self._malformed(connection, "not a version 1 request object")
        if request.get("trial") != str(self.trial_id):
            return self._malformed(connection, "request is not bound to this socket's trial")
        op = request.get("op")
        if op == "list_tools" and set(request) == {"v", "trial", "op"}:
            self._requests += 1
            self._record_request(self._requests, "list_tools", RequestOutcome.ACCEPTED, None, connection.peer)
            return {"ok": True, "tools": [_TOOL_SCHEMAS[t] for t in self.policy.tools]}
        if op != "call" or set(request) != {"v", "trial", "op", "tool", "arguments"}:
            return self._malformed(connection, "unknown operation or unexpected fields")
        tool, arguments = request["tool"], request["arguments"]
        if not isinstance(tool, str) or not isinstance(arguments, dict):
            return self._malformed(connection, "tool must be a string and arguments an object")
        self._requests += 1
        number = self._requests
        outcome, reason, served = self.policy.call(tool, arguments)
        self._record_request(number, tool, outcome, reason, connection.peer)
        if not served:
            return {"ok": False, "error": reason or "refused"}
        try:
            text = "\n".join(s.content.decode("utf-8") for s in served)
        except UnicodeDecodeError:
            return {"ok": False, "error": "module is not UTF-8 text"}
        connection.pending.append((number, served))
        return {"ok": True, "text": text}

    def _answer(self, connection: _Connection, reply: dict[str, Any]) -> None:
        connection.outgoing += json.dumps(reply).encode() + b"\n"
        self._flush(connection)

    def _flush(self, connection: _Connection) -> None:
        while connection.outgoing:
            try:
                sent = connection.sock.send(connection.outgoing)
            except BlockingIOError:
                break
            except OSError:
                self._drop(connection)
                return
            del connection.outgoing[:sent]
        if not connection.outgoing:
            # Every byte of these answers reached the socket: the materials were served.
            for number, served in connection.pending:
                for item in served:
                    self._record_delivery(number, item)
            connection.pending.clear()
        if self._selector is not None and connection.sock.fileno() in self._connections:
            events = selectors.EVENT_READ | (selectors.EVENT_WRITE if connection.outgoing else 0)
            self._selector.modify(connection.sock, events, lambda m, c=connection: self._service(c, m))

    def _drop(self, connection: _Connection) -> None:
        fileno = connection.sock.fileno()
        if fileno in self._connections:
            del self._connections[fileno]
            if self._selector is not None:
                self._selector.unregister(connection.sock)
        connection.sock.close()

    def close(self) -> None:
        """Close every connection and remove the socket file (R41-10: removed when the trial terminates)."""
        for connection in list(self._connections.values()):
            self._drop(connection)
        if self._selector is not None:
            try:
                self._selector.unregister(self._listener)
            except (KeyError, ValueError):
                pass
        self._listener.close()
        self.path.unlink(missing_ok=True)


def _check_private_directory(directory: Path, group: int) -> None:
    """The socket's directory must be the operator's, shared only with the run group, and writable by no one else."""
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid():
        raise DeliveryError(f"delivery directory must be a directory owned by the runner: {directory}")
    if info.st_gid != group or info.st_mode & 0o027:
        raise DeliveryError(f"delivery directory must belong to the run group and be closed to others: {directory}")


def peer_uid(sock: socket.socket) -> int | None:
    """The connecting process's effective user ID, from the kernel; ``None`` where the platform cannot say."""
    if sys.platform.startswith("linux"):
        creds = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        _, uid, _ = struct.unpack("3i", creds)
        return int(uid)
    if sys.platform == "darwin":
        # struct xucred { u_int cr_version; uid_t cr_uid; short cr_ngroups; gid_t cr_groups[16]; }
        sol_local, local_peercred = 0, 0x001
        creds = sock.getsockopt(sol_local, local_peercred, 76)
        version, uid = struct.unpack_from("2I", creds)
        return int(uid) if version == 0 else None
    return None
