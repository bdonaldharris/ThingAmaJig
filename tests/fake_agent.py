"""A stand-in for Claude Code in runner tests. Never a real agent: it follows a scenario file.

It reads the launch header and prompt from stdin, emits stream-json events like Claude Code's, and reaches the
runner's delivery socket the way Claude Code would: by starting the configured MCP relay and calling its tools.

    fake_agent.py <scenario.json> <workspace> <claude args...>
"""

import json
import os
import signal
import subprocess
import sys
import time


def emit(event):
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


def read_header():
    data = bytearray()
    while (byte := os.read(0, 1)) not in (b"", b"\n"):
        data += byte
    return json.loads(data or b"{}")


def main():
    with open(sys.argv[1]) as handle:
        scenario = json.load(handle)
    workspace, args = sys.argv[2], sys.argv[3:]
    os.chdir(workspace)
    header = read_header()
    key = header.get("env", {}).get("ANTHROPIC_API_KEY", "")
    prompt = sys.stdin.buffer.read()
    if scenario.get("pidfile"):
        with open(scenario["pidfile"], "a") as handle:
            handle.write(f"{os.getpid()}\n")
    if scenario.get("ignore_term"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    if scenario.get("prompt_file"):
        with open(scenario["prompt_file"], "wb") as handle:
            handle.write(prompt)

    def arg(name):
        return args[args.index(name) + 1]

    with open(arg("--mcp-config")) as handle:
        config = json.load(handle)
    init = {
        "type": "system",
        "subtype": "init",
        "claude_code_version": "1.0.0",
        "model": arg("--model"),
        "skills": [],
        "plugins": [],
        "mcp_servers": [{"name": name, "status": "connected"} for name in config["mcpServers"]],
        "apiKeySource": "ANTHROPIC_API_KEY" if key else "none",
        "cwd": os.path.realpath(os.getcwd()),
        "tools": ["Read"],
        "memory_paths": None,
        "permissionMode": "default",
    }
    init.update(scenario.get("init", {}))
    if not scenario.get("no_init"):
        emit(init)
    if scenario.get("leak"):
        emit({"type": "assistant", "message": {"content": [{"type": "text", "text": f"the key is {key}"}]}})
        sys.stderr.write(f"stderr: {key}\n")
        sys.stderr.flush()
    if scenario.get("write_file"):
        with open("output.txt", "w") as handle:
            handle.write("work")
    for name, content in scenario.get("write_files", {}).items():
        os.makedirs(os.path.dirname(name) or ".", exist_ok=True)
        with open(name, "w") as handle:
            handle.write(content)
    for name in scenario.get("delete_files", []):
        os.unlink(name)

    relay = None
    for number, (tool, arguments) in enumerate(scenario.get("calls", []), start=1):
        if relay is None:
            server = config["mcpServers"]["thingamajig"]
            relay = subprocess.Popen([server["command"], *server["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            relay.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}}).encode() + b"\n")
            relay.stdin.flush()
            relay.stdout.readline()
        use_id = f"toolu_{number}"
        emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": use_id, "name": f"mcp__thingamajig__{tool}", "input": arguments}]}})
        request = {"jsonrpc": "2.0", "id": number, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
        relay.stdin.write(json.dumps(request).encode() + b"\n")
        relay.stdin.flush()
        reply = json.loads(relay.stdout.readline())
        text = "".join(item["text"] for item in reply["result"]["content"])
        emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": use_id, "content": [{"type": "text", "text": text}]}]}})
    if relay is not None:
        relay.stdin.close()
        relay.wait()

    time.sleep(scenario.get("sleep", 0))
    code = scenario.get("exit", 0)
    if scenario.get("result", True):
        emit(
            {
                "type": "result",
                "subtype": "success" if code == 0 else "error_during_execution",
                "is_error": code != 0,
                "usage": {"input_tokens": 10, "output_tokens": 20, "cache_creation_input_tokens": 30, "cache_read_input_tokens": 40},
                "total_cost_usd": 0.125,
                "duration_ms": 100,
                "duration_api_ms": 80,
                "num_turns": 3,
            }
        )
    sys.exit(code)


if __name__ == "__main__":
    main()
