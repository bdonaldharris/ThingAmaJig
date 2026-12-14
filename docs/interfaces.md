# The CLI and the Workbench (#31)

The CLI and the Streamlit workbench work over the same engine and the same evidence store. Neither holds research logic: each command or page calls an engine operation or reads a view from `thingamajig.views`, and formats the result. For the same recorded run, both show the same run identity, status, events, evidence and assessment.

The decisions behind them are [R31-1 to R31-4](https://github.com/bdonaldharris/ThingAmaJig/issues/31#issuecomment-7699631739).

## Who owns a run (R31-1)

- **Only `thingamajig run` starts a run.** The run belongs to that process: it calls `Runner.run` synchronously (R41-4) and ends when the command ends.
- **Ctrl-C requests a stop.** The runner records the request, stops dispatching, and asks the agent to stop (R41-3). Each trial's outcome is reported separately: `cancelled` once its stop is confirmed, `interrupted` if it is not. A stop request is never shown as the stop itself.
- **The workbench only reads.** It offers no start, stop or write action. Refreshing or closing the page cannot affect a run, and a page shows the store as it is each time it renders.
- **A repeated start creates no second trial.** The runner refuses a plan whose slots an earlier start consumed (R41-3), and the workbench has no start to repeat. A deliberate new run needs a new, authorized plan.
- **A crash is not a browser close.** If the `run` process or its machine stops, the run has no recorded finish. Its status is then `unknown`, and the next run is refused while any process of the I-2 user remains (#41).

## The CLI

```sh
thingamajig validate DEFINITION                    # the engine's errors; records nothing
thingamajig init STORE                             # a new, empty store, outside any Git working tree
thingamajig record --store STORE DEFINITION        # record an experiment and its materials
thingamajig run --store STORE --host HOST --plan PLAN --sha256 DIGEST
thingamajig status --store STORE [RUN_ID]          # experiments and runs, or one run in full
thingamajig trial --store STORE EXPERIMENT TRIAL   # one trial, from definition to outcome
thingamajig compare --store STORE EXPERIMENT       # trials, summaries and comparison eligibility
thingamajig check --store STORE --host HOST EXPERIMENT TRIAL --evaluator ROLE NAME VERSION
thingamajig eval STEP ...                          # the evaluation workflow
```

`status`, `trial`, `compare`, `validate` and `eval status` take `--json` to print the view as JSON.

**Exit codes:**
- 0: the command did what it was asked.
- 1: the engine or the input refused it. The reason is on standard error, in the engine's words.
- 2: a usage error.
- 3: a run or a check was recorded, but did not end in success. That covers a run that was halted, cancelled or refused, and a check that failed or could not run.

### Starting a run

`run` loads the host file and the plan, and refuses the plan unless its bytes have the authorized digest. Then it:

1. states which plan and slots will run, and that an agent will be invoked as the I-2 user, possibly at a cost;
2. asks you to type `start`, unless `--yes` is given;
3. reads the agent's API key at a hidden prompt (R31-2).

The key is never read from an argument, a file or the environment, and never enters the CLI's environment. Without an interactive terminal, `run` refuses to start before asking for anything. The engine then passes the key only to the agent's environment (R41-8).

At the end, `run` prints the run identity and each slot's trial and state, including any slot that was not started.

### The evaluation workflow (R31-4)

| Step | What it records |
| --- | --- |
| `eval plan EXPERIMENT --audit-size N --audit-seed N --time-limit TASK=SECONDS --by NAME` | the evaluation plan: labels, exclusions, the audit sample and one check time limit per task |
| `eval interventions EXPERIMENT TRIAL --by NAME [--intervention TEXT ...]` | the interventions reported for a trial; none when no `--intervention` is given |
| `check EXPERIMENT TRIAL --evaluator ROLE NAME VERSION` | one run of the trial's frozen check suite, as the I-2 user, through `CheckRunner`. No agent is invoked |
| `eval packet EXPERIMENT LABEL --pass PASS --preview` | nothing. It lists the packet's files and cue findings |
| `eval packet EXPERIMENT LABEL --pass PASS --build [--redactions FILE]` | the packet, once, with any redactions |
| `eval packet EXPERIMENT LABEL --pass PASS --export DIR` | nothing. It writes the built packet's files into a new directory for the reviewer |
| `eval verdict EXPERIMENT LABEL --pass PASS --input FILE` | the reviewer's initial verdict |
| `eval audit EXPERIMENT LABEL --input FILE` | a human audit of a label in the sample |
| `eval adjudicate EXPERIMENT LABEL --pass PASS --input FILE` | a human adjudication of pending triggers |
| `eval unblind EXPERIMENT --by NAME --authority DECISION` | unblinding, once every initial verdict is recorded |
| `eval status EXPERIMENT` | nothing. It shows the plan and each label's progress |

`PASS` is `blinded` or `evidence_role`.

The engine enforces the order and every rule ([evaluation](engine/evaluation.md)). The CLI states the engine's refusal.

The input files are small YAML files, validated strictly. A path inside one is relative to the file's directory:

```yaml
# verdict file
schema_version: 1
reviewer:
  evaluator: {role: reviewer, name: review-agent, version: "2"}
  identity: review-session-1
  model: model-y
  model_version: "2026-01"
  instructions_sha256: <64 hex>
  access: the packet files only
  dependencies: none on the implementer setup
verdicts: {functional_correctness: pass, tests_and_documentation: pass, scope_and_isolation: unknown}
rationale: judged from the packet
raw_output: reviewer-output.txt
blinding_limits: []          # optional
```

```yaml
# audit file
schema_version: 1
auditor: auditor-1
verdicts: {functional_correctness: pass, tests_and_documentation: pass, scope_and_isolation: pass}
rationale: agrees with the reviewer
```

```yaml
# adjudication file
schema_version: 1
adjudicator: lead
dispositions: {scope_and_isolation: pass}
rationale: the diff stays in scope
evidence: [patch.diff]
leakage: []                  # optional
```

```yaml
# redactions file
schema_version: 1
redactions:
  - {file: transcript.jsonl, replacement: transcript-redacted.jsonl, redacted_by: operator, note: removes the arm name}
```

Replay and rerun are not offered (R31-4).

## The workbench

```sh
uv run --locked streamlit run streamlit_app.py -- --store /srv/thingamajig/store
```

You can also enter the store's path on the page. The workbench shows:

- the validation of a definition file, with every problem the engine names;
- experiments and runs;
- a run's status, reason, stop requests, trials and events, and its record: the plan digest, authorization, isolation and adapter;
- a trial's:
  - state history;
  - measurements, each with its evidence class;
  - delivered guidance;
  - checks and interventions;
  - verdicts;
  - gaps and output;
- each predeclared comparison, with every reason it is withheld;
- per-arm summaries and the evaluation's progress.

## What the views show and withhold

- **Run status.**
  - A run's status is what its last recorded event says: `completed`, `halted`, `cancelled` or `refused`.
  - A run with no recorded finish is `unknown`. The engine records no heartbeat, so a run still in progress looks the same as one whose owner ended without recording a finish. Its last event's time is shown.
  - A failed, interrupted or uncertain run or trial is never shown as success.
- **Measurements.** Each measurement keeps its evidence class: direct observation, assertion, estimate, proxy or unavailable. An unavailable value is shown as unavailable, with its reason, and nothing is filled in.
- **Before unblinding is recorded,** no value the views show next to a trial or an arm depends on the label, the audit sample, packets, verdicts, audits or adjudications (#29 D9). Shown there, any of them would reveal which trial a label stands for, or what its reviewer decided. The views withhold:
  - a trial's packet label;
  - its verdicts, gates, full-pass outcome and outcome reasons, and the per-arm pass counts;
  - a trial's evaluation gaps: audit selection, packet and verdict progress, and pending adjudication. They are reduced to one statement that evaluation progress is withheld;
  - in the per-arm and per-task `missing` lists, every slot whose outcome comes from verdicts. Those slots are reduced to one statement;
  - in a comparison's reasons, whether an arm "has no evaluated outcome", when any of its trials is evaluated from verdicts. That reason is reduced to one statement, which appears whether or not the reason holds.

  The views still show gaps that come from the run's own evidence: a missing observation, a trial's state, no evaluation plan, or no packet for a trial the plan excluded. The evaluation view shows each label's progress, without trials. After unblinding, the views show the engine's gaps, lists and reasons in full.
- **Limit: withholding is not protection.** The store, including the label mapping, stays readable by the operator. An operator who combines a trial's check results with a label's pending triggers in the evaluation view can still infer links.
- **Comparisons** are the predeclared contrasts (#29 D7). Each one is withheld, with every reason, until its preconditions hold. No interval or test is computed (R42-1), so no chart is drawn.
- **Secrets.** Credentials are redacted when the engine captures evidence (R41-8). The views show what the store holds.

## Testing

- `tests/test_cli.py` covers each command's exit codes and error output. Runs use the fake launcher and fake agent from the runner tests. They show:
  - an invalid definition or plan creates no run;
  - a repeated start creates no second trial;
  - without a terminal, a run is refused before any prompt;
  - the key reaches no output, argument or record;
  - Ctrl-C is a recorded request, reported apart from the outcome.
- `tests/test_views.py` checks that, before unblinding, the trial and experiment views do not change as packets, verdicts, audits and adjudication triggers are recorded, and never name a label or an evaluation-derived gap. It also checks that after unblinding they show the engine's full gaps and reasons.
- `tests/test_interfaces.py` runs the CLI as a process, and the workbench under AppTest:
  - against a store a fake-agent run wrote through the real engine, the workbench shows what the CLI's `--json` views report;
  - against stand-in views, it shows halted, cancelled and unknown runs as they were recorded;
  - the workbench has no buttons.
- A real browser check is recorded with the implementation on #31: reload the page and close it.
