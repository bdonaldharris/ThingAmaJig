# Readiness Record: the Reference Skill-Loading Harness

- Governing issue: [#32 Functional readiness and reference experiment](https://github.com/bdonaldharris/ThingAmaJig/issues/32)
- Authorization: the maintainer's decisions [R32-1 to R32-10](https://github.com/bdonaldharris/ThingAmaJig/issues/32#issuecomment-7708897889), and [R32-11 and R32-12](https://github.com/bdonaldharris/ThingAmaJig/issues/32#issuecomment-7709978269)
- Status: **Template; infrastructure stage (R32-11).** This revision delivers the verification infrastructure, the fixture and this record's structure, for review and integration before anything runs on the host. No agent session has run, and every evidence section below is **pending host execution**. The evidence, this record completed from it, the research review and the readiness decision follow in a later PR under #32, with its own review. No readiness decision has been made.

**Classification.** Everything this record reports is **harness readiness evidence, not experimental evidence**. It is not a feasibility result, a pilot rerun, or evidence about any skill-loading method. Its completion authorizes neither Stage A nor Stage B (R32-1). A trial here is a check that the harness works; its outcome says nothing about the arm it ran.

## How to read this record

Each section states what it checks, how, and its result. A result is one of: **verified** (with a link to its evidence), **not verified** (with the reason), or **pending host execution**. Nothing is reported as verified from design or from tests alone: tests are cited as supporting evidence, never as the in-practice check an acceptance criterion asks for.

The procedure is the [runbook](../../readiness/runbook.md). The infrastructure is in [readiness/](../../readiness/README.md).

## 1. Revisions and environment (#32 AC1)

| Item | Revision |
| --- | --- |
| Methodology (#29) | `a15747d` (PR #39), accepted under [D13](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7567046599) |
| Engine (#30) | Slices #40 (PR #43, `237777d`), #41 (PR #45, `d1427b9`), #42 (PR #48, `dd6dd13`) and #49 (PR #51, `f604a43`); [#30 acceptance](https://github.com/bdonaldharris/ThingAmaJig/issues/30#issuecomment-7708907385), which carries #41 AC1 and #30's real-agent trace criterion into #32 |
| Interfaces (#31) | PR #52, merged at `f0b39980bdf726957355a89e0f6a3c017deecca6` |
| Harness under verification | The `main` revision that integrates this infrastructure (R32-11), which includes `f0b3998`. The runs record its exact commit. |

**Environment** (pending host execution): a headless Ubuntu Linux VM (R32-3). To record: the OS release and kernel, Python, the installed Claude Code version and its digest, the trial and reviewer models as the init events report them, the host checks' result, and the reviewer preflight result. `readiness/fixture/conditions.yaml` holds the pinned values, which the maintainer confirms before any session.

## 2. The fixture (R32-5)

A synthetic project, `tally`, and synthetic guidance written for this verification only. It is not a research subject, is unrelated to Testbed Issue #14 and to every task defined under #29, and no part of it comes from the pilot (R32-1).

| Item | Value |
| --- | --- |
| Task | `readiness-top-words`: add `top_words(text, n)` to `tally` |
| Baseline commit (computed, reproducible) | `3186dd3e79d842097aca9e977fb626f633937a58` |
| Guidance revision | `e4b89fd9e8ca909e694f85760a3bef679e408261` |
| `readiness-adapter-demo` | arms B, C; definition SHA-256 `f1f947e66cf2b323195c23d8e3f425dfe89010c5ebbce18748682e03bb774e5c` |
| `readiness-end-to-end` | arms A, B, C, order from seed 20261214; definition SHA-256 `9c74f096e267c20913ea6f8c699750b4d20d8e0ea7e324380509d3a80411f238` |
| Check suite | the fixture's own unit tests, then fixed acceptance assertions. It fails the baseline and passes a correct solution (`tests/test_readiness.py`). |

Both definitions validate, including the content-equivalence check (#29 D3). The definition contract accepts only stage `A` or `B`; the readiness definitions use `A` because the engine then labels every outcome exploratory. **This labelling is not Stage A and is not authorization for it** (R32-1).

## 3. End-to-end evidence (#32 AC2) — pending host execution

| Check | Result |
| --- | --- |
| Adapter demonstration, arm B: harness-mediated `get_module` deliveries, hashed (#41 AC1) | Pending |
| Adapter demonstration, arm C: harness-mediated `enter_phase` deliveries, hashed (#41 AC1) | Pending |
| Init event: pinned version and model, no unexpected tools, MCP servers, skills or plugins, `--bare` in effect (R41-8) | Pending |
| A real-agent trace from definition to outcome (#30 criterion 8) | Pending |
| End-to-end run: three trials, checks, evaluation plan, packets, verdicts, audit, unblinding | Pending |
| The same records in the CLI and the workbench before unblinding, with evaluation-derived values withheld (runbook step 8) | Pending |
| The same records in both after unblinding (step 10) | Pending |
| One trial traced from its definition to its evidence (step 8), and one conclusion traced back to its evidence (step 10) | Pending |

## 4. Measurements (#32 AC3)

The methodology's measurements (#29 item 5), with the class the implemented harness gives each. The **design** column comes from the code; the **observed** column is filled only from the runs.

| Measurement | Class in the harness (design) | Source | Observed in practice |
| --- | --- | --- | --- |
| Initial guidance content and bytes | Direct observation | Delivery event at launch, with hash and bytes | Pending |
| Module index offered | Direct observation | Delivery event, hashed | Pending |
| Module deliveries and cumulative delivered bytes (B, C) | Direct observation (harness-mediated) | `get_module` / `enter_phase` delivery events | Pending |
| Whether the agent read or used delivered guidance | Unavailable | — | Unavailable by design |
| Input and output tokens | Assertion (provider-reported), or unavailable | The adapter's `result` event | Pending |
| Cost | Estimate (list price), or unavailable | `total_cost_usd` in the `result` event | Pending |
| Wall-clock elapsed time | Direct observation | `wall_clock_seconds`, runner clock | Pending |
| Common deterministic check results | Direct observation | `thingamajig check`, run as I-2 | Pending |
| Trial-owned tests and results | Direct observation, inside the patch and check output | Patch; check output | Pending |
| Reviewer dimension verdicts | Assertion, with reviewer identity and dependencies | `eval verdict` records | Pending |
| Agent handoff claims | Assertion | Transcript | Pending |
| Interventions and deviations | Human report | `eval interventions` | Pending |
| Patch, changed files and scope | Direct observation | Output record, `output_changed_paths` | Pending |

## 5. Failure behavior (#32 AC4)

| Case | How | Result |
| --- | --- | --- |
| Stop request (Ctrl-C) during a run | Real agent: the Arm C demonstration trial (runbook step 3) | Pending |
| Duplicate start | Re-running the consumed end-to-end plan (step 4.5); starts no session | Pending |
| Wrong digest; no terminal | Refused before dispatch (step 4.6); starts no session | Pending |
| Refresh and browser close | In the workbench while an end-to-end trial is running (step 4.4) | Pending |
| Failed trial, interrupted trial, uncertain (unknown) run, infrastructure failure | Not exercised with a real agent: each would spend a session the cap (R32-2) does not allow for it. The engine's fake-agent tests cover them through the real runner and views (`tests/test_runner.py`, `tests/test_cli.py`, `tests/test_interfaces.py`, `tests/test_views.py`). | Not verified in practice, by design; tests only |

## 6. Isolation and protected history (#32 AC5)

| Check | Result |
| --- | --- |
| I-2 host checks (`tests/test_i2_host.py`) on the provisioned host, including `PsProcessTable.of_user` against the real I-2 user | Pending |
| No write to Builder Garage, the testbed's refs, ThingAmaJig `main`, or the pilot archive: pinned in each plan, checked by the runner before and after every trial (R41-9), and compared once more after the last session | Pending |
| No credential in any record, log, plan, configuration or export (R41-8) | Pending |
| No reviewer session state saved with the key or part of it (R32-1, R41-8; runbook step 6) | Pending |
| Reviewer containment verified before and after each reviewer session (R32-9, R32-12; section 7) | Pending |

**Security limits, restated.** I-2 is a separate OS user, not a sandbox. The network is not restricted, and offline running is not verified. The agent receives the key in its environment and can read it, so the key must be dedicated, revocable and usage-limited (R41-8 residual risk). A clean diff does not prove isolation. The workspace export can silently omit directories the I-2 user cannot read ([D#46](https://github.com/bdonaldharris/ThingAmaJig/discussions/46)). The reviewer user is likewise a separate OS user, not a sandbox, and its session has the network access Claude Code needs.

## 7. Blinding and evaluator independence (#32 AC6)

The procedure (R32-7, R32-8, R32-9):

- One reviewer session per trial, run by the maintainer through `readiness/tools/review.py` as the dedicated reviewer user, under `--bare`, with every tool and MCP server disabled. The packet reaches it only in the prompt.
- Containment (R32-9, R32-12). Before each session, the reviewer user is asked to read every path under the store, the runtime and workspace roots, the host's protected paths (the definitions), the run plans, the review records, every exported packet (including the one under review) and the checkout's fixture with its treatment materials; any readable path refuses the session. It must hold nothing but its skeleton files and an empty `reviews/`, no temp entries and no process. Each session's home and Claude Code configuration are the label's own `state/` directory, which is saved to the operator-only review records and removed after the pass, and restored, checked against its hash, only for that label's evidence/role pass. Before the state is saved, it is searched for the API key and every 16-character run of it; a state that holds any of them is never saved, and stops the verification as a credential-protection failure (R32-1, R41-8). The reviewer user is checked to hold nothing again after each pass. The pass record lists what was checked, and the converter refuses a record that does not show these checks.
- Two separate passes in that session: the blinded pass first; the evidence/role pass only after all three blinded verdicts are recorded, continuing the same session. Each pass is recorded separately, and no blinded verdict is revised.
- The raw output is kept with the key masked, and the pass record's values are parsed from that masked output; `convert_verdict.py` turns it into a verdict file without changing or filling in any judgment, and re-checks the file against the raw output.

| Check | Result |
| --- | --- |
| Packets name no trial or arm; any cue is reported and redacted or recorded | Pending |
| No protected path was readable by the reviewer user, as probed before each session | Pending |
| The reviewer user held no other label's packet or saved session, before or after each session | Pending |
| Session continuation worked, or the procedure stopped and escalated | Pending |
| Leakage the reviewers reported in the evidence/role pass | Pending |

**Known limits.** The reviewer runs on the same Claude Code runtime and API account as the trial agents, possibly the same model family. The evidence/role pass is partially unblinded by design (#29 D9), and shares a session with the blinded pass, so it can be influenced by the reviewer's own earlier judgment. Withholding in the views is display-only: an operator with store access can read the mapping before unblinding, and can infer links by combining a trial's check results with a label's pending triggers. The audit and adjudication are by the maintainer, who also runs the trials, so they are not independent of the operator.

## 8. Known gaps and review dispositions (#32 AC7)

Every open finding from the issue-recorded reviews of #29, #41, #42, #49 and #31, and every known limitation. **The disposition column is proposed, not decided**: each disposition is the maintainer's, recorded on #32 or in the item's discussion. Nothing is dropped.

| Item | Source | Proposed disposition |
| --- | --- | --- |
| Planned allocation not validated for balance across arms within a task | [D#44](https://github.com/bdonaldharris/ThingAmaJig/discussions/44) | Deferred: the readiness allocations are fixed in the definitions and balanced by construction |
| Workspace export silently omits directories the I-2 user cannot read | [D#46](https://github.com/bdonaldharris/ThingAmaJig/discussions/46) | Accepted limitation for readiness; to be decided before Stage A |
| An evaluation plan created while trials are planned locks them out | [D#47](https://github.com/bdonaldharris/ThingAmaJig/discussions/47) | Accepted limitation, worked around: the runbook creates the plan only after every trial is terminal |
| A launcher or sudo refusal before the suite starts is recorded as a check `fail` | [D#50](https://github.com/bdonaldharris/ThingAmaJig/discussions/50) | Accepted limitation; the raw output keeps the refusal text |
| Check execution does not repeat the remote protected-history check | [#49 review](https://github.com/bdonaldharris/ThingAmaJig/issues/49#issuecomment-7698231303) | Accepted limitation; the runbook compares protected history after the last session |
| Inference of links from check results and pending triggers in the evaluation view | [#31 review](https://github.com/bdonaldharris/ThingAmaJig/issues/31#issuecomment-7701064580) | For the research review |
| `--bare` check and the adapter demonstration | [#41 review](https://github.com/bdonaldharris/ThingAmaJig/issues/41#issuecomment-7586116953) | Carried into this record, section 3 |
| I-2 host tests on a provisioned host | #41 review | Carried into this record, section 6 |
| #29 record: the delivered-bytes rationale and two commas | [#29 review](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566686418) | Fixed in `3262624` and later revisions |
| R41-8 residual risk: the agent can read its key | #41 | Accepted limitation (section 6) |
| I-2 is not a sandbox; the network is open | #29 item 9, #41 | Accepted limitation (section 6) |
| Display-only withholding before unblinding | #31 | Accepted limitation (section 7) |
| Readiness definitions use stage `A` | This record, section 2 | Accepted: labelling only |
| `conditions.yaml` values confirmed before any session | This record, section 1 | Pending the maintainer |

## 9. Classification check (#32 AC8)

No result here is reported as experimental evidence, a feasibility result or a pilot rerun. Each section is checked against this before the research review.

## 10. Research review and decision (#32 AC9) — pending

- Research review of this record: pending, after execution.
- The maintainer's readiness decision (ready, not ready with blockers, or ready for an exploratory feasibility stage only), with its scope and conditions: pending, recorded on #32.

Any harness change found necessary during readiness goes through its own issue (#32 AC10).
