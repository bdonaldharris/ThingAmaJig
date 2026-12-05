# Discovery: Issue #8 — Preserve and Document Chirp's Initial Research Pilot

- Governing issue: [Issue #8: Preserve and Document Chirp's Initial Research Pilot](https://github.com/bdonaldharris/ThingAmaJig/issues/8)
- Status: Proposed; no maintainer acceptance of this record or its recommendations is recorded.
- Related issues and records: [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2) and its [discovery record](issue-002-purpose-scope-principles.md); [Issues #3–#7](https://github.com/bdonaldharris/ThingAmaJig/issues/3), [#4](https://github.com/bdonaldharris/ThingAmaJig/issues/4), [#5](https://github.com/bdonaldharris/ThingAmaJig/issues/5), [#6](https://github.com/bdonaldharris/ThingAmaJig/issues/6), and [#7](https://github.com/bdonaldharris/ThingAmaJig/issues/7); [Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9); [Research Experiment 001 source index](../research/pilot-001-sources.md).
- Scope and exclusions: Preserve and assess evidence for the original full-versus-progressive skill-loading pilot and derive proposed requirements for a first reference experiment. This is documentation-only. It does not rerun the pilot, modify Builder Garage or its testbed, implement harness functionality, or approve any proposal.

## Context and confirmed direction

ThingAmaJig's agreed direction is a shared Python research engine with a CLI and lightweight Streamlit interface. Builder Garage is a research beneficiary, not a runtime or architectural dependency. The pilot informs research requirements; it does not establish a harness design or authorize changes to Builder Garage. [README](../../README.md#architectural-direction); [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2).

The maintainer's [Research Experiment 001 record on Builder Garage Issue #24](https://github.com/bdonaldharris/builder-garage/issues/24#issuecomment-7360420377) links the [original research archive](https://github.com/user-attachments/files/35774917/builder-garage-research-pilot.zip). The original archive is retained at that source URL and was not rewritten or copied into this repository. This record distinguishes what was verified about the supplied bundle from what the archive reports about the experiment. Checksum validation establishes consistency with the included manifest; it does not independently establish authorship, prove that a recorded command was run, or validate the truth of a result.

## Discovery questions and findings

### Original artifacts, verification records, and preservation

The cited attachment was downloaded on 2026-12-05. It is a 183,553-byte ZIP with 132 entries: 107 files (including `SHA256SUMS`) and 25 directory entries. Its measured SHA-256 is `fe8f6b67ca8b62a2da57733844b00284d433490c33d9cf75ac668a5ffd13b2d7`. The included manifest has 106 entries, and all 106 files it lists passed `sha256sum -c`. The archive hash is a local verification value, not a publisher-signed checksum.

| Archive contents | Inventory and purpose |
| --- | --- |
| `README.md`, `REPORT.md`, `REVIEW.md`, `SHA256SUMS` | Bundle instructions and boundaries; original reported results; independent blind review and verdicts; file-integrity manifest |
| `inputs/` (7 files) | Assignment, baseline and replay logs, environment and revision information, guidance-byte records, launch prompt, and archived replay scores |
| `fixtures/` (7 files) | Pinned baseline tarball, full skill, task and clarification, test/evaluation material, and a Builder Garage license copy |
| `results/` (54 files) | Six trial captures, patches, handoffs, scoring outputs, and test/build logs |
| `blind-packet/` (21 files) | Six anonymized review packets, reviewer rubric and task, and baseline application |
| `calibration/` (10 files) | Pinned-baseline and historical-positive control scores and logs |
| `capture.py`, `prepare.py`, `replay.py`, `score.py` | Capture, preparation, archived-score replay, and scoring utilities; inspected as artifacts, not executed |

The source comment reports that all 106 manifest entries were previously verified and that Chirp replayed the six patches. The download now verifies the manifest against the files in the supplied archive. The archive also contains replay scripts, `inputs/replayed-scores.json`, and replay logs. I did **not** run any script or replay a trial; those records remain archived execution evidence and reported claims, not fresh execution by this discovery.

The archive's `README.md` explicitly says the bundle is research data, not a Builder Garage release, review, acceptance, or verification record. It describes the baseline as a fixture without Git history or remote configuration. The original source comment and archive report state that no Builder Garage or testbed refs, issues, PRs, releases, or verification records were changed during the pilot. `inputs/environment.json` records the before/after ref observations. Those are preserved as the original authors' records; this discovery did not independently audit the historical worktrees or ref observations.

**Preservation plan:** Keep the original GitHub attachment as the canonical artifact, unchanged, and retain its durable URL, measured archive hash, included manifest result, and inventory here and in the [source index](../research/pilot-001-sources.md). Do not replace it with a repackaged copy. If the attachment becomes unavailable, a separately authorized preservation copy should retain the original bytes and provenance and be reviewed for sensitive content before publication.

### Pilot question, hypothesis, treatments, and conditions

The original question was whether progressive, on-demand skill loading could reduce guidance consumed without materially reducing engineering quality, workflow compliance, or evidence integrity. It investigated instruction delivery, not replacing the engineering guidance itself. The source presents the question as a research hypothesis, not a demonstrated general rule.

| Element | Original pilot record |
| --- | --- |
| Subject and task | Builder Garage Testbed Issue #14, adding sorting to the reading-list API; the issue confirms the task scope. |
| Baseline and guidance | The archive's `inputs/environment.json` records baseline commit `665a4ace0d09f974a8291bbd1c71ac27c7698ec0` and tree `c8c4d5c16f5de4bad7b94934a5aa789b8e9ff45b`. It records Builder Garage skill commit `1e93bc7a678e6020149a4746c7eb8229989809f1`, path `skills/application-implementation-workflow/SKILL.md`. The skill commit resolves in GitHub; the testbed baseline commit also resolves. |
| Treatment A — full loading | Three fresh sessions received the complete implementation skill before work. The archived initial guidance size is 67,535 bytes. |
| Treatment B — progressive loading | Three fresh sessions received mandatory foundational guidance and an index of ten supporting modules; agents selected additional guidance at their discretion. Initial guidance is 4,952 bytes. The archive's whole-file-size upper bounds for self-reported opened guidance range from 16,135 to 27,531 bytes across the three trials. |
| Assignment and session conditions | Six fresh sessions, one per trial; the same model label (`gpt-6.2-sol`) and reasoning effort (`medium`); each implementation had an 8-minute budget. The exact model revision is unavailable. The nested Codex CLI could not run in the cloud environment, so fresh sessions without inherited conversation were used. |
| Shared evaluation | A common 45-check behavioral evaluator, trial-owned tests, type checks/builds, and an independent reviewer using a treatment-blinded packet and common rubric. The archive includes a pinned-baseline calibration and a historical-positive scorer control. The per-arm `TASK.md` differed by design: each contained the common task plus arm-specific instructions, and archive capture metadata records differing `task_sha256` values. |
| Isolation and intervention | Trials were limited by directory ownership and instructions, not physically isolated filesystems. A common task clarification was delivered after launch at varying points; it was included in the archive for future use. The report says there was no direct user intervention in individual trials. |

**Identifier discrepancy:** Builder Garage Issue #24's source comment gives `665a4ace0d09f974a8291bbd1c71ac7698ec0`, a 37-character value that does not match the valid 40-character commit in the archive's `inputs/environment.json`. Issue #8 copied this truncated identifier in its handoff text. The archive's 40-character value resolves to a testbed commit. Use the archive's pinned identifier when referring to the recorded baseline; retain this discrepancy as a source-record correction, not as evidence that the baseline fixture was freshly recreated.

### Measurements, results, findings, and limitations

The table below faithfully summarizes the archived `REPORT.md`, `REVIEW.md`, and score records. These are verifiable contents of the supplied, manifest-checked archive; the checks and review were not independently rerun for this record.

| Measure or finding | Full loading (A) | Progressive loading (B) | Evidence class and interpretation |
| --- | ---: | ---: | --- |
| Initial guidance bytes | 67,535 | 4,952 | Recorded file-size measurement. The report calculates a 92.7% reduction in initial text size; bytes do not measure model tokens or context consumption. |
| Common behavioral evaluator | 45/45 in all 3 trials | 45/45 in all 3 trials | Archived objective scorer output; not a fresh run here. |
| Type checks and builds | 3/3 successful | 3/3 successful | Archived command outcomes. |
| Trial-owned tests | J2L: 18; P6M: 17; R4V: 16 | N7C: 16; Q8F: 16; T3H: 16 | Archived command outcomes. The arms did not have equal trial-owned test counts. |
| File-scope and local evidence/role-boundary criteria | 3/3 each | 3/3 each | Archived review and handoff classifications. |
| Full independent-review passes | 1/3 | 1/3 | Archived blinded review verdicts; only two of six patches passed every review dimension. |

The archived reviewer reports all six patches passed the functional contract and isolation/scope dimensions. Four failed the tests/documentation dimension: their own tests did not demonstrate the ASCII-only case-folding boundary for titles and/or authors, and two README changes misleadingly implied the trial change had shipped in an earlier stack. The reviewer describes these as test-coverage/documentation deficiencies, not known runtime defects. Both arms had the same full-review pass rate (1/3). The archive therefore does not demonstrate that progressive loading materially reduced engineering quality, nor that it was quality-equivalent. It does show that a perfect common evaluator score did not guarantee a full independent-review pass.

The archived pinned baseline passed its 14 existing tests and 6/45 common checks. The archived historical-positive scorer control passed 45/45 and was not shown to implementers. These calibrate the reported evaluator; they are not pilot treatment trials.

| Evidence type | What is present | What is not established |
| --- | --- | --- |
| Directly recorded | Initial instruction-file byte sizes; trial assignments; test/build/scorer outputs; patches and handoffs; blinded review criteria and verdicts; environment and revision records; archived replay outcome records. | Not all direct records establish the requested inferences. |
| Estimated or proxy | Progressive cumulative guidance byte ranges are upper bounds calculated from whole files agents reported opening. | They are not actual text transmitted, token counts, or context use. |
| Unavailable | Archive and handoff content do not provide comparable model token consumption, cost, model-only execution time, exact underlying model revision, or physically isolated filesystems. | These measurements cannot be reconstructed from the available record. |
| Not independently verified here | The attached archive and source comment provide historical records and a checksum-verifiable bundle. | Fresh trial execution, archived replay execution, live historical branch-ref observations, and task behavior against a running application remain unverified here. |

The archive identifies important controls and confounders. The arms shared one task, pinned baseline and skill revision, model label and reasoning effort, common evaluator, and blinded review method. However, the task clarification arrived after launch at different times; agent-directed module selection is part of Treatment B and cannot be separated from progressive delivery in this comparison; only one task and three trials per arm were used; exact model revision and token/cost/time measures are missing; and directory/instruction boundaries do not provide filesystem isolation. The behavioral scorer also omitted non-ASCII sorting boundaries later identified by the reviewer. These limits prevent a general claim about task families, risk levels, cost, or equivalence.

### What “materially reducing engineering quality” should mean next

The pilot used a strict, multidimensional review gate: functional contract, tests/documentation, isolation/scope, and local evidence/role boundaries all had to pass for a full review pass. It did not establish a prospective non-inferiority margin or a validated definition of material degradation. Its `1/3` full-pass result in each arm is too small to set such a threshold.

**Proposal:** Before the next comparison, define quality dimensions and minimum acceptable outcomes against the actual task. Keep deterministic task checks separate from independent engineering review; use a treatment-blinded reviewer and a rubric that covers test adequacy, documentation accuracy, scope, and evidence. Agree an explicit materiality/non-inferiority margin and decision rule before trials begin. Do not select a numeric threshold from this pilot alone. Report any outcomes that fail separate quality gates even when a combined average or automated score is high.

### Controls, confounders, and alternatives for a reference experiment

The pilot supports retaining a tightly controlled comparison of full versus progressive delivery as the reference question. Freeze the task, acceptance criteria, evaluation rubric, clarification, treatment materials, baseline, and analysis before launch. Randomize fresh trial assignments within a task block and preserve the same subject snapshot and evaluator across arms. Record intervention timing rather than relying on recollection. Keep reviewers blinded where feasible, and keep automated scoring and review findings distinct.

The smallest repeat on the same task would improve protocol and instrumentation checks but would not address task-specific generalizability. A broader confirmatory comparison should include tasks from more than one relevant risk/complexity stratum and block or pair treatment assignments by task; otherwise task difficulty can be confused with treatment. If the aim is to isolate progressive delivery from agent-directed selection, define a deterministic loading rule or a separate treatment rather than silently changing the original Treatment B.

### Trial counts and sample-size rationale

The historical six-session design had three trials per arm. The source does not explain why that count was selected, and the archive contains no power analysis, precision target, or variance estimate that would justify it for confirmatory inference. It is therefore a description of the pilot, not a recommended fixed sample size.

**Proposal:** First settle the primary outcome, quality margin, expected variability/base rate, acceptable uncertainty, desired power/confidence, number and diversity of tasks, and anticipated incomplete trials. Then calculate or simulate an appropriate sample size for the selected design, including task clustering or pairing. A small feasibility stage may validate task freezing, assignment, instrumentation, scoring, and blinding, but its results should remain exploratory. Do not treat a chosen number of runs as adequate merely because it matches the original pilot.

### Requirements traceable to this pilot

These are proposed requirements for the first reference experiment, not accepted architecture or implementation scope:

1. Preserve exact task, subject/baseline, skill/treatment versions and hashes, assignments, model label/settings, environment, and any clarification or human intervention.
2. Record what guidance was initially provided and what supporting modules were actually made available/opened, with provenance. Label file-byte totals separately from actual token/context measurements; record token/cost/timing as unavailable when the execution environment cannot expose them.
3. Retain each trial's patch, handoff, automated test/build/scorer outputs, reviewer packet/rubric/verdict, and source references without conflating agent assertions, automated results, reviewer judgments, and interpretation.
4. Allow preserved evidence to be re-inspected or rescored without invoking agents; a new agent execution is a new trial, not replay of the original.
5. Record the isolation mechanism and its limitations. The pilot's directory ownership was not a security sandbox; preserve the rule that experimental changes do not touch Builder Garage or testbed main/staging refs.
6. Predeclare quality criteria, the materiality margin, primary outcome, analysis and sample-size rationale before comparative conclusions.

The actual pilot does **not** justify a database, distributed runner, production agent adapter, deterministic instruction router, universal schema, or mandatory token API. Those remain proposals for their owning discovery issues unless a specific experiment demonstrates the need.

## Options and tradeoffs

| Design choice | Lean option | Alternative | Tradeoff / present position |
| --- | --- | --- | --- |
| Preserve original bundle | Retain and cite the existing immutable attachment plus its hash and verification record | Duplicate the ZIP in this repository | The upstream attachment is accessible and its manifest verifies. Prefer the original, avoid a second copy, and record a fallback preservation decision if it becomes unavailable. |
| First comparison | Repeat full vs progressive with the same task for protocol validation | Immediately broaden to several task types | Same-task repetition is simpler but remains task-specific; broader tasks improve scope only if task is blocked/randomized and the design is sized appropriately. |
| Guidance measurement | Preserve exact text/materials, file-byte counts, and module-access evidence | Treat bytes as tokens or require a specific provider API | Byte sizes are observable proxies; actual tokens are preferable when available but cannot be assumed. |
| Quality decision | Separate objective checks and blinded rubric dimensions; predeclare a margin | Use the common evaluator or a single aggregate score alone | The pilot's 45/45 scores missed review deficiencies. A composite can hide failures; separate gates and explicit missing evidence are safer. |
| Sample size | Derive from outcome, margin, uncertainty, task structure, and feasibility | Reuse three runs per treatment | The pilot provides no statistical basis for three per arm. A feasibility stage is not confirmatory evidence. |

## Recommendations

1. Preserve the upstream archive unchanged and maintain its provenance and integrity result in this record and the source index; do not claim independent replay.
2. Use the pilot question as the proposed reference question, but operationalize engineering quality and “materially” before selecting sample size or running confirmatory trials.
3. Preserve the pilot's two-arm distinction if testing its original composite comparison; if isolating instruction delivery from agent-directed selection, define a separate treatment explicitly.
4. Require frozen task/rubric/clarification, treatment assignment, exact inputs, actual guidance-access records, and distinct automated and blinded-review evidence.
5. Treat the six trials as exploratory. Determine confirmatory sample size only after specifying the estimand, margin, uncertainty/power target, task blocks, and plausible variability.
6. Reconcile detailed lifecycle, data-contract, instrumentation, evaluation, interface, and MVP proposals through Issues #3–#7 and #9. This record authorizes no implementation.

## Deliverables and acceptance evidence

| Issue #8 deliverable / acceptance criterion | Evidence and location | Status / limitation |
| --- | --- | --- |
| Verified artifact inventory with source locations and preservation plan | Artifact inventory and preservation plan above; original [attachment](https://github.com/user-attachments/files/35774917/builder-garage-research-pilot.zip); 106/106 listed file hashes verified | Access and internal consistency verified; no publisher signature and no replay performed. |
| Faithful pilot report separating evidence from interpretation | Question, treatments, conditions, archived findings, evidence classes, controls, and limitations above | Findings are accurately attributed to archived records; no fresh outcome measurement is claimed. |
| Hypotheses, methodology, treatments, conditions, evaluation, measurements, findings, limitations | Sections above and source archive `REPORT.md`, `REVIEW.md`, `inputs/`, and `results/` | Covered; unavailable items explicitly identified. |
| Gap register and proposed reference experiment requirements | Evidence table, confounders, quality definition, sample-size rationale, requirements, and approval table | Proposed only; decisions remain with maintainers and related issues. |
| Every claimed result traceable to supplied evidence; missing evidence explicit | Result table cites `REPORT.md`, `REVIEW.md`, and archived scores through the attachment | No claims of token use, cost, model-only time, equivalence, or fresh replay. |
| Original artifacts and provenance preserved without rewriting findings | Existing attachment retained unchanged; source URL, archive hash, manifest count and inventory recorded | No copy added to this repository. The preservation destination remains the original GitHub attachment. |
| Builder Garage verification history preserved | Archive states no refs, verification records, issues, PRs, or releases were changed; `inputs/environment.json` records historical ref observations | This discovery did not modify either source repository; historical claims are not independently replayed or audited. |
| Work isolated from testbed main and staging | Pilot report and `inputs/environment.json` say trial work used isolated directories and before/after refs matched; this task changes only ThingAmaJig documentation | Historical isolation is based on archived evidence; it was directory/instruction isolation, not a filesystem sandbox. |
| Sample-size recommendations justified without assumptions | Sample-size section identifies the absent design rationale and recommends deriving `n` from a predeclared estimand, margin, uncertainty, and task structure | No unsupported numeric sample size is recommended. |

**Checks performed:** Verified Issue #8's title/body and comments; read linked Issues #2–#7 and #9 and checked their comments for recorded decisions; fetched the cited Builder Garage Issue #24 comment and Testbed Issue #14; downloaded the original attachment; recorded its SHA-256; verified all 106 entries in `SHA256SUMS`; confirmed the archived skill revision and 40-character testbed baseline commit resolve in GitHub; inspected archive reports, review, metadata, fixtures, and score records.

**Not performed:** No archived script, test, trial, or replay was executed. No Builder Garage or testbed branch/ref was changed. No live branch history, historical workspace, model output, token usage, cost, or model timing was independently verified. No software or documentation test suite exists for this discovery-only change.

## Decisions requiring maintainer approval

| Decision | Recommendation | Alternatives / rationale | Status / decision link |
| --- | --- | --- | --- |
| Canonical preservation location | Continue relying on the original user-attachment URL and preserve its hash/inventory in repository docs | Add an unchanged repository copy only if the original becomes inaccessible or maintainers require local archival | Pending on [Issue #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8) |
| Quality dimensions and materiality margin | Agree criteria and margin before the next experiment; do not derive them from this pilot | Select task-specific criteria from the target risk and requirements | Pending; coordinate with [Issue #6](https://github.com/bdonaldharris/ThingAmaJig/issues/6) |
| Confirmatory design and sample size | Plan after outcome, margin, uncertainty target, task strata, and variability are specified | Use a separate exploratory feasibility stage first | Pending; coordinate with Issues #6 and #9 |
| Accept this discovery record and its proposed requirements | Record explicit maintainer disposition on Issue #8 | PR existence or agent recommendation is not acceptance | Pending on [Issue #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8) |

## Unresolved questions and next steps

- Decide whether the upstream attachment alone satisfies long-term preservation needs; do not duplicate or alter it without a reason.
- Preserve the source-comment and handoff discrepancy while adopting the archive's valid 40-character baseline SHA in this record and the source index.
- Agree the definition of material quality degradation, review rubric, primary outcome, and non-inferiority margin through Issue #6.
- Decide whether the next experiment repeats this single task for feasibility or samples multiple task/risk strata for generalization.
- Choose treatment assignment, actual guidance-access instrumentation, and sample size only after the outcome and analysis are specified.
- Reconcile proposals with Issues #3–#7 and derive MVP/implementation readiness through Issue #9. No decision or implementation authorization is inferred here.

## Sources and provenance

- [Builder Garage Issue #24, Research Experiment 001 comment](https://github.com/bdonaldharris/builder-garage/issues/24#issuecomment-7360420377), maintainer-authored primary record. It reports the question, protocol, results, limitations, and historical verification claims.
- [Original `builder-garage-research-pilot.zip`](https://github.com/user-attachments/files/35774917/builder-garage-research-pilot.zip), downloaded 2026-12-05; measured SHA-256 `fe8f6b67ca8b62a2da57733844b00284d433490c33d9cf75ac668a5ffd13b2d7`; all 106 entries in the included manifest verified. The archive's own contents and execution records are not a publisher signature or fresh replay.
- [Builder Garage Testbed Issue #14](https://github.com/bdonaldharris/builder-garage-testbed/issues/14), task definition for reading-list sorting.
- [Testbed baseline commit](https://github.com/bdonaldharris/builder-garage-testbed/commit/665a4ace0d09f974a8291bbd1c71ac27c7698ec0), the full identifier in archived `inputs/environment.json`; [Builder Garage skill commit](https://github.com/bdonaldharris/builder-garage/commit/1e93bc7a678e6020149a4746c7eb8229989809f1), recorded skill revision.
- [Issue #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8) and linked Issues #2–#7 and #9, checked 2026-12-05 for scope and related decisions. No comments were present on Issues #2–#8 or #9 at the time checked.
- ThingAmaJig [README](../../README.md), [discovery convention](README.md), [template](TEMPLATE.md), and [pilot source index](../research/pilot-001-sources.md), checked 2026-12-05.
