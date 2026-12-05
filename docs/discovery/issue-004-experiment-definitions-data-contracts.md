# Discovery: Issue #4 — Experiment Definitions and Data Contracts

- Governing issue: [Issue #4: Experiment Definitions and Data Contracts](https://github.com/bdonaldharris/ThingAmaJig/issues/4).
- Status: **Proposed; no contract or technology choice accepted by this record.**
- Related: [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2) ([purpose record](issue-002-purpose-scope-principles.md)), [Issue #3](https://github.com/bdonaldharris/ThingAmaJig/issues/3) ([lifecycle record](issue-003-experiment-trial-lifecycle.md)), [Issue #5](https://github.com/bdonaldharris/ThingAmaJig/issues/5), [Issue #6](https://github.com/bdonaldharris/ThingAmaJig/issues/6), and [Issue #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8) ([pilot record](issue-008-chirp-skill-loading-pilot.md)).
- Scope and exclusions: Discovery and illustrative contracts only. This is not a production schema, validator, application, database, or authorization to implement one.

## Context and confirmed direction

The [README](../../README.md#design-principles) calls for reproducibility, isolation, transparency, falsifiability, and neutrality toward treatments. The agreed direction is one Python research engine shared by a CLI and lightweight Streamlit UI; YAML, Pydantic, JSON/JSONL, Markdown reports, and filesystem storage are **proposals**, not accepted selections ([technology direction](../../README.md#technology-direction)). The [contribution guidance](../../CONTRIBUTING.md#research-submissions) separates evidence from interpretation and requires missing information to be explicit.

**Evidence and limits:** The [Issue #8 record](issue-008-chirp-skill-loading-pilot.md) inventories a historical pilot with pinned inputs, six trials, patches, evaluations and reported results. Its archive's included manifest was checked, but that does not establish authorship or independently verify execution, and no pilot or replay was rerun. Guidance bytes and self-reported file access are not observed token consumption. The older [Issue #2 record](issue-002-purpose-scope-principles.md#what-minimum-evidence-makes-an-experiment-useful-and-its-limitations-understandable) describes the earlier, unverified handoff; Issue #8 documents the later verification. Neither establishes a validated universal contract. The designs below are inferences and proposals, not measurements from a new experiment.

## Discovery questions and findings

### Entities, relationships, and trial inputs

The following refinements retain the [initial vocabulary](../../README.md#initial-research-vocabulary) and align provisionally with [Issue #3](issue-003-experiment-trial-lifecycle.md#1-vocabulary-and-contract-reconciliation):

| Entity | Proposed meaning and relationship |
| --- | --- |
| Experiment | Versioned question, hypothesis, controls, comparison and evaluation plan. A run references one frozen revision. |
| Treatment | A specified strategy and configuration selected for a trial; a control arm is also a treatment, not necessarily the baseline. |
| Baseline | Identified starting state or fixture of a subject, not a comparison arm. Preserve its resolved revision and source. |
| Subject | Authorized task, application or repository under study, including task input and its revision. |
| Run | One planned batch of trials against a frozen experiment revision; preserve order and planned, started, and not-started membership. |
| Trial | One treatment execution under recorded conditions, with execution outcome and evaluation separately identifiable. Allocate distinct identities for subsequent executions. |
| Agent Adapter | Mechanism for invocation and observation; record identity, version, capabilities and effective configuration, not just agent name. Issue #5 owns execution semantics. |
| Evaluator | Mechanism or human procedure assessing evidence; record its identity, version, criteria and inputs separately from execution. Issue #6 owns validity and independence. |
| Measurement | A qualitative or quantitative result with availability, evidence class, method, units where applicable, and source references; it need not be a direct observation. This refines the README's observed-result shorthand to represent estimates and assertions without relabeling them observations. |
| Artifact | Captured input, output, log, patch, report or other evidence, with producer, provenance, availability, sensitivity and integrity metadata. |

**Proposed minimum trial envelope:** identity and parent run/plan position; frozen experiment revision and digest; subject/task and exact baseline source/revisions; treatment and resolved configuration; initial prompts/instructions, supplied files and their revisions/digests; adapter, agent/model label and exact version if known, settings, evaluator and rubric versions; environment, dependencies, isolation and authorization scope, time, seed if applicable, and declared stopping/measurement policy. Record unknown, unavailable, not applicable, or withheld values with reasons rather than inventing them. Record actual deviations, interventions and their timing/recipients separately from intended conditions. Preserve agent outputs, events, failures, evaluation inputs/results, and limitations, even for incomplete trials. External services and nondeterminism can prevent exact repetition despite a complete record.

IDs below are illustrative opaque identifiers scoped by type; references include type and ID, not mutable paths alone. A frozen definition and effective trial configuration should be identifiable independently of a run. Exact ID generation, digest canonicalization, and which environment fields are required for each study remain decisions.

### Measurements, evidence, and interpretation

Propose separate fields for **availability** (`available`, `unavailable`, `withheld`, or `not applicable`, with reason), value and data type, unit or explicit unitless/qualitative designation, method and version, time, producer, and source references. Zero, an empty observation, and unavailable are different; unavailable/withheld values must not silently become zero. A qualitative observation retains its scale or free-text method. A numerical estimate carries method, assumptions and uncertainty where known. A proxy names the target and why it is only a proxy. A manual assertion identifies its claimant; an inference cites supporting evidence and reasoning. Labels can coexist: a proxy can be an observed byte count while its use as a token proxy is an inference. No class implies correctness or independence.

Events capture what a named producer recorded, with sequence/time, trial link, kind and source. Source events and immutable artifacts are referenced by ID plus locator and digest when available; a measurement cites those sources and its method. An evaluation or report cites measurements and sources and keeps conclusions, reasoning, contrary evidence and limitations separate. A missing, inaccessible, redacted, or unverified source remains explicitly so; a link or digest alone does not establish truth, authorship, or authorization. Issue #5 must resolve instrumentation coverage and clocks; Issue #6 must resolve comparison, uncertainty, missingness and evidentiary sufficiency.

### Versioning, replay, and rerun

Propose a contract-family identifier and explicit version on each definition, run/trial, event, measurement, artifact and evaluation record, distinct from the version of the experiment, treatment, adapter, evaluator and source content. Resolve and freeze the complete effective definition/configuration before dispatch; a subsequent edit produces a new linked revision, never changes an existing run. Preserve raw input bytes or an authorized immutable reference, content digest and validation outcome where possible.

Readers should recognize supported versions and reject or quarantine unknown versions rather than silently reinterpret them. Preserve original bytes and version; any migration is a new derived record with source ID/digest, migration tool/version, time, and loss or gaps recorded. Never replace source evidence or claim lossless conversion without validation. Whether compatibility is major/minor, how long old versions remain readable, and migration policy are pending; no universal guarantee is established.

Proposed validation has distinct stages: parse safely and identify the contract version; check required fields, types and availability/value consistency; resolve references and check digests when accessible; then check study semantics such as treatment membership and baseline compatibility. Report which stage failed and which checks could not run, without treating inaccessible evidence as valid or fabricating it. Validate a frozen plan before dispatch and preserve partial failure evidence even if it cannot pass a complete-result check. Validation establishes conformance to declared rules, not scientific validity or truth.

**Replay** here follows Issue #3's proposal: agent-free verification or deterministic checks on retained evidence, producing a separate linked replay record, not a new execution or altered result. A changed evaluator produces a separately linked post-hoc assessment; agent-based reassessment is not replay and requires separate authorization. **Rerun** invokes an agent again under a newly recorded run/trial and links its source trial and intended reused inputs; record actual effective inputs and differences. Reuse may be impossible when inputs are missing, inaccessible, withheld, or a service version is unavailable. Neither operation guarantees identical outputs. Issue #3's proposed lifecycle and Issue #6's reproducibility terms require reconciliation before acceptance.

### Partial writes, sensitivity, integrity, and portability

Propose writing a new record or artifact to a temporary location, validating and flushing it, then publishing atomically where the filesystem supports it; record persistence failures and reconcile incomplete writes rather than treating them as completed results. Atomic rename alone does not guarantee durable storage across crashes or cross-filesystem moves. For streams, retain only complete validated entries and identify truncated tails and unknown intervals; never fabricate missing events. A manifest can identify expected files, versions, sizes and digests, availability and completeness; it is not proof of authenticity. Append-only logical history, distinct identities and linked corrections protect original evidence even if physical storage does not enforce immutability.

Classify artifacts before capture/export, minimize secrets and personal/confidential data, and restrict access according to authorization. Record a withheld/redacted artifact's existence, reason, permitted metadata and relationship to its source without publishing sensitive content; keep an authorized original separately only when policy permits. Do not put secret values in configuration, logs, examples, reports, or digests of guessable secrets. Encryption, access-control implementation, retention, consent, redaction verification and deletion obligations remain policy decisions; a local directory is not a security boundary. Follow [SECURITY.md](../../SECURITY.md) for security concerns.

For portability, prefer a self-describing export with relative locators, contract versions, manifest and digests, with external or inaccessible references marked explicitly. Prevent path traversal and do not assume paths, permissions, clocks, platforms, external services or agent versions transfer unchanged. An integrity check detects changes against a trusted digest, not a maliciously replaced manifest or historical authenticity. Export cannot promise a self-contained replay when evidence is withheld or missing.

One possible organization is an export root with a manifest and separately indexed frozen definitions, runs and their ordered trial records, events, measurements, evaluations, and artifacts. Trial records reference evidence by ID; artifact locators are relative to the export root when included, and explicit external/withheld entries otherwise. Later evaluations and migrations are additional indexed records, not changes to original entries. This is a conceptual arrangement, not a required directory tree, file format, or guarantee that sensitive content may be exported.

## Illustrative non-executable examples

All names, values, identifiers, times and relationships below are **fictional**, not pilot results or a proposed production serialization. Each row describes a separate record; indentation implies no schema. `contract v1` is an example label, not a selected versioning rule.

### Definition and run

| Record | Illustrative contents |
| --- | --- |
| Definition `exp-E@r1`, contract v1 | Question: does instruction delivery affect task completion? Hypothesis: outcomes may differ. Subject `subject-S` task revision `task-3`; baseline `base-B` source revision `rev-42`, digest `sha256:…`. Treatments `treatment-A@1` (full instructions) and `treatment-B@1` (progressive); same task, baseline and evaluation criteria. Planned measurements: elapsed seconds, instruction bytes, token use, qualitative review. Frozen definition digest `sha256:…`. |
| Run `run-R1`, contract v1 | Definition `exp-E@r1` and digest above; ordered plan position 1 = `trial-T1` / A, position 2 = `trial-T2` / B. Both started; T1 completed, T2 timed out and the run is stopping pending reconciliation. Planned stopping rule and any not-started positions remain recorded, even if none in this example. |
| Trial `trial-T1`, contract v1 | Parent `run-R1`, position 1; effective A configuration and definition digest; input artifact `art-I`, baseline `base-B`, task `task-3`; adapter `adapter-X@1`, agent label `agent-Q` (exact version unavailable: provider did not disclose it), settings `temperature=0`, seed unavailable; evaluator `eval-P@1`, rubric `rubric-1`; OS/environment `env-1`, isolation description and authorized scope recorded. Execution completed; evaluation `evaluation-V1`; events `event-1`, `event-2`; output `art-O`. |
| Trial `trial-T2`, contract v1 | Parent `run-R1`, position 2; same declared subject/baseline and controls, effective B configuration and input `art-I`; adapter, settings, evaluator, environment and unavailable version recorded as for T1. After dispatch the adapter reported a timeout as a failure cause; the trial is stopping, not yet terminal: stop acknowledgement unavailable, external effect unknown. Failure event `event-3`; partial output `art-P`; no result is inferred from the missing acknowledgement. |
| Rerun `trial-T3`, contract v1 | Only after authorized reconciliation establishes that the original work is stopped or surviving effects are contained, a new run `run-R2` and trial identity may be created, with lineage `rerun_of trial-T2`. Intended reuse of `exp-E@r1`, B, baseline and `art-I` is distinguished from actual resolved inputs, adapter/environment, outcome and any differences recorded afresh. `trial-T2`'s timeout and reconciliation history remain unchanged. |
| Replay `replay-P1`, contract v1 | Agent-free deterministic checks on retained `trial-T1` inputs and `art-O` using the original evaluator `eval-P@1`; source artifact digests, environment, results and any unavailable inputs are recorded separately. No trial or original evaluation is overwritten. |
| Post-hoc assessment `evaluation-V2`, contract v1 | Separate later assessment of `trial-T1` using `art-O`, evaluator `eval-P@2` and rubric `rubric-2`; linked to `evaluation-V1`, not labeled replay or a new trial. |

### Events and artifacts

| Record | Illustrative contents |
| --- | --- |
| `event-1`, contract v1 | Trial T1, sequence 1, recorded time `2026-01-01T10:00:00Z`, producer adapter X; kind `invocation_started`; input `art-I`. This is the adapter's recorded observation, not proof of all external activity. |
| `event-2`, contract v1 | Trial T1, sequence 2, recorded time `2026-01-01T10:00:12Z`, producer adapter X; kind `invocation_finished`; output `art-O`. The example assumes both timestamps use the same clock. |
| `event-3`, contract v1 | Trial T2, sequence 1, producer adapter X; kind `timeout_reported`; recorded time `2026-01-01T10:01:00Z`; stop acknowledgement unavailable; partial output `art-P`. No invented finish event. |
| `art-I`, contract v1 | Input instructions; producer study author, captured before dispatch; source revision `input-3`, authorized relative locator `inputs/instructions`, media type text, size 2,000 bytes, digest `sha256:…`, sensitivity reviewed, availability available. |
| `art-O`, contract v1 | Trial T1 output; producer agent via adapter X, captured after `event-2`; source trial T1, relative locator `trials/T1/output`, media type text, digest `sha256:…`, sensitivity reviewed, availability available. |
| `art-P`, contract v1 | Trial T2 partial output, producer adapter X, captured following `event-3`; source trial T2, availability withheld, reason sensitive content; locator and digest withheld by policy. Its existence is not evidence that the full output was captured. |

The ellipsis digests and relative locators are placeholders; no actual files or hashes are asserted.

### Measurements and interpretation

| Record | Illustrative contents |
| --- | --- |
| `measurement-M1`, contract v1 | T1, available, **observed** elapsed duration 12 seconds, method `same-clock-difference@1`, sources `event-1` and `event-2`; clock limitations apply. |
| `measurement-M2`, contract v1 | T1, available, **observed** input size 2,000 bytes from `art-I`; method file-size inspection. As a **proxy** for instruction consumption it targets context usage but does not measure tokens or prove what was loaded. |
| `measurement-M3`, contract v1 | T1, **unavailable** token count, unit tokens, reason provider supplied no usage data; no value. |
| `measurement-M4`, contract v1 | T1, available, **estimate** 500 tokens, method illustrative conversion of M2 assuming 4 bytes/token; uncertainty unknown. This is not observed token usage and does not fill M3. |
| `measurement-M5`, contract v1 | T1, available, qualitative **assertion** “instructions were followed,” claimant agent Q, source `art-O`; no independent verification is implied. |
| `evaluation-V1`, contract v1 | T1, evaluator `eval-P@1`, inputs `art-O`, M1–M5, criteria `rubric-1`; **inference** that completion may have occurred, reasoning and contrary evidence recorded separately; token usage remains unknown, and the assertion alone cannot establish adherence. This is not a claim about treatment B or a comparative result. |

## Options and tradeoffs

| Concern | Lean option and recommendation | Alternative / limitation |
| --- | --- | --- |
| Definitions and validation | A small versioned, human-readable definition with semantic checks and explicit missingness; propose YAML plus Pydantic for evaluation, not adoption. | JSON avoids a second syntax; manual review is simplest initially. YAML parsing features and duplicate keys need an explicit safe policy; Pydantic does not establish research validity. |
| Evidence and reports | Propose JSON records, JSONL event stream and Markdown interpretation, with stable IDs and manifest. | Plain files/manual logs may suffice for a small pilot; one structured document simplifies portability but complicates partial updates. Formats do not create provenance or atomicity. |
| Storage | Propose local filesystem and self-contained export when permitted; preserve originals and linked derivatives. | A database can improve transactions/querying but adds infrastructure and operational obligations; remote storage may improve access but introduces security and dependency risks. Neither is justified solely by this discovery. |
| Identity and migration | Opaque typed IDs, frozen revision/digest, explicit version and derived migrations. | Content-addressed IDs aid deduplication but need canonical bytes and can disclose equality; human-readable IDs are convenient but can collide. Compatibility and long-term retention cost remain unknown. |
| Sensitive evidence | Minimize capture, restrict access, and publish withheld/redacted metadata when safe. | Full retention aids reproducibility but increases risk; deletion or redaction can limit replay. Policies and authority must be decided before capture. |

## Recommendations

Use the conceptual envelopes and examples above as a review baseline, not implementation authorization. Prefer flexible per-experiment measurements with explicit evidence class and missingness over a universal metric list. Freeze and reference resolved inputs, separate observations and conclusions, retain failure and lineage, and assess lightweight filesystem/format options against a real authorized experiment. Reconcile lifecycle and persistence with Issue #3, adapter observability with Issue #5, and evaluation, reproducibility and missingness with Issue #6; Issue #8 provides historical constraints, not a mandated schema. Issue #9 decides implementation readiness.

## Deliverables and acceptance evidence

| Issue #4 deliverable / criterion | Evidence and limitation |
| --- | --- |
| Entity model and proposed versioned contracts; all vocabulary mapped or refined | Entity table, trial envelope, versioning and example records; field names and rules remain proposals. |
| Illustrative definition, trial, event, measurement and artifact examples; multiple treatments/trials, missingness, failure and provenance | Fictional definition, R1/T1/T2, conditional T3 rerun, event/artifact/measurement tables; timeout is a recorded failure cause with terminal state unresolved. No executable schema or historical trial is claimed. |
| Distinguish observed values, estimates, proxies, assertions and inferences | Measurement guidance and M1–M5/V1; evidence class and availability are separate. |
| Replay inputs and rerun lineage without overwriting evidence | Trial envelope, versioning section, P1, T3 and V2; inaccessible inputs can prevent replay or rerun. |
| Storage/validation recommendations, alternatives and limitations; proposals durable | Partial-write/sensitivity discussion, options table and this record. No format, migration or policy has been accepted. |

**Checks:** Reviewed the governing issue and related Issues #2, #3, #5, #6 and #8, repository principles, lifecycle and pilot records, and discovery convention. Examples are synthetic. **Not performed:** no application tests, pilot rerun, fresh archive verification, production validation, external benchmarking, independent research review or maintainer acceptance.

## Decisions requiring maintainer approval

| Decision | Recommendation / alternatives | Status |
| --- | --- | --- |
| Contract fields and identifiers | Start with the proposed envelopes; choose ID scope, digest/canonicalization and study-specific required fields after review. | Pending on Issue #4; coordinate #3, #5 and #6. |
| Formats, validation and storage | Evaluate YAML/Pydantic, JSON/JSONL, Markdown and local files against simpler alternatives and a real research need. | Pending on Issue #4; no technology selection implied. |
| Versions and migration | Preserve originals; make migrations traceable derivatives; decide compatibility, support period and validation rules. | Pending on Issue #4. |
| Sensitive evidence, integrity and partial writes | Minimize capture and disclose gaps; decide access, retention, redaction, durability and export guarantees proportionally. | Pending on Issue #4 and relevant governance/security decisions. |
| Evidence and execution semantics | Reconcile source classes, replay/rerun, state and event semantics, stopping and missingness with related discoveries. | Pending on Issues #3, #5 and #6. |

## Unresolved questions and next steps

- Validate the proposed fields against an authorized reference experiment and research review without rerunning the historical pilot.
- Decide which inputs are indispensable for a particular study, how to handle unavailable provider/model revisions, and what constitutes sufficient reproducibility; no exact-output guarantee is proposed.
- Reconcile lifecycle state names, allocated versus instantiated trials, partial writes and event ordering with Issue #3; instrumentation and provenance with Issue #5; measurement validity, planned denominators and incomplete trials with Issue #6.
- Decide how sensitive evidence is classified, accessed, retained, redacted or deleted, and which metadata may safely travel in an export. No policy is inferred here.
- Record explicit maintainer decisions on Issue #4 before treating any recommendation as accepted.

## Sources and provenance

- [Issue #4](https://github.com/bdonaldharris/ThingAmaJig/issues/4), checked 2026-12-05; governing scope, discovery questions and acceptance criteria; no comments at the time of review.
- [README](../../README.md), [CONTRIBUTING](../../CONTRIBUTING.md), [GOVERNANCE](../../GOVERNANCE.md), [discovery convention](README.md) and [template](TEMPLATE.md), repository revision `467fad703aec2fa9507b3f03fd97d054c9deff6a` at review; direction, evidence and decision boundaries.
- [Issue #2 record](issue-002-purpose-scope-principles.md), [Issue #3 record](issue-003-experiment-trial-lifecycle.md), [Issue #5](https://github.com/bdonaldharris/ThingAmaJig/issues/5), and [Issue #6](https://github.com/bdonaldharris/ThingAmaJig/issues/6), checked 2026-12-05; related proposals and unresolved ownership, not accepted data contracts.
- [Issue #8 record](issue-008-chirp-skill-loading-pilot.md) and [pilot source index](../research/pilot-001-sources.md#follow-up-verification-2026-12-05), including links to the original archive and source comment; distinguish manifest verification from historical execution claims. No source was independently reverified for this record.
