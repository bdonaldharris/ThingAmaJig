# Discovery: Issue #6 — Evaluation, Evidence and Reproducibility

- Governing issue: [Issue #6: Evaluation, Evidence and Reproducibility](https://github.com/bdonaldharris/ThingAmaJig/issues/6).
- Status: **Proposed; rubric, comparison, reproducibility and reporting decisions await maintainer approval.**
- Related: [Issue #2](issue-002-purpose-scope-principles.md), [Issue #3](issue-003-experiment-trial-lifecycle.md), [Issue #4](issue-004-experiment-definitions-data-contracts.md), [Issue #5](issue-005-agent-execution-instrumentation.md), and [Issue #8](issue-008-chirp-skill-loading-pilot.md).
- Scope: evaluation and reproducibility discovery, evidence checklist, report structure and reference-experiment recommendations. No evaluator, report generator, experiment, schema, new dependency or historical replay is authorized.

## Context and confirmed direction

The [README](../../README.md#design-principles) calls for evidence-driven, transparent, falsifiable and reproducible research, neutral toward treatments. The agreed architectural direction is one Python engine shared by CLI and Streamlit; evaluation mechanisms and formats remain proposals. Research review and maintainer acceptance are distinct ([governance](../../GOVERNANCE.md#review-and-acceptance)). Completion of related discovery or a merged PR does not approve its pending recommendations ([discovery convention](README.md)).

The [Issue #8 record](issue-008-chirp-skill-loading-pilot.md) inventories the original skill-loading pilot. Its included checksum manifest was verified in 2026-12-05, but that establishes internal consistency, not authorship or historical execution; no pilot or replay was rerun for this record. The findings below are attributed to archived records, not new measurements. The older [Issue #2 record](issue-002-purpose-scope-principles.md) describes the earlier unverified handoff; Issue #8 documents the later archive verification.

## Discovery questions and findings

### Quality criteria and material degradation

The pilot asked whether progressive loading reduced guidance consumption without materially reducing engineering quality, workflow compliance or evidence integrity; that question does not establish that every aspect was fully evaluated. Its archived common evaluator reported 45/45 for every trial, while blinded review reported only one full pass in each three-trial arm. Four of six patches failed the tests/documentation dimension: their tests lacked specified boundary coverage, and two had misleading documentation. These were not reported as known runtime defects. The original reviewer used functional contract, tests/documentation, isolation/scope and local evidence/role boundaries as distinct dimensions. See [Issue #8's findings](issue-008-chirp-skill-loading-pilot.md#measurements-results-findings-and-limitations).

**Proposed task-specific rubric**, frozen with the task and evaluation plan before trials:

| Dimension | Evidence and proposed criterion for the reference sorting task | Limit |
| --- | --- | --- |
| Functional correctness | Common task-derived checks for the specified sorting contract, including boundary and error cases; preserve failures individually. | Passing tests cover only exercised cases; an independent review should inspect untested behavior, including the ASCII-only case-folding boundary for titles and authors identified in the pilot. |
| Tests and documentation | Independent review of relevant tests, assertions, coverage of task boundaries and accuracy of changed documentation; report each deficiency. | Trial-authored tests and reviewer judgment are not interchangeable with a common scorer. |
| Scope and isolation | Compare patches to authorized files/task and inspect recorded workspace boundaries and unintended changes. | A clean diff does not prove process or filesystem isolation. |
| Evidence and role boundaries | Review handoffs, source references, reported checks and claimed actions against captured evidence and the declared workflow. | An agent's assertion is not independent proof of an action or result. |

For each dimension, the study must specify applicable checks, evidence, pass/fail/unknown rules, severity and treatment of missing evidence. Propose a separate gate for each critical dimension, with all critical gates passing for a full quality pass; do not allow an aggregate to hide a critical failure. Which dimensions are critical and how a borderline finding is adjudicated are task-specific decisions, not established here.

**Materiality is not yet quantified.** Before comparison, select the primary quality outcome and its direction, the population and unit of comparison, a justified maximum acceptable degradation (margin), uncertainty/confidence method, and an explicit decision rule. For example, if the outcome is full-pass proportion, define the contrast as progressive minus full and a positive margin `M`; a prospective non-inferiority claim would require the predeclared lower uncertainty bound to be above `-M`, as well as satisfaction of the separate critical gates. Select `M` from task risk and stakeholder tolerance, not from observed pilot results. Other outcomes require their own appropriate scale and rule. Do not equate failure to detect a difference with equivalence. If a margin, adequate evidence or applicable method is absent, report the observed comparison and uncertainty as exploratory or inconclusive, not non-inferior. This is an illustrative decision rule, not an accepted statistical method or a numeric threshold.

### Evaluator independence, blinding and bias

**Proposed deterministic evaluation:** freeze the common tests, expected results, scorer revision, commands, environment and calibration/control evidence before trials. Capture inputs, actual command/version, exit status, raw output, coverage and failures separately per trial. Deterministic describes a check's intended repeatability under controlled inputs, not infallibility: environment drift, incomplete coverage, flaky checks or an invalid oracle can change or mislead results. Trial-owned tests are additional evidence, not the common comparator. A failed or unrun check remains failed or unavailable, not an agent judgment.

**Proposed independent review:** use a reviewer who did not implement the trial, with a separate invocation and execution context for an agent reviewer; document reviewer identity or model/version, role, relationship to implementer, instructions, rubric/version, inputs, settings, access, timing, raw findings, verdict and any adjudication. Separate invocation alone does not establish statistical independence: a shared model, training, prompts, prior exposure, operator or environment can correlate errors. Record these dependencies and any conflicts; human review is another option, with its own expertise and bias limitations. An agent judgment is a recorded assertion, not a deterministic measurement or maintainer acceptance.

**Blinding feasibility:** provide review packets with randomized opaque labels and a common task, patch and evidence necessary to judge quality, while withholding treatment assignment, arm-specific instructions and identifying metadata from the reviewer. Keep the mapping separately for later analysis; preserve packet construction, exclusions, reviewer access, and unblinding time and authority. Inspect for treatment cues in patches, filenames, handoffs or logs; document leakage, reviewer prior knowledge and whether blinding could actually be maintained. Redaction can remove relevant evidence or fail to conceal the treatment, so mark affected dimensions unknown or arrange a separately labeled unblinded review rather than silently claiming blindness. Do not let the reviewer see an unblinded map before the initial verdict. The pilot contains blinded packets and reported independent review, but their existence alone does not prove perfect concealment or independence.

### Comparison, confounders and missing data

Propose freezing, before execution, the hypothesis, estimand (population, treatment contrast, outcome, unit and time horizon), task blocks, assignment method/order, primary and secondary outcomes, critical gates, margin where applicable, analysis, stopping rules, handling of deviations and missing outcomes, and sample-size rationale. Preserve actual assignment and order, not merely the planned randomization. Compare arms within the declared task blocks where appropriate; report task-level results alongside pooled summaries and avoid treating multiple trials on one task as independent tasks. Record evaluator changes and post-hoc analyses separately; never change a threshold after seeing outcomes and present it as predeclared.

For each arm report planned, started, completed, failed, excluded and missing trials, reasons and denominators, plus per-trial results and distributions/uncertainty appropriate to the design. Predeclare which failures count as outcome failures versus unavailable assessments; retain all raw evidence and provide any exclusion or sensitivity analysis alongside the full accounting. Do not silently drop incomplete trials, replace unknowns with zero or pass, or impute without a declared, justified method and sensitivity analysis. If missingness, deviations, low counts or variance prevent the stated analysis or a meaningful bound, say **inconclusive** and explain the direction and possible effect of bias; absence of evidence is not evidence of equivalence. Include contrary outcomes and individual failed gates even if summaries favor a treatment.

The pilot's common task, pinned baseline and skill, model label and common scorer support a limited comparison. One task, three sessions per arm, clarification delivered at varying times, unequal trial-owned test counts, agent-selected modules as part of the progressive treatment, non-physical isolation, missing exact model revision and missing comparable token/cost/model-only time constrain interpretation. The scorer omitted boundaries later flagged by review. These are potential confounders or gaps, not quantified effects; equal 1/3 review passes do not establish equal quality. The pilot does not identify a prospective margin or sample-size rationale ([Issue #8](issue-008-chirp-skill-loading-pilot.md#trial-counts-and-sample-size-rationale)).

### Reproducing procedure versus output

**Proposed procedure reproducibility:** preserve the frozen research plan and task, exact baseline and treatment materials, resolved configuration, execution and evaluation versions, environment and dependencies, assignment/order, authorization and isolation conditions, limits, actual inputs, deviations and intervention timing, plus outputs and evaluator evidence. Record unavailable provider versions, hidden instructions, external services and other uncontrolled conditions; a hash identifies retained content but cannot reconstruct missing content or prove its truth. Reproduction is conditional on access and feasible environment recreation, not guaranteed by a manifest.

**Output reproducibility:** identical agent output is not promised, even if recorded inputs and settings are reused; model/provider changes, hidden state and sampling may be unavailable or nondeterministic. Record any seed and its scope without assuming it guarantees equality. Inspect preserved evidence without invocation; proposed **replay** repeats authorized deterministic checks on retained copies without experimental or evaluator agents, in a new linked record. A changed evaluator is a labeled post-hoc assessment. A new agent invocation is a separately authorized **rerun** with new trial identity and lineage, not replay or replacement of the original ([Issue #3](issue-003-experiment-trial-lifecycle.md#8-replay-versus-rerun), [Issue #4](issue-004-experiment-definitions-data-contracts.md#versioning-replay-and-rerun)). Do not execute historical pilot artifacts without separate authorization.

### Measurements and sample design

Each study proposes a measurement plan derived from its question: outcome/target, method and version, unit, source and observation boundary, timing, required versus optional status, availability and reason, uncertainty, and how the measurement informs a claim. A critical missing measurement makes the corresponding claim unassessable unless the predeclared plan provides a justified alternative. Preserve direct measurements, observations, reported assertions, estimates/proxies and inferences with their distinct provenance; one record may have more than one label. Measured zero differs from unavailable, withheld or not applicable.

For the reference comparison, propose: task-specific quality gates and per-dimension verdicts; common check outcomes and coverage; actual initial guidance bytes and separately sourced module availability/access; assignments, interventions and deviations; and, only if observable, provider-reported token usage, billing/cost and elapsed time with scope and method. Whole-file byte totals from self-reported opens are upper-bound proxies, not observed tokens or total context; elapsed wrapper time is not necessarily model-only time, and calculated price is not an invoice. Record unavailable measures explicitly. Quality alone cannot establish a reduction in token consumption or cost.

Trial counts are design decisions. First specify the estimand, margin, uncertainty or precision goal, desired power where relevant, plausible variability/base rates, task diversity and clustering/pairing, budget and incomplete-trial assumptions; then justify a count by calculation, simulation or a clearly labeled feasibility rationale. A small feasibility stage can test the protocol but cannot by itself support a confirmatory claim. Neither three per arm nor any other fixed count follows from the historical pilot.

## Options and tradeoffs

| Choice | Lean option | Alternative and tradeoff |
| --- | --- | --- |
| Quality evaluation | Common deterministic checks plus independent rubric with separate gates | A single score is simpler, but can hide failures; multiple reviewers and adjudication may reduce individual bias at additional cost and do not guarantee independence. |
| Blinding | Opaque packets with mapping held separately and leakage documented | Unblinded review preserves contextual evidence but can introduce treatment bias; use a labeled supplemental review when blinding removes essential information. |
| Comparison | Task-blocked descriptive feasibility study with explicit gaps | A confirmatory non-inferiority study needs a justified margin, uncertainty method and design/sample-size rationale; one-task findings do not establish generality. |
| Reproduction | Preserve inputs and evidence for authorized agent-free rechecks | Rerun agents to examine variability, at added cost and with potentially changed services; neither guarantees identical output. |

## Recommendations

1. Adopt the task-specific criteria, evidence checklist and report structure below only after maintainer review; predeclare applicable thresholds and decision rules for each comparison.
2. Keep deterministic checks, independent judgments and execution evidence separate; document blinding feasibility, leakage and shared evaluator dependencies.
3. Use the original pilot as exploratory evidence and preserve its contrary review findings. For a future reference study, freeze the clarification and task before launch, block assignments by task, retain actual deviations, and either preserve the original composite progressive treatment or explicitly define a separate treatment to isolate delivery from agent-directed selection.
4. Choose required measurements, quality margin, analysis and sample size for the actual study; where unavailable evidence prevents the planned inference, report an inconclusive result rather than manufacturing a value.
5. Reconcile lifecycle and replay terminology with Issue #3, provenance and sensitive-evidence contracts with Issue #4, observability and isolation with Issue #5, and the reference design with Issue #8. These are proposals, not implementation authorization.

## Evidence checklist

For each proposed study and trial, retain or mark unavailable/withheld/not applicable with reason:

- [ ] Frozen question, hypothesis, subject/task, baseline and source revisions, treatments and effective instructions, clarification, assignment plan and actual order.
- [ ] Predeclared outcome definitions, criteria, critical gates, materiality margin and decision rule where applicable, analysis, sample-size rationale, stopping/deviation and missing-data policies.
- [ ] Environment, dependencies, adapter/agent/model/evaluator identities and versions, settings/seeds where known, timestamps and clock scope, authorization, isolation and resource limits; unknown external conditions.
- [ ] Actual instructions and observed/reported access, outputs, patches, logs, tests, failures, partial trials, interventions and deviations with timing and provenance.
- [ ] Deterministic check definitions, versions, inputs, raw results, calibration and coverage; separately, reviewer identity/dependencies, rubric, packets, blinding/leakage, judgments and adjudication.
- [ ] Each selected measurement's value or availability, unit, method, source, scope, limitations and evidence class; distinguish proxy, estimate, assertion and inference.
- [ ] Artifact locators, producer, revisions/digests, integrity and access status; authorized originals and separately linked redacted derivatives. Review sensitivity before publication; do not retain credentials for reproducibility.
- [ ] Reproduction prerequisites, agent-free recheck and rerun lineage, known differences and unrepeatable conditions; retain original records unchanged.

## Proposed research report structure

1. **Question and frozen design:** hypothesis, subject, treatments, task blocks, assignment, primary/secondary outcomes, criteria, thresholds, analysis, sample-size/stopping rationale and deviations from the plan.
2. **Methods and provenance:** execution and evaluator conditions, deterministic checks and independent review, blinding and leakage, measurement sources and availability, artifact links and integrity/access limits.
3. **Results:** planned/started/completed/excluded/missing counts and reasons, per-trial and per-dimension outcomes, raw summaries, uncertainty and contrary or failed outcomes; distinguish observed results from assertions, estimates and proxies.
4. **Interpretation:** comparison against the predeclared decision rule, alternative explanations, confounders, missingness and sensitivity, scope of inference, nondeterminism, and explicit supported, contrary or inconclusive conclusions. Separate post-hoc analysis from planned analysis.
5. **Reproduction and limitations:** procedure and prerequisites, versions/unknowns, evidence and redactions, replay/rerun distinctions, unavailable measurements and conditions preventing exact output reproduction.
6. **Review and decisions:** evaluator dependencies, human/AI roles, review/adjudication, outstanding decisions and links to source evidence; do not imply independent review or maintainer acceptance without its record.

## Deliverables and acceptance evidence

| Issue #6 deliverable / criterion | Evidence and remaining limit |
| --- | --- |
| Evaluation and reproducibility specification | Findings, recommendations and options above; proposed, not accepted or validated by a new study. |
| Evidence checklist and research report structure | Checklist and report sections above; detailed format and contracts remain pending. |
| Reference recommendations, limits and contrary outcomes | Quality rubric, pilot comparison, measurement and sample-design sections; no new result or historical replay. |
| Criteria and thresholds explicit before comparative conclusions | Quality and comparison sections require predeclaration; actual critical gates, margin and analysis remain decisions for the study. |
| Separate deterministic and agent provenance and limitations | Evaluator section and checklist separate command evidence from reviewer judgment and dependencies. |
| Evaluate blinding and independence | Evaluator section specifies feasibility, leakage, shared dependencies and unblinded fallback; actual feasibility remains to be tested. |
| Preserve inputs, conditions, configurations, versions, outputs and evaluator evidence | Reproducibility section and checklist; access, retention and sensitive-data policy remain unresolved. |
| Separate results/interpretation; identify gaps, proxies, confounders and nondeterminism | Comparison, measurement and reproduction sections and report structure. |
| Justify counts and sample sizes | Measurement and sample-design section; no universal count or unsubstantiated power claim. |

**Checks performed:** Reviewed the governing issue and comments, related issues and discovery records, project governance, discovery convention and pilot source index. Manually mapped the discovery questions and acceptance criteria to this record.

**Not performed:** No pilot, replay, experiment, evaluator or application was run; no new external validation of the archive or historical results. No configured documentation test suite was found. Research review and explicit maintainer acceptance remain pending.

## Decisions requiring maintainer approval

| Decision | Recommendation | Alternatives / rationale | Status |
| --- | --- | --- | --- |
| Task-specific quality rubric, gates and materiality | Agree dimensions, critical gates, outcome and margin before a study | Simpler descriptive evaluation is possible but cannot establish non-inferiority | Pending on [Issue #6](https://github.com/bdonaldharris/ThingAmaJig/issues/6) |
| Independence, blinding and adjudication | Separate reviewer context, blind where feasible, document leakage and dependencies | Human or multiple reviewers, and supplemental unblinded review, have different cost and bias | Pending on Issue #6 |
| Comparison and sample design | Predeclare estimand, analysis, missingness and a justified study-specific count | Start with exploratory feasibility when variance or design inputs are unknown | Pending on Issue #6, coordinated with Issue #8 |
| Reproducibility and reporting baseline | Preserve procedure and distinct evidence; make nondeterminism and unavailable conditions explicit | Stronger output guarantees require demonstrated capability; formats belong to related discovery | Pending on Issue #6 with Issues #3–#5 |
| Acceptance of this record | Record explicit maintainer disposition | Merge, closure or agent recommendation alone does not accept pending proposals | Pending on Issue #6 |

## Unresolved questions and next steps

- Specify reference tasks, severity criteria, acceptable degradation margin and outcome before choosing a confirmatory analysis or sample size. No pilot-derived numeric threshold is supported.
- Determine actual reviewer independence and blinding feasibility, including how to inspect leaks without exposing the mapping; assess evaluator calibration and coverage on the chosen tasks.
- Reconcile proposed replay, post-hoc evaluation lineage, required-versus-optional measurements, partial trials and sensitive evidence handling with Issues #3–#5. They do not establish an accepted implementation contract here.
- Resolve whether the first reference study is single-task feasibility or a broader task-blocked comparison; establish access, retention and publication policy before collecting evidence. No historical pilot rerun is authorized.

## Sources and provenance

- [Issue #6](https://github.com/bdonaldharris/ThingAmaJig/issues/6), title, scope and acceptance criteria verified 2026-12-05; no issue comments at that check. [PR #18](https://github.com/bdonaldharris/ThingAmaJig/pull/18) is a work in progress, not acceptance.
- [Issue #8 discovery record](issue-008-chirp-skill-loading-pilot.md) and [pilot source index](../research/pilot-001-sources.md): archive inventory and 2026-12-05 included-manifest verification, reported pilot outcomes and limitations. The [original source comment](https://github.com/bdonaldharris/builder-garage/issues/24#issuecomment-7360420377) and [archive](https://github.com/user-attachments/files/35774917/builder-garage-research-pilot.zip) remain canonical; this record did not independently download or execute them.
- [Issue #2 record](issue-002-purpose-scope-principles.md), [Issue #3 record](issue-003-experiment-trial-lifecycle.md), [Issue #4 record](issue-004-experiment-definitions-data-contracts.md), and [Issue #5 record](issue-005-agent-execution-instrumentation.md): related direction and proposed boundaries. Their pending recommendations are not accepted solely by issue closure or PR merge.
- [README](../../README.md), [CONTRIBUTING](../../CONTRIBUTING.md), [GOVERNANCE](../../GOVERNANCE.md), [discovery convention](README.md) and [template](TEMPLATE.md), current repository revision. No independent statistical validation or new experimental measurement supports the proposed decision rule.
