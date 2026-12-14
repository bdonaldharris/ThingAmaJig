# Trial Runner, Isolation and Mediated Delivery

This document describes the engine delivered by [Issue #41](https://github.com/bdonaldharris/ThingAmaJig/issues/41), Slice B of [#30](https://github.com/bdonaldharris/ThingAmaJig/issues/30):

- the run-plan contract;
- the sequential runner;
- I-2 isolation and its verification;
- the Claude Code adapter;
- mediated guidance delivery;
- the protected-history checks.

It describes what is implemented. It builds on the [definition and evidence store](definition-and-evidence-store.md) of Slice A. The methodology is the [accepted #29 record](../discovery/issue-029-reference-methodology-safety.md). Setting up a host is in [operator setup](operator-setup.md).

The runner has not run a trial. Running one needs a maintainer-authorized run plan (R41-9). Demonstrating the adapter against Claude Code (#41's first acceptance criterion) needs its own authorization, because it invokes the agent.

## Decisions it implements

All are recorded on #41:

| Decision | Content |
| --- | --- |
| [R41-3, R41-4](https://github.com/bdonaldharris/ThingAmaJig/issues/41#issuecomment-7569054142) | Cancellation and duplicate starts; a synchronous runner owned by its caller, with all state in the store |
| [R41-5, R41-6](https://github.com/bdonaldharris/ThingAmaJig/issues/41#issuecomment-7569425312) | A Claude Code subprocess adapter; a harness-owned MCP stdio server per trial |
| [R41-7 to R41-9](https://github.com/bdonaldharris/ThingAmaJig/issues/41#issuecomment-7584712282) | Launching as the I-2 user through `sudo -n -u`; API-key authentication; the YAML run plan bound by SHA-256 |
| [R41-10](https://github.com/bdonaldharris/ThingAmaJig/issues/41#issuecomment-7584894889) | The stdio server is a thin relay to a runner-owned Unix socket |

## Modules

| Module | Responsibility |
| --- | --- |
| `thingamajig.runplan` | The run-plan contract, its digest check, and its comparison with the recorded experiment. |
| `thingamajig.runner` | `Runner.run`: gates, dispatch, supervision, stopping, cleanup and quarantine. |
| `thingamajig.isolation` | The launcher seam, `SudoLauncher`, I-2 probe checks, trusted-file checks and the process table. |
| `thingamajig.agent_launcher` | The trusted launcher script, run as the I-2 user. Standard library only. |
| `thingamajig.delivery` | The arm policy and the per-trial delivery socket. |
| `thingamajig.mcp_relay` | The MCP stdio relay that Claude Code starts. Standard library only. |
| `thingamajig.adapter` | The adapter boundary and `ApiKey`. |
| `thingamajig.claude_code` | The Claude Code adapter: its command line, and reading its stream-json output. |
| `thingamajig.protected` | Protected-ref and archive checks. |

None depends on the CLI or Streamlit. No dependency was added: the relay, the launcher and the socket use the standard library. The runner is single-threaded. One selector loop reads the agent's output and serves the delivery socket.

## The run plan (schema version 1)

A plan is YAML, validated like a definition: safe loading that refuses repeated keys, then strict Pydantic in JSON mode. Every field is required.

| Field | Contents |
| --- | --- |
| `schema_version` | `1` |
| `plan_id` | An identifier |
| `authorization` | A reference to the recorded maintainer authorization. Recorded as an operator assertion. |
| `experiment` | `experiment_id`, `definition_sha256`, and `materials`: every material key with its SHA-256, equal to the recorded manifest |
| `slots` | The authorized trial slots: `order`, `task` and `arm`, each equal to the experiment's allocation |
| `subject` | `repository` and `baseline_commit`, equal to the experiment's pinned baseline |
| `budgets` | `trial_time_seconds`, `max_turns` (or `null`), `max_attempts` (at least the number of slots), and `max_replacements` (at most 12) |
| `protected` | `repositories`, each with `url`, `exact`, and `refs` mapping each ref to its expected commit; `archives`, each with an HTTPS `url` and `sha256` |

**Authorization.** The operator passes the plan file and, separately, the SHA-256 of the plan the maintainer authorized. The runner checks the digest before it parses anything, so a modified plan is refused unread. The digest proves which plan runs. It does not prove that anyone authorized it: the run record names the authorization reference with `authorization_basis: operator-assertion` (R41-9). There is no signing and no authorization service.

**Consumed slots.** A slot is consumed once one of its trials has started and none is still `planned`. A plan that names a consumed slot is refused, so no slot runs twice. A trial that never started stays `planned`, and a later run of a plan naming that slot reuses it. That includes a replacement that was planned after an infrastructure failure but never dispatched, for example because the run was cancelled or its execution budget ran out. The later run dispatches the replacement, never the original, and the replacement counted toward D15's limits when it was planned.

**Budgets.** The effective time and turn limits are the smaller of the plan's and the definition's. `max_attempts` counts every dispatched attempt, replacements included. Replacements follow #29 D15: one per planned trial, only after an infrastructure failure before the agent started, and at most `min(max_replacements, 12)` across the experiment. When a budget is exhausted, the run stops and records an escalation. A quality failure is never retried.

## A run

`Runner.run(plan_path, authorized_sha256, key, cancel=...)` is a synchronous call. It holds the store's exclusive run lock (`<store>/run.lock`), so a second owner is refused at once. Each run is recorded under `<store>/runs/<uuid>/`: the exact plan bytes, a `run.json`, and an `events.jsonl`.

**Before any trial**, in order:

1. The digest and plan are checked. The plan must match the recorded experiment, and no slot may be consumed. A refusal raises `RunPlanError` before anything is recorded.
2. The run is recorded, with its isolation mechanism and limits, the adapter's capabilities, and the plan's budgets.
3. **No remaining I-2 process.** The process table must show no process of the I-2 user. A survivor of an earlier unconfirmed stop refuses every run until the operator contains it. A process table that cannot be read refuses the run too.
4. **I-2 preflight.** The launcher's `probe` runs as the I-2 user. It must report:
   - the configured user, with no root identity or group;
   - an environment with no credential-like variables;
   - no read or write access to the store, the plan file, or the configured protected paths. Each must exist, which the runner checks from the operator's side: a path behind a directory the I-2 user cannot search looks absent to the I-2 user, and counts as denied. A path the operator cannot find is refused as missing;
   - no write access to the workspaces root or the runtime root.
5. **Trusted files.** The launcher, the relay, the relay's Python and the agent executable must not be modifiable by the I-2 user anywhere along their paths. The launcher and the relay must also match the engine's packaged copies byte for byte.
6. **Protected history.** Every protected ref and archive must have its expected value.

A failed gate records `run_refused`, and no trial starts.

**Each trial**, one at a time:

1. It moves `planned` → `running`.
2. **Workspace.** A directory `<workspaces root>/<trial id>` is created, owned by the operator, group the run group, mode `2770`. The launcher extracts the baseline fixture into it as the I-2 user. Links and paths that leave the workspace are refused, and a fixture with a Git remote is refused.
3. **Isolation check.** A second probe confirms that the I-2 user can use its workspace, and cannot read the protected paths or write any other workspace.
4. **Delivery channel.** A runtime directory holds the MCP configuration and, for arms B and C, the delivery socket.
5. **Launch.** The agent starts through the launcher as the I-2 user. The launch header carries the API key, followed by the prompt: the arm's initial guidance, then the frozen task.
6. **Supervision.** The runtime's output is kept, redacted, in `transcript.jsonl`. The init event is checked (the session preflight). Tool results confirm deliveries. The time budget and cancellation are watched.
7. **Stop and settle.** The runner confirms that no process remains and closes and removes the socket. It then captures and verifies the trial's output, and only then deletes the workspace (see [Trial output](#trial-output)). After an unconfirmed stop, or an output that cannot be captured, it quarantines the workspace instead.
8. Its measurements are recorded, and it moves to exactly one terminal state.
9. The protected history is checked again, whatever the trial's outcome: after a completed or failed trial, and after one that halted or cancelled the run. If the runner itself fails after dispatching a trial, the check still runs before the failure propagates.

## Outcomes

| Trial ends because | State | The run |
| --- | --- | --- |
| The agent reported success and exited 0 | `completed` | continues |
| The agent reported an error, exited non-zero, or ran out of time | `failed` | continues; never retried |
| Workspace preparation or launch failed before the session started | `infrastructure-failed` | a replacement with lineage, within budget; otherwise it halts |
| The session preflight found contamination, or reported no session metadata | `infrastructure-failed` | halts; no replacement |
| Isolation or the delivery channel could not be verified | `infrastructure-failed` | halts |
| Cancellation, with the stop confirmed | `cancelled` | stops dispatching |
| Any stop that could not be confirmed | `interrupted` | the workspace is quarantined, and the run halts; no later run starts while an I-2 process remains |
| The trial's output could not be captured or verified | the trial's own outcome | the workspace is retained in quarantine, and the run halts |

A trial keeps its partial evidence on every path. Deliveries, runtime events, the transcript and measurements are written as they happen. Its output is captured after the stop, or retained with its workspace. Trials the run did not reach stay `planned`, and the run records each as `not_started`, including a replacement planned but not dispatched. The final `run_finished` event counts trials by state, with the number of attempts.

## Cancellation and stopping (R41-3)

`cancel` is a callable the caller supplies. The runner polls it between trials and during supervision. A cancellation is recorded as a request, and then:

1. No further trial is dispatched.
2. The agent is asked to stop with SIGTERM, which sudo relays.
3. After `stop_grace_seconds`, the runner escalates through the launcher's `kill` mode: SIGKILL to every process of the I-2 user. This is the bounded escalation policy the operator authorizes by installing the launcher.
4. The stop counts as confirmed only when the process table shows no remaining process of the I-2 user, and none from the agent's descendant tree. Claude Code's tool processes run in their own process groups, so process-group signals alone are not enough.

A confirmed stop makes the trial `cancelled`. An unconfirmed stop makes it `interrupted`. Its workspace is quarantined: set to mode `0700`, owned by the operator, so the I-2 user can no longer enter it. The run halts. No later run starts while any process of the I-2 user remains, so the operator contains or confirms the survivors first.

## Isolation: I-2 (R41-7)

The runner runs as the operator. It reaches the I-2 user only through `sudo -n -u <user> <launcher>`, and `-n` makes sudo fail rather than prompt. The launcher has six modes: `probe`, `prepare`, `run`, `export`, `clean` and `kill`.

In `run` mode, the launcher builds the agent's environment from scratch. That environment contains `PATH`, `HOME`, `USER`, `LOGNAME`, `LANG`, and only the allowed values from the launch header, which is `ANTHROPIC_API_KEY`. Nothing of the operator's environment is inherited, and sudo itself is started with a fixed minimal environment. The agent executable must be absolute and not modifiable by the I-2 user.

**I-2 is not a sandbox.** Each run record states its limits:
- it guards against accidents, not against adversarial code;
- OS-user separation is not complete isolation, because the host and other users' readable files are shared;
- the network is open;
- any process the agent starts can read its API key;
- stop confirmation covers only the I-2 user's processes on this host.

## Credentials (R41-8)

The API key reaches the engine as an `ApiKey`, which the caller acquires; acquisition is provider-specific and outside the engine. Its `repr` and `str` are redacted, and it cannot be pickled. The key travels only in the launch header on the launcher's stdin, then in the agent's environment. It is never on a command line, and never in the plan, the definition, the configuration or the store.

Everything kept from the agent's output is redacted first: the transcript, every detail derived from the stream, and the stderr tail. In the captured workspace snapshot, the key is overwritten in place with asterisks of the same length, so the archive stays valid; the patch is derived from the masked snapshot. A test plants a sentinel key, lets the fake agent print it, then scans every byte the store holds.

**Residual risk.** The agent, and any process it starts, can read the key from its environment. They could send it anywhere the network reaches. Use a dedicated, revocable key with bounded usage, and revoke it if a transcript shows it was printed.

## Trial output

A trial's output is the work the agent left in its workspace: a required measurement under #29 item 5, captured under capability C5. Item 9 sets the order: capture it, verify it, then delete the workspace.

After a confirmed stop, whatever the trial's outcome:

1. The launcher's `export` mode, run as the I-2 user, writes the workspace to a tar archive. Files are listed in a fixed order, and links are recorded, never followed. A workspace over 1 GiB is refused.
2. The runner compares the snapshot with the baseline fixture, reading both in memory and never extracting them. It lists the paths added, modified and deleted, and builds a patch: a unified diff of text files, naming each binary file that changed.
3. The store writes `output/workspace.tar`, `output/patch.diff` and `output/output.json` once, then reads them back and checks them against their SHA-256 digests. `output.json` is a direct observation, naming the baseline fixture's digest.
4. Only then is the workspace deleted.

An output that cannot be captured or verified is retained: the workspace is quarantined, the trial keeps its outcome, and the run halts. After an unconfirmed stop, the output stays in the quarantined workspace and is not captured, because a survivor could still change it. A trial whose agent never started has no output.

`EvidenceStore.output()` returns the record after checking both files against it. `output_file()` returns either file's exact bytes.

## Mediated delivery (R41-6, R41-10)

Claude Code starts the relay, `mcp_relay.py`, as its own child, so the relay runs as the I-2 user. It holds no guidance and writes no evidence. It answers MCP `initialize` and `ping` itself, and forwards `tools/list` and `tools/call` to the runner's per-trial socket.

The runner owns everything else:

| Arm | Tools | Served |
| --- | --- | --- |
| A, `full` | none; no MCP server is configured | nothing |
| B, `agent_selected` | `get_module(id)` | the named module |
| C, `rule_based` | `enter_phase(name)` | the modules of that phase, under the frozen phase rule |

**The socket boundary.**
- **Access.** The socket is created per trial at mode `0660`, with the run group, in an operator-owned directory closed to others. The kernel's peer credentials must name the I-2 user, so a connection from any other user is refused and recorded.
- **Binding.** Every request is bound to the socket's trial and arm, and treated as untrusted. That holds even if it did not come from the relay.
- **Validation.**
  - A request names a module id or a phase name, never a path. The bytes come from memory, loaded from the verified materials, so the socket exposes no filesystem access.
  - A request over 64 KiB, invalid JSON, a wrong trial ID, an unknown operation, or unexpected fields is answered as malformed.
  - A tool the arm does not permit, or an unknown module or phase, is rejected.
- **Removal.** The socket is removed when the trial settles.

**The delivery log** (`deliveries.jsonl`) is the direct observation of delivery (#29 C3). It records three kinds of event:

| Kind | When | Fields |
| --- | --- | --- |
| `request` | A request reached the socket | its number, tool, outcome (`accepted`, `repeated`, `rejected` or `malformed`), reason, and the peer's uid |
| `delivery` | A material was served: written in full to the prompt (`trigger: initial`) or to the socket (`agent_request` or `phase_rule:<name>`) | material key, SHA-256, size and time |
| `confirmation` | The runtime's own tool result showed the served text reaching the agent | the same fields, and the source |

`EvidenceStore.delivered_bytes` sums the `delivery` events each time it is asked. The total is never stored separately. Task materials are not guidance: their digests are recorded in a `task_supplied` runtime event.

## The Claude Code adapter (R41-5)

The adapter builds this command line:

```text
claude -p --output-format stream-json --verbose --no-session-persistence
  --model <frozen model> --strict-mcp-config --mcp-config <runtime dir>/mcp.json
  --bare                                     (or --disable-slash-commands --setting-sources project)
  [--max-turns <n>] --allowedTools <definition tool permissions> mcp__thingamajig__<arm tool>
```

`--bare` is the default (R41-8). Its behavior against the pinned version is checked in the AC1 demonstration, which needs its own authorization.

**Session preflight.** The init event must show all of these, or the trial ends `infrastructure-failed` and the run halts:
- the pinned runtime version and the frozen model;
- no skills and no plugins;
- exactly the arm's MCP server, connected, or none for Arm A;
- `apiKeySource: ANTHROPIC_API_KEY`;
- the trial workspace as the working directory.

The checked fields are recorded as a `session_preflight` runtime event, including the memory paths the runtime reports.

**Measurements**, each with its evidence class:

| Measurement | Class | Source |
| --- | --- | --- |
| `wall_clock_seconds` | `direct_observation` | the runner's monotonic clock |
| `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` | `assertion` | provider-reported usage in the result event |
| `cost_usd` | `estimate` | the list-price `total_cost_usd` |
| `runtime_duration_ms`, `runtime_duration_api_ms`, `runtime_num_turns` | `assertion` | the result event |
| `runtime_version`, `model` | `assertion` | the init event |
| `model_revision` | `unavailable` | Claude Code does not expose it |
| `output_changed_paths` | `direct_observation` | the trial output: paths added, modified or deleted against the baseline fixture |

A value that was not reported, such as all usage after a stop with no result event, is recorded as `unavailable` with a reason, never as zero.

## Protected history (R41-9)

Before the run and after every dispatched trial, whatever its outcome, `check_protected` compares:
- **each protected repository's refs**, read with `git ls-remote` with prompts and credential helpers disabled. With `exact: true`, a ref the plan does not list is also a change.
- **each archive's SHA-256**, downloaded over HTTPS with the standard library, up to 512 MiB.

There is no GitHub API client and no credential. A mismatch, an unreachable remote, or a failed download refuses the run before it starts. After a trial, it is recorded as an escalation and halts the run, including a run that was already cancelled or halted.

## Execution ownership (#31)

The runner keeps no state outside the store. A CLI can own it by calling `Runner.run` directly and wiring SIGINT to `cancel`. A separate owner process can call the same API. Either way, the store's run lock keeps one owner per store, and every state is read back from the store.

[R31-1](https://github.com/bdonaldharris/ThingAmaJig/issues/31#issuecomment-7699631739) chose the first: `thingamajig run` owns each run, and the Streamlit workbench only reads the store ([interfaces](../interfaces.md)).

## Testing

- **Unit and runner tests** run in CI. They use a fake launcher and a fake agent, `tests/fake_agent.py`. The fake agent emits Claude Code-shaped stream-json, and reaches the socket through the real relay. The tests cover:
  - each gate;
  - each terminal path;
  - replacement limits and budgets;
  - delivery logging and byte reconciliation;
  - direct-socket negative tests;
  - the credential sentinel scan;
  - ref checks against local bare repositories.
- **Host checks**, in `tests/test_i2_host.py`, run only on a host with a provisioned I-2 user. CI skips them, with the reason. They verify:
  - the launcher's trust;
  - the I-2 identity, environment and denied access;
  - that one workspace cannot write another.

  A manual run is recorded on the governing issue.
- **Platforms.** The behavior was verified on macOS with fakes, and in CI on Linux. Neither has been verified against a real I-2 user or a real agent. That waits for an operator-provisioned host and the separately authorized AC1 demonstration.
