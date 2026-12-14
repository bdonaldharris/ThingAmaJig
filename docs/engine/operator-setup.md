# Operator Setup for I-2 Trial Hosts

The [runner](runner-and-isolation.md) verifies a host before every run, and refuses to start when anything below is missing. It never provisions anything. Every step here is the operator's ([R41-7](https://github.com/bdonaldharris/ThingAmaJig/issues/41#issuecomment-7584712282)), done on the host that runs trials.

**I-2 is not a sandbox.** A dedicated low-privilege user guards against accidents, not against adversarial code. The network stays open, the host is shared, and any process the agent starts can read its API key.

## What to set up

| Item | Requirement |
| --- | --- |
| **The I-2 user** | A dedicated, unprivileged account, used for nothing else, such as `tj-agent`. It has no sudo rights, no Git remotes or credentials, no GitHub or push tokens, and no SSH keys. Its home holds no Claude Code configuration, skills, plugins or memory. |
| **The run group** | A group, such as `tj-run`, whose members are the operator and the I-2 user. The runner uses it to share each trial's workspace and delivery socket with the I-2 user, and nothing else. |
| **The launcher and relay** | Copy `src/thingamajig/agent_launcher.py` and `src/thingamajig/mcp_relay.py` unchanged into a directory owned by root, such as `/usr/local/libexec/thingamajig/`. Mode `0755` for the launcher, `0644` for the relay. The runner refuses copies that differ from the engine's packaged ones. |
| **Python and Claude Code** | Installed where the I-2 user cannot modify them. Claude Code is the version the experiment definition pins. The agent's `PATH` is the Claude Code executable's own directory followed by `/usr/bin:/bin:/usr/sbin:/sbin`, so anything Claude Code needs to start must be found there. |
| **The sudoers rule** | Lets the operator run only the launcher, as the I-2 user, without a password. No shell, no other command, no root. |
| **Directories** | The evidence store, the run plan, and the definition and its materials are in directories the I-2 user cannot read, such as an operator-only directory with mode `0700`. The runner confirms from the operator's side that each exists. The workspaces root and the runtime root are owned by the operator, group the run group, mode `0750`: the I-2 user can enter them but cannot create anything there. |
| **The API key** | A dedicated, revocable Anthropic API key, with bounded usage, supplied at each run (R41-8). Never in a file the I-2 user can read, never in the plan or configuration. |

## Example (Linux)

Adjust the names and paths. This is an example, not a script to run unread.

```sh
sudo useradd --create-home --shell /usr/sbin/nologin tj-agent
sudo groupadd tj-run
sudo usermod -aG tj-run tj-agent
sudo usermod -aG tj-run "$USER"

sudo install -d -o root -g root -m 0755 /usr/local/libexec/thingamajig
sudo install -o root -g root -m 0755 src/thingamajig/agent_launcher.py /usr/local/libexec/thingamajig/
sudo install -o root -g root -m 0644 src/thingamajig/mcp_relay.py /usr/local/libexec/thingamajig/

install -d -m 0750 -g tj-run /srv/thingamajig/workspaces /srv/thingamajig/run
install -d -m 0700 /srv/thingamajig/store
```

The sudoers rule, edited with `sudo visudo -f /etc/sudoers.d/thingamajig`:

```text
operator ALL=(tj-agent) NOPASSWD: /usr/local/libexec/thingamajig/agent_launcher.py
```

The launcher's first line, `#!/usr/bin/env python3`, must resolve to a trusted Python 3.12 or later under sudo's `secure_path`. Do not edit the installed launcher: the runner refuses any copy that differs from the engine's. Adjust `secure_path` instead, if needed.

On macOS, create the user and group with `sysadminctl` and `dseditgroup`, and use the same layout. A new directory takes its parent's group on macOS; the runner sets the group of everything it creates.

Keep the runtime root's path short, such as `/srv/thingamajig/run`. A Unix socket path is limited to about 104 bytes on macOS and 108 on Linux.

## Runner configuration

`RunnerConfig` names what the operator set up:

| Field | Example |
| --- | --- |
| `workspaces_root` | `/srv/thingamajig/workspaces` |
| `runtime_root` | `/srv/thingamajig/run` |
| `run_group` | the gid of `tj-run` |
| `i2_uid` | the uid of `tj-agent` |
| `launcher_path` | `/usr/local/libexec/thingamajig/agent_launcher.py` |
| `relay_python` | `/usr/bin/python3` |
| `relay_path` | `/usr/local/libexec/thingamajig/mcp_relay.py` |
| `protected_paths` | the definition's directory, and anything else the agent must not read |

`SudoLauncher("tj-agent", launcher_path)` is the launcher. `ClaudeCodeAdapter(<claude executable>)` is the adapter.

## The host file (#31)

The CLI reads the same values from the operator's host file, passed as `--host` to `thingamajig run` and `thingamajig check` ([R31-3](https://github.com/bdonaldharris/ThingAmaJig/issues/31#issuecomment-7699631739)). It is strict YAML: an unknown key, a repeated key, a relative path or a missing field is refused. It holds no credential, and has no field for one: the agent's API key is read at a hidden prompt when a run starts.

```yaml
schema_version: 1
i2_user: tj-agent
i2_uid: 1501                      # the uid of tj-agent
run_group: 1502                   # the gid of tj-run
workspaces_root: /srv/thingamajig/workspaces
runtime_root: /srv/thingamajig/run
launcher_path: /usr/local/libexec/thingamajig/agent_launcher.py
relay_python: /usr/bin/python3
relay_path: /usr/local/libexec/thingamajig/mcp_relay.py
agent_executable: /usr/local/bin/claude
agent_bare: true                  # optional: --bare, or false for --disable-slash-commands --setting-sources project
check_shell: /bin/sh              # optional
protected_paths:                  # optional
  - /srv/thingamajig/definitions
stop_grace_seconds: 10            # optional
stop_confirm_seconds: 10          # optional
```

The engine verifies the host this file describes before every run and check, and refuses if it does not match.

## Check execution

[Check execution](check-execution.md) (#49) uses the same host, launcher and directories. `CheckConfig` takes the same `workspaces_root`, `runtime_root`, `run_group`, `i2_uid`, `launcher_path` and `protected_paths`, plus the shell that runs the suite (default `/bin/sh`), which must be installed where the I-2 user cannot modify it. It needs no new mode, sudoers rule or API key.

A check suite runs as the I-2 user and is designed to run offline ([R49-4](https://github.com/bdonaldharris/ThingAmaJig/issues/49#issuecomment-7697666621)). The tools and dependencies a suite uses must already be installed on the host, reachable from `/usr/bin:/bin:/usr/sbin:/sbin`, and runnable by the I-2 user. That is part of preparing each experiment, not a host requirement of the engine. The network is not restricted under I-2, and offline running is not verified.

## Checking the host

Before any authorized run, run the host checks. They start no agent:

```sh
THINGAMAJIG_I2_USER=tj-agent \
THINGAMAJIG_I2_LAUNCHER=/usr/local/libexec/thingamajig/agent_launcher.py \
THINGAMAJIG_I2_WORKSPACES=/srv/thingamajig/workspaces \
THINGAMAJIG_I2_PROTECTED=/srv/thingamajig/store \
uv run --locked pytest tests/test_i2_host.py
```

Record the result on the governing issue. The runner repeats its own checks at every run, and refuses to start if any fails.

After a trial whose stop could not be confirmed, the runner refuses every run while any process of the I-2 user remains. Find and stop those processes, for example with `ps -U tj-agent`, before the next run. The interrupted trial's workspace stays quarantined, mode `0700`, for inspection.
