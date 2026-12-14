# Evaluation Recording

This document describes the engine delivered by [Issue #42](https://github.com/bdonaldharris/ThingAmaJig/issues/42), Slice C of [#30](https://github.com/bdonaldharris/ThingAmaJig/issues/30). It records how each trial was evaluated:

- deterministic check results;
- the independent review, its audit and adjudication;
- blinding and unblinding;
- each trial's evaluated outcome;
- per-arm and per-task summaries;
- whether each comparison may be reported.

It builds on the [definition and evidence store](definition-and-evidence-store.md) of Slice A and the [runner](runner-and-isolation.md) of Slice B. The methodology is the [accepted #29 record](../discovery/issue-029-reference-methodology-safety.md), items 5 to 8.

Nothing here runs a check, a reviewer or an agent. Check results arrive from a check runner, such as the engine's own [check execution](check-execution.md) (#49), and verdicts, audit findings and adjudications are entered by people. No trial has been evaluated.

## Decisions it implements

All are recorded on [#42](https://github.com/bdonaldharris/ThingAmaJig/issues/42#issuecomment-7620220628):

| Decision | Content |
| --- | --- |
| R42-1 | Evaluation recording, comparison eligibility, evidence integrity and the C9 summaries. Automated statistical analysis and Markdown reports are deferred. |
| R42-2 | Running the frozen check suite is a separate slice ([#49](https://github.com/bdonaldharris/ThingAmaJig/issues/49), [check execution](check-execution.md)). This slice records its results. |
| R42-3 | A full quality pass needs only the critical gates to pass. |
| R42-4 | A write-once evaluation plan fixes the audit size, seed and sample before any review. |
| R42-5 | When adjudication is triggered, and what an adjudicator may and may not do. |
| R42-6 | The engine detects arm cues in packets; a person redacts. |

## Modules

| Module | Responsibility |
| --- | --- |
| `thingamajig.evaluation` | The evaluation records and the `Evaluation` API: plan, check results, interventions, packets, verdicts, audit, adjudication and unblinding. |
| `thingamajig.blinding` | The arm cues a definition supplies, and finding them in packet files. |
| `thingamajig.outcomes` | Evaluated outcomes, summaries, comparison eligibility and the trial trace. These read the store and write nothing. |

None of them imports the runner, the launcher, the isolation checks or an adapter. A test confirms it, and another runs a whole evaluation with every way of starting a process disabled (#42 AC6). Research logic stays out of `cli.py` and `streamlit_app.py`.

## Records

Every record is under `experiments/<experiment_id>/evaluation/`. JSON records are written once, read back and verified. Logs are append-only. Raw content is stored under its SHA-256 in `blobs/` and checked on every read. Nothing is ever replaced. A later record never alters an earlier one.

| Record | File | Evidence class | Written by |
| --- | --- | --- | --- |
| Evaluation plan | `plan.json` | — | the operator, once, after the trials |
| Label mapping | `blinding/mapping.json` | — | with the plan, held apart |
| Check result | `checks/<trial_id>.jsonl` | direct observation | a check runner |
| Interventions report | `interventions/<trial_id>.json` | assertion (a human report) | the operator |
| Review packet | `packets/<label>/<pass>.json` | — | the operator |
| Reviewer verdict | `verdicts.jsonl` | assertion | from the reviewer |
| Audit finding | `audit.jsonl` | assertion | a human auditor |
| Adjudication | `adjudications.jsonl` | assertion | a human adjudicator |
| Unblinding | `unblinding.json` | — | the maintainer, once |

Check results and reviewer verdicts are separate records in separate files, each attributed to its evaluator (#42 AC1). Neither refers to the other, and neither changes the other.

## The evaluation plan (R42-4)

`Evaluation.create_plan(audit_size, audit_seed, check_time_limits, created_by)` is the first step. It is refused while any trial is `running`, and it can be written only once. It:

- gives every `completed` trial with captured output a random opaque label, such as `pkt-3fa2c1d9`;
- lists every other trial as excluded, with its state and why (#29 D8):
  - a `failed` trial counts as a quality failure without review;
  - a `cancelled` or `interrupted` trial is a missing outcome;
  - an `infrastructure-failed` trial is an attempt, not an outcome;
  - an unstarted trial, or a completed trial without output, has nothing to review;
- selects the audit sample: `audit_size` labels, drawn with `random.Random(audit_seed)` from the sorted labels;
- fixes each task's check time limit, in seconds ([R49-2](https://github.com/bdonaldharris/ThingAmaJig/issues/49#issuecomment-7697666621)). One limit per task applies to every arm. Every task with a trial needs one, a task the definition does not name is refused, and nothing can change a limit later or for one trial.

The audit size must be at least 1. The plan names labels only. The label-to-trial mapping is in `blinding/mapping.json`, which no packet includes.

## Check results (R42-2; R49-1 to R49-4)

Checks run after the plan, which fixes their time limit. `check_admission(trial_id, evaluator)` says whether a check may run for a trial, and with which frozen suite and time limit. `record_check(trial_id, ...)` records one result against the trial's captured output:
- the check's name and command, as an argument list;
- the frozen check suite's SHA-256;
- what the engine observed (`engine_observed`): each value, or why it is unavailable. A value is never inferred;
- where the suite's own reports are (`suite_reported`): its raw output, kept apart from what the engine observed;
- the plan's time limit, the elapsed time, and whether the check was stopped at the limit;
- its exit status and outcome, and, for an `error`, why the check gave no result;
- its raw output, stored as a blob;
- the isolation limits it ran under;
- its start and finish times, and the evaluator.

It is refused when:
- no evaluation plan is recorded, or the plan has no time limit for the trial's task;
- the trial has no captured output;
- the evaluator is not declared in the definition;
- the check suite is not the task's frozen one;
- the trial's blinded packet is already built, because the reviewer would never see a later result;
- the trial already has a `pass` or `fail` result. One suite is one check (R49-1). Only an `error` may be followed by another run;
- the outcome contradicts the exit status: a pass exits 0, a failure exits non-zero, and a check that could not run or exceeded its limit is an `error`, with a reason and no exit status.

A result is validated before its output is stored, so a refused result leaves nothing behind. The engine's [check execution](check-execution.md) writes these records. A result from a run done elsewhere can still be recorded, with the same fields and refusals.

## Packets and blinding (#29 D9; R42-6)

There are two review passes:

| Pass | Files | Judges | Blinding |
| --- | --- | --- | --- |
| `blinded` | `task.md`, `acceptance_criteria.md`, `clarifications.md` if any, `patch.diff`, `checks.json`, `check-<n>.out` | functional correctness, tests and documentation, scope and isolation | blinded |
| `evidence_role` | the same, plus `transcript.jsonl` | evidence and role boundaries | partially unblinded |

A packet record names its label, pass, task and rubric hash, and lists its files by hash. It names no trial and no arm. The patch comes from the masked workspace snapshot, so it carries no API key (R41-8). A blinded packet needs at least one check result.

**Cue detection.** `preview_packet(label, pass)` returns the packet's files and every arm cue found in them, without writing anything. The cues come from the definition:
- module ids and phase names;
- treatment material file names;
- the names `agent_selected` and `rule_based`;
- the delivery tools `get_module` and `enter_phase`;
- arm ids of at least three characters. A shorter id, such as `A`, would match almost any text.

A cue matches as a whole word, ignoring case.

**Limits of detection.**
- It cannot find a cue it was not given, such as a paraphrase.
- A module id that is a common word, such as `plan`, also matches ordinary text.

A finding is evidence for a person to judge, not a verdict.

**Redaction.** `build_packet(label, pass, redactions=...)` writes the packet once. A redaction is a person's replacement for one file, with their name and a note. The record keeps the original's hash, and the original stays in the store. After redaction, the cues found again are recorded as the packet's remaining leakage.

**What blinding does not protect.** The packet is what the reviewer sees. The store stays readable by the operator, including the mapping. Blinding protects the reviewer's judgment, not the store, and this limit is not claimed away.

## Verdicts, audit and adjudication

**Reviewer verdicts.** `record_verdict(label, pass, reviewer, verdicts, rationale, raw_output)` records the reviewer's one initial verdict on a built packet. Each verdict is `pass`, `fail` or `unknown`, and every dimension of the pass is required. The record keeps:
- the reviewer: the declared evaluator, the session's identity, the model and its version, the instructions' hash, its access, and its dependencies on the implementer setup (#29 D9);
- the rubric's hash, taken from the definition;
- the reviewer's raw output, as a blob;
- the blinding limits: the packet's remaining cue findings, any the caller adds, and, for the evidence-role pass, that the transcript can reveal the arm (#42 AC2).

A second initial verdict for the same label and pass is refused.

**Audit.** `record_audit(label, auditor, verdicts, rationale)` records a human audit of a label in the pre-selected sample, after its initial blinded verdict. A label outside the sample is refused, and so is a second audit.

**Adjudication triggers (R42-5).** `adjudication_triggers(label, pass)` lists every reason a verdict needs adjudication. Each trigger concerns one dimension:
- **check contradiction:** the reviewer passed functional correctness, but a recorded check failed. It concerns functional correctness, one trigger per failing check;
- **unknown verdict:** a dimension is `unknown`. It concerns that dimension;
- **audit disagreement:** the audit differs from the reviewer on a dimension. There is one trigger for each dimension that differs.

`pending_dimensions(label, pass)` gives the dimensions with a trigger no adjudication has resolved.

A check that could not run (`error`) is not a contradiction; it is missing evidence.

**Adjudication.** `record_adjudication(label, pass, adjudicator, dispositions, rationale, evidence, leakage)`:
- is refused when no trigger is pending, when no supporting evidence is given, and when it gives a disposition for a dimension with no pending trigger;
- records a final disposition for one or more dimensions, and resolves only the triggers that concern those dimensions. Any other trigger stays pending, so a disposition on one dimension can never clear a trigger on another;
- may leave a disposition `unknown` when the evidence is insufficient;
- is labelled `unblinded` if it is recorded after unblinding, and `blinded` before. Any leakage the adjudicator knows of is recorded with it.

An adjudication changes no check result, verdict or audit finding. A dimension's final verdict is the latest adjudicated disposition, or the reviewer's verdict. A trigger that arises later, such as a new audit disagreement, is pending again until it is adjudicated.

**Unblinding.** `unblind(unblinded_by, authority)` is refused until every planned label has its initial blinded verdict, and it can be recorded only once. `revealed_mapping()` is refused before then.

## Outcomes (R42-3; #29 D8)

`trial_outcomes(store, experiment_id)` derives each trial's outcome. Each critical gate's final verdict is recorded individually, beside the full-quality-pass outcome (#42 AC3):

| Trial | Full quality pass |
| --- | --- |
| reviewed, every critical gate passes | `pass` |
| reviewed, any critical gate fails | `fail` |
| reviewed, no critical gate fails, and one is unknown or awaits adjudication | `unknown` |
| `failed`: agent failure or timeout | `fail` (#29 D8) |
| `cancelled`, `interrupted`, unstarted, or not reviewed | `missing` |
| `infrastructure-failed` | an attempt; its replacement fills the slot |

A pending adjudication makes only the dimensions it concerns `unknown`; every other verdict of the pass stands. So a trigger on a reported dimension never changes the outcome, and a critical gate's failure is never hidden by a trigger on another dimension. Tests and documentation, and evidence and role boundaries, are reported and never change the outcome (R42-3). An unknown or missing outcome is never imputed. The best-case and worst-case sensitivity analyses #29 D8 requires are part of the deferred analysis (R42-1).

**Re-runs.** The only re-run is the replacement of an infrastructure-failed trial: a new trial, with lineage, in the same allocation slot (#29 D8, D15). The slot's counted trial is its latest attempt that is not an infrastructure failure. The trace shows both directions of the lineage. Re-evaluating stored evidence re-reads the store and gives the same answers. It never re-runs anything (#42 AC6).

## Summaries (C9)

`summarize(store, experiment_id)` returns, per arm and per arm and task:
- planned slots and attempts;
- counts by trial state;
- full-quality-pass counts: pass, fail, unknown and missing, where a slot with no counted trial is missing;
- each critical gate's and each reported dimension's verdict counts, with `not_assessed` for trials without a verdict;
- initial bytes, total delivered bytes and wall-clock seconds, one value per completed or failed trial;
- the reason for each missing or unknown slot.

It also gives the pooled, arm-blind full-pass counts (#29 D15, exit criterion 8), and each arm's median delivered bytes.

These are counts and values, not estimates. Nothing here computes an interval, a test or a non-inferiority decision (R42-1).

**Stages.** A summary covers one experiment, which has one stage. A Stage A summary is labelled `exploratory`, and a Stage B summary `confirmatory`. A trial whose stage differs from its experiment's is refused, and no function combines experiments, so Stage A and Stage B results are never combined (#29 D7; #42 AC5).

## Comparison eligibility (#42 AC4)

`comparison_eligibility(store, experiment_id)` covers the three predeclared contrasts (#29 D7):
- agent-selected against full;
- rule-based against full;
- rule-based against agent-selected.

A contrast may be reported only if none of these holds. Each one found is listed as a reason it is withheld:
- the stored definition lacks a margin or the decision rule;
- unblinding is not recorded;
- either arm has no evaluated (pass or fail) outcome;
- a counted `completed` or `failed` trial in either arm lacks a required observation (#29 item 5):
  - initial bytes: an initial delivery in the delivery log;
  - mediated delivered bytes, for arms B and C: a delivery log;
  - the patch: captured output;
  - check results, for a completed trial: a `pass` or `fail`. A trial whose only results are `error`s, such as timeouts, lacks them: missing evidence under #29 D8, never imputed (R49-2);
  - elapsed time: a `wall_clock_seconds` measurement with a value;
  - an interventions report, which may report none.

The label follows the stage. An eligible Stage A comparison is still exploratory.

## Tracing a trial (#42 AC7)

`trace_trial(store, experiment_id, trial_id)` follows one trial from its definition to its evaluated outcome:
- definition digest, stage, task, arm and allocation slot;
- lineage, in both directions, and states;
- deliveries, measurements and output;
- check results and the interventions report;
- label, packets, verdicts, audit and adjudications;
- unblinding and the outcome.

It lists every gap: a missing required observation, a missing plan, packet, verdict or audit, a pending adjudication, unblinding not yet recorded, and the outcome's own reasons. A trial with no gaps has an empty list.

## What this slice does not do

- **Run the frozen check suite.** [Check execution](check-execution.md) does that (#49).
- **Run or automate the reviewer.** The reviewer is an agent session a person runs outside the engine.
- **Compute intervals or decide non-inferiority, and write Markdown reports.** Both are deferred (R42-1).
- **Provide CLI or Streamlit views.** [#31](../interfaces.md) added them: `thingamajig eval` and the workbench.
- **Evaluate a trial.** No trial has been run or evaluated.
