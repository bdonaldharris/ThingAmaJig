# Check Execution

This document describes the engine delivered by [Issue #49](https://github.com/bdonaldharris/ThingAmaJig/issues/49), Slice D of [#30](https://github.com/bdonaldharris/ThingAmaJig/issues/30). The engine runs a task's frozen check suite against one completed trial's stored output, in a new I-2 workspace, and records the result through [evaluation recording](evaluation.md).

It builds on the [runner's I-2 isolation and launcher](runner-and-isolation.md) of Slice B, and on the evaluation records of Slice C. The methodology is the [accepted #29 record](../discovery/issue-029-reference-methodology-safety.md). Host setup is in [operator setup](operator-setup.md).

No check suite has been run on an I-2 host. Doing so needs its own maintainer authorization. The tests use a stand-in for the launcher.

## Decisions it implements

| Decision | Content |
| --- | --- |
| [R42-2](https://github.com/bdonaldharris/ThingAmaJig/issues/42#issuecomment-7620220628) | Run the frozen suite against a new, isolated workspace built from the stored trial snapshot, under the I-2 identity, with no agent or operator credential. Preserve the snapshot, protect the suite from the evaluated code, keep results apart from reviewer judgments, and never invoke the agent. |
| [R49-1](https://github.com/bdonaldharris/ThingAmaJig/issues/49#issuecomment-7697666621) | One check per suite. The suite file's exit status decides the outcome, and its full output is kept. |
| R49-2 | Each task's time limit is fixed in the write-once evaluation plan. A check over the limit is stopped and recorded as an error, not as a functional failure. No per-trial overrides. |
| R49-3 | Record what the engine observes, apart from the versions the suite reports in its own output. Record an unavailable value as unavailable. |
| R49-4 | Keep I-2. Suites are designed to run offline. Record that the network is not restricted, and never present offline running as enforced. |

## Module

`thingamajig.checks` provides `CheckRunner`, `CheckConfig`, `CheckExecutionError` and `CHECK_LIMITS`. It imports the launcher interface and isolation checks from `thingamajig.isolation`. It never imports the runner, the adapter, the Claude Code adapter or the MCP relay, and a test confirms it.

## Running a check

```python
runner = CheckRunner(store, SudoLauncher("tj-agent", launcher_path), config, processes=PsProcessTable())
result = runner.run(experiment_id, trial_id, evaluator=EvaluatorRef(role="checks", name="check-runner", version="1"))
```

`CheckConfig` uses the same host paths as `RunnerConfig`: `workspaces_root`, `runtime_root`, `run_group`, `i2_uid` and `launcher_path`, plus `shell` (default `/bin/sh`) and `protected_paths`.

For one trial, `run`:

1. **Holds the store's run lock.** Checks run as the same I-2 user as trials, and stopping a check stops every I-2 process. A check never overlaps a run (R41-3).
2. **Takes the trial's admission** from the evaluation plan: its task, frozen suite and time limit. A refused admission raises `CheckExecutionError` and records nothing. See [evaluation recording](evaluation.md#check-results-r42-2-r49-1-to-r49-4) for the refusals.
3. **Verifies the host:**
   - no I-2 process remains;
   - the I-2 identity holds, with no credential-like variables in its environment;
   - the I-2 user cannot reach the store or the protected paths, and cannot write to the workspaces or runtime root;
   - the installed launcher matches the engine's packaged copy;
   - the shell is not modifiable by the I-2 user.
4. **Builds a new workspace** from the stored `workspace.tar`, through the launcher's `prepare` mode, as the I-2 user. The workspace and runtime directory names are random, and name no trial.
5. **Places a copy of the frozen suite** in the runtime root, then verifies that:
   - the I-2 user can read the copy;
   - the I-2 user can modify neither the copy nor its directory;
   - the copy matches the task's `check_suite` SHA-256.
6. **Runs `<shell> <suite>`** in the workspace as the I-2 user, through the launcher's `run` mode, with an empty header. The launcher's clean environment holds no credential. Standard output and error are kept together as the raw output. It is read as it arrives, and at most 16 MiB is kept; the rest is counted and discarded, and the cut is stated in the output. So a suite's output cannot exhaust the engine before its time limit.
7. **Stops and cleans up.** It confirms that every I-2 process has stopped, then removes the workspace and the suite copy. After a timeout, the stop and its confirmation are bounded by `stop_confirm_seconds`, even when the stop fails: the engine never waits for a suite to end on its own.
8. **Confirms the stored snapshot is unchanged,** then records one `CheckResult`.

## Outcomes

| What happened | Outcome |
| --- | --- |
| The suite exited 0 | `pass` |
| The suite exited non-zero | `fail`, with its exit status |
| The suite ran past the plan's time limit | `error`, stopped, `timed_out: true`, with the limit and the elapsed time |
| The host could not be verified, or the workspace could not be built | `error`, with the reason, and the suite never started |
| The suite ran past its time limit, and its stop failed or could not be confirmed | `error`, `timed_out: true`, stating that the stop could not be confirmed, and why |
| The suite was ended by a signal, or a process it started could not be stopped | `error`, with the reason |
| The stored snapshot changed | `error`, with the reason |

An `error` is missing evidence, not a functional failure (R49-2). It triggers no adjudication. A trial whose only check results are errors lacks check results for comparison eligibility, under #29 D8, and its trace says so. After an error, the check may be run again. After a `pass` or `fail`, it is not run again.

If the workspace or the suite copy cannot be removed afterward, the result is still recorded, and `run` raises `CheckExecutionError` so the operator removes what remains.

## What a result records

- **The time limit** comes from the plan, never the caller. The elapsed time is measured from the launch.
- **Engine-observed metadata** (`engine_observed`) records each value with its value, or the reason it is unavailable:
  - the ThingAmaJig engine version;
  - the launcher and check suite SHA-256;
  - the shell's path and its own version report. The shell is run for that report only after the host check has verified it, and before the suite runs. When the host check fails, the shell is never run, and its version is recorded as unavailable. Many shells, such as `dash`, report no version, and that is recorded as unavailable too;
  - the host OS and architecture;
  - the Python and Pydantic versions.
- **Suite-reported metadata** stays in the raw output. The suite is required to print the versions of the tools it uses (R49-3). `suite_reported` states that those are the suite's own reports, not verified by the engine.
- **Isolation limits** (`isolation_limits`) are `CHECK_LIMITS`, stated on every result:
  - I-2 is not a sandbox;
  - network access is not technically restricted, and offline running is required but neither enforced nor verified;
  - the same network conditions apply to every arm;
  - the host is shared;
  - no credential was supplied.

## Writing a check suite

A suite is one file, run by the shell from the root of the trial's workspace:
- **Exit status:** exit 0 when the work passes, and non-zero when it fails.
- **Offline (R49-4):** use only tools and dependencies already provisioned on the host, and local fixtures. Do not reach external services or download anything. Document any known network-dependent behavior with the suite.
- **Versions (R49-3):** print the version of each tool the suite uses.
- **Workspace only:** do not rely on a home directory, credentials or anything outside the workspace.
- **Calibration (#29 item 3):** the baseline fails and a reference solution passes.

## Limits

- **I-2 is not a sandbox (#29 D10).** The check runs the trial's code as the I-2 user, which guards against accidents, not adversarial code.
- **The network is open.** Enforced network isolation is revisited under #29 D17 before Stage B. If it proves necessary for safe execution, stop and escalate (R49-4).
- **The shared host.** The host and its other users' readable files are shared (R41-7).

## What this slice does not do

- run any trial, check suite or agent on a real host;
- add network controls, containers or provisioning;
- support several named checks per suite, or a suite manifest;
- provide CLI or Streamlit views. [#31](../interfaces.md) added them, with `thingamajig check`.
