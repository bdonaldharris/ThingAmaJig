# Discovery: Issue #29 — Reference Skill-Loading Experiment Methodology and Safety

- Governing issue: [Issue #29: Define and Accept the Reference Skill-Loading Experiment Methodology and Safety Requirements](https://github.com/bdonaldharris/ThingAmaJig/issues/29)
- Status: **In maintainer decision.** The maintainer decided D1–D12 ([decision record](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566119526)), the D6 margin values with D14–D16 ([second decision record](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566376372)), and the role of consumption ([D1 refinement](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566607267)) on 2026-12-09. The following are still pending:
  - the Stage B isolation level (D17), decided after Stage A;
  - acceptance of this record (D13), after research review.

  The text marks maintainer decisions as **Decided** and open choices as **Pending**. Everything else, including choices labeled **Recommended** and unlabeled procedures (for example in items 4, 5, 9 and 10), is a proposal. Proposals are accepted only through D13, the maintainer's explicit acceptance of this record after research review.
- Authorization: [maintainer authorization on Issue #29](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7559489367). The work follows ThingAmaJig's research discovery convention and authorizes no implementation, trial, feasibility run or Stage B execution.
- Related records: [Issue #8 pilot](issue-008-chirp-skill-loading-pilot.md), [Issue #9 roadmap](issue-009-mvp-scope-implementation-roadmap.md), [Issue #6 evaluation](issue-006-evaluation-evidence-reproducibility.md), [Issue #5 execution](issue-005-agent-execution-instrumentation.md), [Issue #3 lifecycle](issue-003-experiment-trial-lifecycle.md), [Issue #4 contracts](issue-004-experiment-definitions-data-contracts.md) and [Issue #7 interfaces](issue-007-user-interfaces-research-workbench.md). Dependent issues: [#30](https://github.com/bdonaldharris/ThingAmaJig/issues/30), [#31](https://github.com/bdonaldharris/ThingAmaJig/issues/31) and [#32](https://github.com/bdonaldharris/ThingAmaJig/issues/32).
- Scope and exclusions:
  - **In scope:** the reference experiment's question, design, measurements, quality and analysis approach, evaluator independence, isolation and safety model, and manual steps.
  - **Out of scope:**
    - harness code;
    - running any trial, feasibility run or pilot rerun;
    - changing the pilot archive, Builder Garage or the testbed;
    - selecting libraries or adding dependencies.

## Context and confirmed direction

**Confirmed:**
- **Research sequence.** Controlled research begins only after **both** the functional harness and the reference methodology are accepted ([Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9)).
- **Engineering versus research authority.** Builder Garage governs how ThingAmaJig is engineered, and ThingAmaJig governs research methodology, experimental authorization, and research review and acceptance ([post-adoption decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294); [GOVERNANCE.md](../../GOVERNANCE.md#engineering-and-research-authority)).
- **This methodology.** The maintainer's D1–D12 and D14–D16 decisions on Issue #29, including the D6 margin values and the D1 refinement on consumption, are the only decisions it rests on.

**Not confirmed:** the proposals in the Issue #2–#9 records. Their governing issues are closed with no recorded maintainer decision (checked 2026-12-09), so this record treats their recommendations as inputs.

The reference question, from [Issue #8](issue-008-chirp-skill-loading-pilot.md#pilot-question-hypothesis-treatments-and-conditions), is:

> Does progressive instruction loading reduce guidance consumption without materially reducing engineering quality, compared with full loading?

**What the pilot supports:**
- One task (Testbed #14, sorting).
- Three fresh sessions per arm.
- Initial guidance of 67,535 bytes (full) versus 4,952 bytes (progressive).
- 45/45 on the common evaluator in all six trials.
- One full blinded-review pass per arm (1/3). The functional-contract and isolation/scope dimensions passed in all six trials.

**What the pilot does not support:** a quality margin, a sample size, token or cost claims, or equivalence. Its known confounders are:
- the task clarification arrived at different times in different trials;
- agent-directed module selection is folded into the progressive treatment;
- isolation was by directory and instruction only;
- there were no comparable token, cost or time measurements;
- the common scorer missed a boundary that the blinded review caught.

These facts come from the [Issue #8 record](issue-008-chirp-skill-loading-pilot.md#measurements-results-findings-and-limitations). They were not re-verified here, and nothing was rerun.

## Methodology

The ten items below follow Issue #29's "Intended result".

### 1. Question and estimand

**Decided (D1, and its [refinement](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566607267)).** The question has two linked parts, with different roles:

- **Primary: quality non-inferiority.** For each progressive arm, the contrast is that arm minus full loading, in the proportion of trials that achieve a *full quality pass*. A full quality pass means every critical gate (item 6) passes. The two primary contrasts are:
  - **P1:** agent-selected progressive minus full;
  - **P2:** rule-based progressive minus full.
- **Population:** the frozen task set, the agent configuration and the treatment-material versions.
- **Unit:** one fresh agent session on one task under one treatment.
- **Key secondary: consumption.** No confirmatory consumption claim is made. Consumption is estimated per arm, with its uncertainty, by evidence class (item 5):
  - cumulative guidance *delivered*, in bytes, as a direct observation under harness-mediated delivery;
  - provider-reported token usage, only if the runtime exposes it.

  Delivered bytes are computed from the logged deliveries (R2), including the module index offered to arms B and C. They are not bounded by full loading's total: a progressive trial that receives every module receives the full text plus the index, and the methodology does not limit how often a module is delivered. Tokens, where reported, are the more informative measure of model consumption ([correction decision](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566889671)).

**Hypotheses:**
- **H1 (confirmatory, P1 and P2):** each progressive arm is non-inferior to full loading in full-quality-pass proportion, under both margins (item 6).
- **H2 (descriptive, not tested):** each progressive arm consumes less guidance than full loading. It is reported as estimates with intervals, and a result is never presented as a confirmed reduction.

**Secondary outcomes:**
- **S1** (decided, D7): agent-selected minus rule-based progressive, in full-quality-pass proportion. Estimated with its uncertainty; no claim is made from it.
- Each quality dimension separately.
- Common-check results.
- Trial-owned test counts and coverage of the task's boundary cases.
- Modules delivered per progressive trial.
- Interventions, incomplete trials, and wall-clock elapsed time (wrapper-observed).

### 2. Treatments

**Decided (D2, D3).** The experiment has three arms, built from materials that are freshly derived and content-equivalent:

| Arm | Initial delivery | Further guidance |
| --- | --- | --- |
| **A — full** | The full skill text from the pinned revision. | None needed. |
| **B — agent-selected progressive** | Foundational guidance plus a module index. | The agent requests modules at its discretion. The harness serves and logs each one. |
| **C — rule-based progressive** | The same foundational guidance and index as B. | Modules are delivered by the phase-gated rule (D14), without agent choice of content. |

**Materials (D3).**
- **Source.** Derive all arms' materials from one pinned Builder Garage skill revision, chosen and recorded before Stage A.
- **Content equivalence.** The foundation plus all modules must partition exactly the same source text as Arm A's full text. Verify this by reconstruction and hash before launch, and freeze each arm's materials by hash.
- **Why fresh materials.** The pilot's skill revision [`1e93bc7`](https://github.com/bdonaldharris/builder-garage/commit/1e93bc7a678e6020149a4746c7eb8229989809f1) is 67,535 bytes. The skill on Builder Garage `main` at `4bb18c1` is 98,819 bytes and has an added `references/` directory (read-only check, 2026-12-09). Fresh materials keep the experiment on current guidance.

**Decided (D14): the Arm C rule is phase-gated.**
- Modules are grouped by the skill's workflow phases.
- When the agent signals that it is entering a phase (through a harness tool), the harness delivers that phase's fixed module set.
- Content is fixed by rule; timing still follows the agent's phase signal, and the record says so.
- The rule, the phase grouping and any trigger wording are frozen before Stage A, as part of the treatment materials.

The options not chosen were a fixed delivery schedule (no agent influence, but guidance may arrive when irrelevant) and a fixed subset at launch (simple, but not progressive over time).

### 3. Subject and task

**Decided (D4).**
- **Baseline.** One testbed baseline commit is pinned before tasks are frozen. It is delivered to each trial as an immutable snapshot fixture, with no remote, history or credentials, and its hash is recorded.
- **Stage A** uses [Testbed #14](https://github.com/bdonaldharris/builder-garage-testbed/issues/14).
- **Stage B** uses a block of three or four reading-list tasks. The candidates, open as of 2026-12-09, are #3, #4, #5, #15, #16 and #29. Choose them to vary expected size or complexity.
- **Freezing.** Before use, each task needs:
  - frozen acceptance criteria, with any clarification folded in;
  - a common deterministic check suite, calibrated so the baseline fails and a reference solution passes;
  - a reviewer rubric instance.

**Protected history.** Builder Garage and every testbed ref (`main`, `staging`, stack branches), their issues, pull requests, releases and verification records stay untouched (item 9). The testbed tasks are open issues and may later be implemented on the testbed; the pinned baseline keeps the experiment's subject fixed regardless.

### 4. Assignment and conditions

**Recommended, following D2 and D4:**
- **Assignment.** Randomize across the three arms within each task block, with equal allocation per arm per task. Interleave execution order across arms and tasks.
- **Records.** Preserve the planned allocation, the seed and the actual order.
- **Conditions to freeze and record per trial:**
  - agent runtime and version;
  - model identifier as exposed, and the exact revision or "unavailable";
  - reasoning or effort settings;
  - the time or turn budget;
  - tool permissions;
  - operating system, environment and dependency versions;
  - the baseline fixture hash;
  - treatment-material hashes;
  - task text and clarification hashes;
  - evaluator versions.
- **Interventions.** None by default; clarifications go into the frozen task text at launch. An unplanned intervention is recorded with time, actor and content, and the trial is flagged as a deviation (D8).

### 5. Measurements

Arms B and C both need **harness-mediated module delivery**: the harness serves each module and logs it. Only then are cumulative delivered bytes a direct observation rather than an agent assertion or proxy. Whether an agent runtime supports mediated delivery is **Unknown** until verified (see "Unresolved questions").

| Measurement | Evidence class | Notes |
| --- | --- | --- |
| Initial guidance content and bytes | Direct observation | Content hash and byte count recorded at launch. |
| Module index offered | Direct observation | Content hash. |
| Module delivery events and cumulative delivered bytes (arms B, C) | Direct observation if harness-mediated; **assertion** if agent-reported; **proxy** (upper bound) if computed from reported file opens | Mediated delivery is required in both stages. |
| Whether the agent *read* or *used* delivered guidance | Unavailable | Delivery does not prove reading or context inclusion. |
| Input and output tokens per session | Provider-reported (an assertion by the provider) if the runtime exposes it; otherwise **unavailable** | Not derivable from bytes. Record metric name, scope and source. |
| Cost | **Estimate** (tokens times a documented rate) or billing observation; likely unavailable per trial | Never presented as an invoice. |
| Wall-clock elapsed time | Direct observation (wrapper or operator clock) | Not model-only time, which is unavailable. |
| Common deterministic check results | Direct observation of check execution | Frozen and calibrated before trials. |
| Trial-owned tests and their results | Direct observation | Counts are not comparable quality by themselves. |
| Reviewer dimension verdicts | Assertion (the reviewer's judgment), with reviewer identity and dependencies | Not a measurement. |
| Agent handoff claims | Assertion | Kept separate from observations. |
| Interventions and deviations | Direct observation if harness-recorded; otherwise a human report | Timestamped. |
| Patch, changed files and scope | Direct observation | A clean diff does not prove isolation. |

**Required:** initial bytes, delivered bytes (mediated), check results, patches, elapsed time and interventions. **Recorded if available:** tokens and cost. A missing required measurement makes the corresponding claim unassessable, not zero.

### 6. Quality

**Decided (D5): critical gates.**
- **Rubric.** The four dimensions from [Issue #6](issue-006-evaluation-evidence-reproducibility.md#quality-criteria-and-material-degradation): functional correctness, tests and documentation, scope and isolation, and evidence and role boundaries. For each task, freeze the specific checks, evidence, pass, fail and unknown rules, and the severity.
- **Critical gates:** functional correctness and scope/isolation.
- **Reported, not gating:** tests/documentation and evidence/role.
- **Separation.** Deterministic checks (direct observations) stay separate from independent review (judgments).

**Decided (D6): margins.** Each progressive arm must satisfy **both** conditions relative to full loading:
- **Failure-ratio margin:** the progressive arm's full-quality-fail rate is at most **1.5×** full loading's.
- **Absolute ceiling:** the progressive arm's full-pass proportion is at most **5 percentage points** below full loading's.

These thresholds are fixed before Stage A and are not relaxed for resource constraints or observed results. If confirmatory testing is not practically feasible, the experiment reports estimates and uncertainty without claiming non-inferiority. Neither threshold is derived from pilot outcomes.

**Why both conditions.** An absolute margin alone tolerates a large relative rise in failures when pass rates are high, and a ratio margin alone tolerates a large absolute drop when they are low:

| Full-arm pass rate | Absolute 5 points alone allows a failure ratio of | 1.5× ratio alone allows an absolute drop of | Binding condition |
| --- | --- | --- | --- |
| 0.80 | 1.25× | 10 points | Absolute |
| 0.90 | 1.5× | 5 points | Both equal |
| 0.95 | 2.0× | 2.5 points | Ratio |
| 0.98 | 3.5× | 1 point | Ratio |

**Decision rule.** For each primary contrast (P1, P2), at one-sided α = 0.025 (D16):
- **Non-inferiority is concluded** only if:
  - the upper confidence bound on the failure-rate ratio (arm ÷ full) is below 1.5; **and**
  - the lower confidence bound on the pass-rate difference (arm − full) is above −0.05.
- Requiring both tests to pass (an intersection–union rule) needs no further α adjustment within an arm.
- Critical-gate failures are already counted in the outcome, because a full quality pass requires every critical gate to pass. Per-gate results are reported (item 1) but add no condition to the rule.
- **Otherwise** the result is reported as inferior or inconclusive, never as "equivalent".

### 7. Analysis and sample design

**Decided (D7): stages.**
- **Stage A (exploratory feasibility)** runs on #14 with all three arms. Its results are reported separately and never pooled with Stage B.
- **Feasibility exit criteria** must be met before Stage B (D15).
- **Stage B** needs **separate maintainer authorization**. Its size is derived from the accepted margins, power, significance level, task structure and defensible planning assumptions.
- If the required size exceeds practical resources, Stage B (if run) reports estimates and uncertainty without claiming non-inferiority, and the margin is not relaxed.

**Decided (D8): incomplete trials and deviations.**
- **Infrastructure failure before the agent starts:** retried as a new trial with lineage, keeping its allocation, within the retry policy (D15).
- **Agent failure or timeout:** counts as a quality failure.
- **Missing evaluation:** best-case and worst-case sensitivity analyses; nothing imputed silently.
- **Deviations:** analyzed as assigned (intention to treat), plus a per-protocol sensitivity analysis.

**Stopping.** Fix the trial count in advance, with no outcome-driven early stopping. Stop only for safety or infrastructure reasons, and record them.

**Decided (D16): multiplicity.** Bonferroni: each primary contrast (P1, P2) is tested at one-sided α = 0.025, which controls the family-wise error rate across the two at one-sided 0.05. The secondary contrast S1 and the consumption outcomes are estimated with their intervals and make no claim.

**Decided (D15): Stage A size, exit criteria and retries.**

*Size:* four planned trials per arm on #14, 12 in total, with no inferential purpose.

*Retry policy:*
- At most one replacement attempt per planned trial, and only for a predefined infrastructure failure.
- At most 12 replacement attempts across Stage A, a ceiling of 24 total attempts.
- Engineering quality failures are experimental outcomes, never grounds for a retry.
- All original and replacement attempt records are preserved.
- Stop and escalate to the maintainer if the retry budget is exhausted or a systemic failure is identified.

*Exit criteria.* All must hold before Stage B can be proposed:
1. Material freezing and the content-equivalence check pass for all three arms.
2. Mediated delivery logs are complete for every Arm B and Arm C trial.
3. Token availability is established: either recorded per trial, or documented as unavailable for the runtime.
4. Check calibration passes: the baseline fails, and the reference solution passes.
5. Packets are produced for every trial. Reviewer verdicts and adjudication are recorded, and leakage is assessed.
6. The post-run check shows no protected ref changed, and cleanup or quarantine is recorded for every workspace.
7. Infrastructure-failure retries stay within the retry policy above.
8. A pooled (arm-blind) full-pass rate is reported as an uncertain planning input, not a reliable population estimate.

Meeting the exit criteria permits *proposing* Stage B, not executing it; Stage B needs separate maintainer authorization. Stage A outcomes by arm are never used to set or change the margins.

**Feasibility and sample size for the combined rule (assessed as D6 requires).** Planning figures for 80% power per primary contrast, at one-sided α = 0.025 (D16), assuming equal true rates, three equal arms, and no inflation for task-level variation. They come from a simulation of the combined rule, cross-checked with the normal approximation for each condition:

| Planning full-arm pass rate | Absolute condition alone, per arm | Ratio condition alone, per arm | **Combined rule, per arm** | **Total, three arms** |
| --- | ---: | ---: | ---: | ---: |
| 0.98 | 124 | ~4,700 | **~4,500** | **~13,600** |
| 0.95 | 299 | ~1,800 | **~1,800** | **~5,400** |
| 0.90 | 566 | ~860 | **~860** | **~2,600** |
| 0.85 | ~800 | ~540 | **~800** | **~2,400** |
| 0.80 | ~1,000 | ~380 | **~1,000** | **~3,000** |

**How to read the table:**
- **The stricter condition sets the size.** The ratio condition dominates at high pass rates, and the absolute condition at lower ones. The combined rule needs about as many trials as its binding condition.
- **The minimum is large.** Even at the most favorable planning rate, a confirmatory Stage B needs about 2,400 trials across three arms, before review and adjudication effort. At the high pass rates the pilot suggests, it needs far more.
- **The pilot cannot fix the planning rate.** The pilot's critical gates passed in 6 of 6 trials, but 6/6 has a 95% Clopper–Pearson lower bound of 0.54. Stage A's pooled rate (exit criterion 8) adds a little information. D15 requires a sensitivity analysis across planning rates when Stage B is sized.
- **Methods for final sizing.** Use an exact or score-based interval for the ratio and the difference, and simulation that includes task structure and between-task heterogeneity. The normal approximation is weakest near a pass rate of 1.0.
- **Fallback.** If the required size exceeds practical resources, D6 and D7 already specify the outcome: Stage B (if authorized) reports estimates and uncertainty without claiming non-inferiority, with both thresholds unchanged.

**Analysis method (recommended).** Estimate each primary contrast's risk difference and failure-rate ratio with confidence intervals stratified by task (for example Mantel–Haenszel). Report per-task results beside the pooled estimate. Do not treat repeated trials on one task as independent tasks. For consumption (key secondary), report per arm and per task the distribution of delivered bytes and, if available, tokens, with the ratio of each progressive arm's mean to full loading's and its interval. These are descriptive estimates, not tests.

### 8. Evaluator independence and blinding

**Decided (D9).**
- **Deterministic checks.** Freeze the checks, commands, environment and calibration controls before each stage.
- **Independent review:**
  - The reviewer is an agent session in a separate execution context that did not implement any trial, preferably on a different model from the implementer.
  - A human adjudicates disagreements and audits a random sample chosen in advance. The audit size is fixed in the analysis plan.
  - Record the reviewer's identity, model and version, instructions, rubric version, access, and dependencies on the implementer setup.
- **Blinding:**
  - Use opaque packets with random labels, containing the task, patch, tests and check outputs. Hold the arm mapping separately, and unblind only after all initial verdicts are recorded.
  - Handoffs from arms B and C may mention modules or phases. Redact those cues where possible. Score the evidence/role dimension (reported, not gating) in a separately labeled, partially unblinded pass, documenting any leakage.

Separate invocation alone does not prove statistical independence ([Issue #6](issue-006-evaluation-evidence-reproducibility.md#evaluator-independence-blinding-and-bias)).

### 9. Isolation and safety

**Finding.** A disposable Git workspace or temporary directory is **not** a process or security sandbox ([Issue #5](issue-005-agent-execution-instrumentation.md#isolation-ownership-and-failure-cases)). The threat model is coding agents with shell access acting on authorized instructions: trusted intent, but able to run arbitrary commands and make mistakes.

| Option | Mechanism | Limits |
| --- | --- | --- |
| I-1 | Per-trial directory and instructions only (pilot) | No confinement. |
| **I-2** | Per-trial directory from the snapshot fixture, plus a dedicated low-privilege OS user, a clean environment with no inherited credentials, no Git remote, and no push or GitHub tokens | Network is open for the model API, and the host is shared. A barrier against accidents, not against adversarial code. |
| I-3 | I-2 inside a container: only the workspace mounted, network egress limited to the model provider where feasible, resource limits | Escape is possible, and egress filtering depends on configuration. Adds cost and a dependency. |
| I-4 | Disposable VM per trial or run | Strongest boundary, at the highest cost. |

**Decided (D10):**
- Stage A uses **I-2**, and each run record states I-2's limits.
- I-2 is never described as a sandbox.
- **Pending (D17):** I-2 or I-3 for Stage B, decided after Stage A.

**The harness must never modify:**
- Builder Garage (any repository content, issue, pull request, release or verification record);
- the testbed repository's refs (`main`, `staging`, any stack or other branch), issues, pull requests or releases;
- the pilot archive and its source comment;
- ThingAmaJig `main`, except through a reviewed pull request;
- host credentials and configuration outside the trial workspace.

**Authorization.** Every trial belongs to a run plan that the maintainer has authorized, recorded on the governing issue, with trial IDs, tasks, arms and budget. The harness refuses to start trials that are not in an authorized plan.

**Cleanup.** Retain each workspace until its evidence is captured and verified, then delete it within the trial boundary. Quarantine a workspace when the agent's stop is unconfirmed.

**Decided (D11): sensitive evidence.**
- Raw transcripts and logs stay private, outside the public repository.
- Reviewed derivatives are published with a hash manifest linking them to the raw evidence.
- Credentials are never captured.
- The exact private storage location and access are an implementation choice under [Issue #4](issue-004-experiment-definitions-data-contracts.md) and [SECURITY.md](../../SECURITY.md).

### 10. Manual steps

| Step | May stay manual? | What must be recorded |
| --- | --- | --- |
| Task selection and freezing | Yes | Task text, acceptance criteria, clarification and their hashes; the selection rationale. |
| Workspace provisioning | Yes in Stage A; automated preferred in Stage B | Fixture hash, environment, isolation mechanism and its limits, operator and time. |
| Treatment delivery | Initial delivery yes; module delivery **no**, because arms B and C need mediated capture | Delivered content hashes and times; delivery channel. |
| Agent launch and supervision | Yes | Runtime and settings, start and end times, interventions or "none". |
| Deterministic checks | Yes, if scripted commands are frozen | Commands, versions, raw output and exit status. |
| Blinding and packet preparation | Yes | Packet construction, redactions, mapping custody, leakage notes. |
| Independent review and adjudication | Yes | Reviewer identity and dependencies, rubric version, verdicts, adjudication and audit. |
| Analysis and report | Yes | The analysis plan's version, the code or worksheet, deviations from the plan. |

Manual steps must not mutate originals or protected refs. A manual report is labeled as an assertion where no capture exists.

## Requirement dispositions (R1–R6)

**Decided (D12).** These are the recommended dispositions, updated for three arms. Source text: [Issue #9](issue-009-mvp-scope-implementation-roadmap.md#reference-requirements-and-smallest-end-to-end-slice).

| Requirement | Disposition | Requirement text as decided | How an implementation is checked |
| --- | --- | --- | --- |
| R1 Comparable conditions | **Revised** | Declare and freeze, before launch: <ul><li>the question and estimands;</li><li>the three treatments, with content-equivalent material hashes and the Arm C delivery rule;</li><li>the task, criteria and clarification hashes;</li><li>the baseline fixture hash;</li><li>the randomized allocation and seed;</li><li>agent, model and settings;</li><li>environment and versions;</li><li>evaluator versions.</li></ul> Record the actual order, deviations and interventions with timestamps. | A trial cannot start unless every frozen element is present and hashed, and its record reproduces them. |
| R2 Observable delivery | **Revised** | Record, with evidence class: <ul><li>the initial guidance delivered;</li><li>the module index offered;</li><li>every module delivery event, with content hash, size, time and trigger (agent request or rule).</li></ul> Module delivery is harness-mediated for arms B and C. Label provider-reported tokens, estimates and proxies. Record unavailable measurements as unavailable, never as zero. | Delivered-byte totals equal the sum of logged deliveries. Every Arm C delivery matches the frozen rule. Unavailable fields carry a reason. |
| R3a Quality assessment | **Revised (split)** | Apply the frozen per-task rubric, the critical gates (functional correctness, scope/isolation), the margins (1.5× failure ratio and 5-point absolute ceiling), the multiplicity rule and the decision rule, all recorded before the first comparative trial. Keep deterministic results and reviewer judgments separate, with reviewer identity, dependencies, adjudication and blinding limits. | A comparison is refused, or labeled exploratory, when no predeclared plan exists. Gate failures are visible individually. |
| R3b Consumption reporting | **Revised (split)** | Report consumption outcomes per arm and per task, by evidence class, as a key secondary outcome: estimates with uncertainty and no confirmatory claim ([D1 refinement](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566607267)). | Each reported consumption value carries its evidence class and source, and no consumption result is labeled confirmatory. |
| R4 Inspectable outcomes | **Accepted**, with a clarification | (Added:) Incomplete trials are retained and classified per D8. Stage A and Stage B results are kept separate. | Every trial, including failed ones, has a retrievable evidence bundle. Totals reconcile planned, started, completed, failed and missing trials, per stage. |
| R5 Safe, attributable execution | **Revised** | Execute only trials in a maintainer-authorized run plan, under a named isolation mechanism whose limits are recorded per run. Never modify the protected items in item 9. Attribute every trial and intervention, and surface failures and interruptions without inventing success. | Unauthorized trial IDs are refused. A post-run check confirms protected refs are unchanged. Run records name the mechanism and its limits. |
| R6 Shared access | **Accepted as a harness requirement only** | The methodology does not need a graphical interface; a CLI-only or manual path satisfies it. R6 stays governed by Issues #9 and #31. | Not verified by this methodology. |

## Capabilities the functional harness must provide

These are input for [#30](https://github.com/bdonaldharris/ThingAmaJig/issues/30), [#31](https://github.com/bdonaldharris/ThingAmaJig/issues/31) and [#32](https://github.com/bdonaldharris/ThingAmaJig/issues/32). The list does not author, scope or authorize them.

| ID | Capability | Traces to |
| --- | --- | --- |
| C1 | Validate and freeze a run plan: treatments with hashes, the content-equivalence check, the Arm C rule, tasks, the baseline fixture, allocation with seed, conditions, evaluator versions, and the analysis-plan reference. Refuse incomplete plans. | R1, R3a |
| C2 | Provision a per-trial workspace from the fixture under I-2 (and I-3 if D17 selects it), without credentials or remote, and record the mechanism and its limits. | R1, R5 |
| C3 | Deliver the initial guidance, and serve modules through a mediated channel with logged, hashed, timed delivery events. Support both agent-requested (Arm B) and rule-triggered (Arm C) delivery. | R2 |
| C4 | Launch and supervise one trial at a time, recording runtime, settings, timing, interventions, failures and the stop outcome. Refuse trials not in the authorized plan. | R1, R5 |
| C5 | Capture outputs (patch, handoff, logs, provider usage if exposed) with evidence class and explicit unavailability. | R2, R4 |
| C6 | Run frozen deterministic checks and record raw results. Build blinded review packets, hold the mapping, and record verdicts, adjudication and audit. | R3a |
| C7 | Retain evidence bundles for all trials, including incomplete ones, with raw evidence stored privately (D11). Reconcile denominators per stage, and support agent-free re-evaluation. | R4 |
| C8 | Verify that protected refs are unchanged after each run, then clean up or quarantine workspaces. | R5 |
| C9 | Produce per-arm, per-task summaries for the predeclared analysis, and keep Stage A (exploratory) results apart from Stage B. | R3a, R3b, R4 |

## Cross-issue reconciliation

| Issue | Open question affecting this methodology | Position in this record | Blocker for |
| --- | --- | --- | --- |
| #3 lifecycle | Batch stopping, recovery, interventions | D8 and a fixed trial count. An infrastructure failure means a retry with lineage. An agent failure is an outcome. Interventions are deviations. | #30 (lifecycle semantics) |
| #4 contracts | Identifiers, sensitive evidence, storage | Hash-frozen inputs; private raw evidence (D11). Formats not chosen. | #30 (evidence store) |
| #5 execution | First adapter; observability; cancellation | Mediated delivery (both progressive arms) is required, and provider usage is conditional. Whether a runtime supports them is **Unknown**. | #30, #32 (adapter selection waits on a capability check) |
| #6 evaluation | Rubric, margin, blinding, sample design | D5, D6, D7, D9, D15 and D16 adopted. Final Stage B sizing waits on Stage A. | #32 (readiness requires them decided) |
| #7 interfaces | UI execution ownership | Not required by the methodology. | #31 only |
| #9 roadmap | Issue plan, R1–R6 | D12. | #30–#32 |

## Deliverables and acceptance evidence

| Issue #29 acceptance criterion | Evidence in this record | Status |
| --- | --- | --- |
| A methodology record covering items 1–10, merged through a focused PR to `main` | Items 1–10 | Drafted; decisions D1–D12, the D6 margins, D14–D16 and the D1 refinement on consumption incorporated. Not yet merged. |
| Each of R1–R6 accepted, revised (with text) or rejected; each checkable | Requirement dispositions table | Decided (D12). |
| Margin, primary outcome, decision rule and sample-size rationale fixed before any trial; traceable; none justified only by the pilot | Items 1, 6, 7 | Primary outcome, margins, decision rule, multiplicity rule and sizing method decided, with the feasibility assessment in item 7. The final Stage B size is computed after Stage A, with sensitivity analysis. The pilot is used only as a weak planning input, explicitly labeled. |
| Every measurement classified by evidence type; nothing unavailable shown as measured | Item 5 table | Proposed (follows D1). |
| Isolation model names its mechanism and limits, and what the harness must never modify | Item 9 | Stage A decided (I-2); Stage B pending (D17). |
| Reconciled with #3–#7; conflicts resolved or listed as blockers | Cross-issue reconciliation table | Positions stated; blockers listed. |
| Harness capabilities traced to requirements, without authoring or authorizing issues | Capabilities table | Done. |
| Pilot provenance unchanged; nothing rerun | This record changes only ThingAmaJig documentation | Met. |
| Research review and explicit maintainer acceptance recorded | — | Not started. They follow the remaining decisions. |

**Checks performed (2026-12-09, read-only):**
- Read Issue #29 and the Issue #2–#9 discovery records.
- Checked Issues #2–#10 and #30–#32 for recorded decisions.
- Checked the pilot-revision and current skill sizes and directory structure through the GitHub API.
- Listed the testbed's issues.
- Computed the combined-rule planning sizes by Monte Carlo simulation, cross-checked with the normal approximation; computed the margin comparison table and the Clopper–Pearson bound for 6/6.

**Not performed:**
- Downloaded or opened the pilot archive.
- Invoked any agent, or probed any runtime for token usage or mediated delivery.
- Changed Builder Garage, the testbed or the archive.

## Decisions

| # | Decision | Status |
| --- | --- | --- |
| D1 | Quality non-inferiority on full-quality-pass proportion (confirmatory); consumption by evidence class as a key secondary outcome, estimated with no confirmatory claim | **Decided** ([record](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566119526); [refinement](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566607267)) |
| D2 | Three arms: full; agent-selected progressive; rule-based progressive | **Decided** |
| D3 | Fresh, content-equivalent materials from one pinned skill revision | **Decided** |
| D4 | #14 for Stage A; a three-to-four-task reading-list block for Stage B; one pinned fixture | **Decided** |
| D5 | Critical gates: functional correctness and scope/isolation | **Decided** |
| D6 | Both a 1.5× failure-ratio margin and a 5-point absolute ceiling, per progressive arm; fixed before Stage A; never relaxed for resources or results; estimation fallback | **Decided** ([record](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566376372)) |
| D7 | Stage A, then a separately authorized and statistically justified Stage B; two primary contrasts and one secondary; Stage A kept separate | **Decided** |
| D8 | Incomplete-trial and deviation rules | **Decided** |
| D9 | Separate-context agent reviewer, preferably a different model, with human adjudication and audit; opaque packets | **Decided** |
| D10 | I-2 for Stage A | **Decided** |
| D11 | Raw evidence private; reviewed derivatives published with hashes | **Decided** |
| D12 | R1–R6 dispositions as above | **Decided** |
| D13 | Accept this record | Pending, after research review |
| D14 | Arm C delivery rule: phase-gated | **Decided** |
| D15 | Stage A: four per arm on #14; eight exit criteria; retry policy; Stage B proposal only, with separate authorization | **Decided** |
| D16 | Bonferroni, one-sided α = 0.025 per primary contrast | **Decided** |
| D17 | Stage B isolation level | Pending, after Stage A |

## Unresolved questions and next steps

- **Unknown: mediated delivery.** Can the chosen agent runtime receive modules through a harness-mediated channel for both progressive arms, without changing the treatment's nature? This needs a capability check on a real runtime, in #30/#32 capability verification or in a targeted Builder Garage engineering discovery if the maintainer requests one. It was not done here, because probing would invoke an agent.
- **Unknown: token usage.** Does that runtime expose per-session token usage? Same route as above.
- **Arm C phase grouping.** The skill revision chosen under D3 needs a predeclared phase grouping of its modules (D14).
- **Task freezing.** Each Stage B candidate task needs calibrated checks and frozen criteria before Stage B authorization.
- **Next steps:**
  - A research review of this revision.
  - Then maintainer acceptance (D13) and a focused PR to `main`.

  Functional issues #30–#32 stay blocked until then, and D17 follows Stage A.

## Sources and provenance

- [Issue #29](https://github.com/bdonaldharris/ThingAmaJig/issues/29), its [maintainer authorization](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7559489367) and the decision records for [D1–D12](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566119526), for [the D6 margins and D14–D16](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566376372), for [the D1 refinement on consumption](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566607267), and for [the delivered-bytes correction](https://github.com/bdonaldharris/ThingAmaJig/issues/29#issuecomment-7566889671), read 2026-12-09.
- Discovery records for Issues [#2](issue-002-purpose-scope-principles.md), [#3](issue-003-experiment-trial-lifecycle.md), [#4](issue-004-experiment-definitions-data-contracts.md), [#5](issue-005-agent-execution-instrumentation.md), [#6](issue-006-evaluation-evidence-reproducibility.md), [#7](issue-007-user-interfaces-research-workbench.md), [#8](issue-008-chirp-skill-loading-pilot.md) and [#9](issue-009-mvp-scope-implementation-roadmap.md), at `main` `73e64ae`. Their governing issues have no recorded decisions (checked 2026-12-09).
- [Pilot source index](../research/pilot-001-sources.md) and the [Issue #8 record](issue-008-chirp-skill-loading-pilot.md) for all pilot facts. The [original archive](https://github.com/user-attachments/files/35774917/builder-garage-research-pilot.zip) was not re-read.
- Builder Garage `skills/application-implementation-workflow`: 67,535 bytes at [`1e93bc7`](https://github.com/bdonaldharris/builder-garage/commit/1e93bc7a678e6020149a4746c7eb8229989809f1); 98,819 bytes with an added `references/` directory on `main` at `4bb18c1` (2026-12-08). Read through the GitHub contents API on 2026-12-09.
- [Builder Garage testbed](https://github.com/bdonaldharris/builder-garage-testbed) issue list, read 2026-12-09.
- The planning sample sizes for the combined rule come from a Monte Carlo simulation (equal true rates, one-sided α = 0.025, an Agresti–Caffo-adjusted Wald bound for the difference and a log-scale bound for the failure-rate ratio, 3,000–6,000 replicates per point). They were cross-checked against the normal approximations n = (z₀.₉₇₅ + z₀.₈₀)² · 2q(1−q) / 0.05² for the absolute condition and n = (z₀.₉₇₅ + z₀.₈₀)² · 2(1−q)/q / (ln 1.5)² for the ratio condition, where q is the full-arm failure rate. They are not validated for this design, and the final sizing should use an exact or score-based method and simulation with task structure. The 6/6 bound is the exact Clopper–Pearson 95% lower limit, 0.025^(1/6).
- Prepared with AI assistance (Claude Code). Choices marked Decided are the maintainer's; all others are recommendations.
