# Discovery: Issue #5 — Agent Execution and Instrumentation

- Governing issue: [Issue #5: Agent Execution and Instrumentation](https://github.com/bdonaldharris/ThingAmaJig/issues/5)
- Status: Proposed; no maintainer acceptance of this record or its recommendations is recorded.
- Related records: [Issue #2](issue-002-purpose-scope-principles.md), [Issue #3](issue-003-experiment-trial-lifecycle.md), [Issue #4](issue-004-experiment-definitions-data-contracts.md), [Issue #8](issue-008-chirp-skill-loading-pilot.md); [Issue #6: Evaluation, Evidence and Reproducibility](https://github.com/bdonaldharris/ThingAmaJig/issues/6).
- Scope: discovery only. No adapter, credentials, agent invocation, distributed execution, or treatment implementation is authorized.

## Context and confirmed direction

The agreed direction is a shared Python research engine with CLI and Streamlit interfaces; adapter selection, execution ownership, isolation, event granularity and storage are not decided. The harness must be neutral toward treatments and distinguish captured evidence from claims. A completed discovery issue or merged PR does not itself accept its proposed specification. See the [README](../../README.md#architectural-direction), [Issue #5](https://github.com/bdonaldharris/ThingAmaJig/issues/5), and the [discovery convention](README.md).

**Pilot evidence and need.** The [Issue #8 record](issue-008-chirp-skill-loading-pilot.md#discovery-questions-and-findings) reports an inspected archive with six captured trials, guidance materials, handoffs, patches and evaluations; the included checksum manifest was verified, not the historical execution itself. Guidance byte counts and agent-reported opened guidance are not measured tokens. Comparable token use, cost, model-only duration, exact model revision and filesystem isolation were unavailable. Clarifications and their timing differed across trials. This motivates preserving delivery and interventions, source-labeled usage and missingness, not a claim that the pilot established an adapter or security boundary. No pilot or replay was rerun for this record.

## Discovery questions and findings

### Observable capabilities

The following are **boundaries of evidence**, not claims that ThingAmaJig has working adapters. A producer's report is observable as a report, but its underlying claim is not automatically independently verified. “Conditional” means dependent on the particular implementation, environment, permissions and captured evidence; absence of evidence is not evidence of absence.

| Capability | CLI/subprocess path | API path | Manual path |
| --- | --- | --- | --- |
| Invocation and instructions | Wrapper can record exact arguments, input bytes/files and write or launch outcome; successful delivery to a process does not prove reading or model consumption. CLI may add hidden instructions. | Client can record submitted request and response/transport outcome; server acceptance does not prove all content entered the model context. Server-side templates, truncation and hidden context may be opaque. | Operator can provide submitted material, timestamps and receipts or reports; without a capture, delivery and reading are assertions. |
| Output, tools and retries | Captured stdout/stderr and exit status describe the owned process. Structured tool calls or retries are conditional on exposed logs; console text can be incomplete or an agent assertion. | Response items and exposed tool events are conditional on the API. Client-observed calls/retries are not necessarily provider-internal calls/retries. | Supplied artifacts and operator reports are conditional; activity outside them is unknown. |
| Tokens, context and cost | Conditional on agent-reported usage or billing evidence, not derivable from process I/O. Bytes of supplied guidance are a proxy, not tokens or total context. | Usage may be reported by the provider for a response, not necessarily every hidden step or whole trial; billed cost needs billing evidence. Token counts and price calculations are not proof of actual bill. | Only supplied usage or billing records and human reports; otherwise unavailable. |
| Time and control | Wrapper can measure local elapsed time, observe direct-child exit and request a stop; descendant and remote work may escape. | Client can measure request elapsed time and request cancellation only if supported; disconnect or local timeout does not establish remote termination. | Operator can report elapsed time or stopping; an independent clock or receipt is needed for captured evidence. Harness cannot assume control of the external session. |
| Workspace | Can set a working directory and capture authorized before/after artifacts; neither proves all file accesses nor confines a process. | Local artifacts are observable only when the integration exposes them; a remote service's workspace and access may be unknown. | Snapshot/patch can be supplied and inspected; origin and completeness depend on provenance. |

Concrete sources bound these possibilities: Python's pinned [`subprocess` documentation](https://github.com/python/cpython/blob/v3.13.5/Doc/library/subprocess.rst) describes pipes, exit status, timeouts and process controls, not agent internals. The pinned OpenAI Python SDK [response](https://github.com/openai/openai-python/blob/v1.99.0/src/openai/types/responses/response.py) and [usage](https://github.com/openai/openai-python/blob/v1.99.0/src/openai/types/responses/response_usage.py) types provide one API example: response usage is optional and its reported input/output counts are provider-reported values; its truncation and instruction fields illustrate why a submitted request is not proof of full context. This is not a selection of provider, SDK or dependency, nor a live integration test. The pilot itself does not verify any of these adapter paths.

### Proposed minimal adapter contract and capability discovery

The engine owns trial coordination and evaluation; an adapter translates a **declared** invocation and reports what it can observe. The following is a conceptual interface, not a production schema or implementation approval:

1. **Describe/probe:** identify adapter and version, target interface/version and environment; report each capability and its scope, source, limitations and prerequisites. Discover before execution and preserve the effective result. A declared feature is an adapter assertion until evidence supports it. Avoid active probes that invoke an agent or alter treatment conditions without authorization.
2. **Prepare/start:** accept a trial/attempt identity, frozen effective configuration, authorized workspace reference, instruction inputs, execution limits and evidence policy. Validate required capabilities before start; return either a start failure or a local/external execution identity where available. Do not silently downgrade an essential measurement or modify a treatment to fit an adapter.
3. **Observe/collect:** return source-labeled events, status and available artifact references with coverage and gaps; make partial collection and failures visible. Expose only what the integration can actually capture.
4. **Stop/reconcile/finish:** accept a stop request where supported, report acknowledgement separately from confirmed termination, reconcile against observable identity/status without initiating a second invocation, collect partial evidence and report cleanup outcome.

For each capability distinguish **supported** (scope and preconditions specified), **unsupported** (known not offered), **unavailable** (normally offered but not obtainable in this execution, with reason), and **unknown** (not established). Support is not proof that a particular value was captured: retain per-trial availability, completeness and provenance. If a protocol or provider changes, record the effective version and discovery result; do not generalize one successful probe to other agents. A study may reject an unsupported required capability or proceed with an explicitly documented gap according to its predeclared plan; no implicit zero or fabricated event.

The adapter passes opaque treatment-defined instructions/configuration and records what was actually submitted; it must not choose modules, impose loading order, alter prompts or judge adherence as harness policy. If an adapter requires transformations, capture and disclose them and apply the declared rules consistently. Alternative full, progressive or other strategies belong to the experiment, not the common adapter contract. This supports the [pilot-derived requirements](issue-008-chirp-skill-loading-pilot.md#requirements-traceable-to-this-pilot) without assuming either strategy succeeds.

### Instrumentation, instruction delivery and provenance

**Proposed evidence envelope**, compatible in principle with [Issue #4](issue-004-experiment-definitions-data-contracts.md): trial and attempt identities; producer and adapter/version; event kind and per-producer sequence; capture time and clock/source, plus source time if supplied; observation boundary and completeness; outcome or unavailable reason; and references to immutable raw artifacts. Use monotonic elapsed time for durations within one process/clock domain and wall-clock timestamps for correlation, recording clock origin, units and uncertainty where known. Do not order events from different clocks as if synchronized, infer a missing event did not occur, or replace raw source material with a normalized interpretation. Preserve partial streams, truncation, collection errors and gaps. Exact fields, persistence and granularity remain decisions for Issues #4 and #5.

For each trial preserve, subject to an approved sensitive-data policy:

- Baseline/subject revision and workspace identity; adapter, agent, model and environment versions when known; effective non-secret settings, limits, and capability snapshot. Distinguish requested from resolved or unknown values.
- Instruction content or safely retained artifact references and integrity hashes, origin/version, intended recipient, channel, ordering, and captured submission/delivery outcome. Record supporting modules made available and any observed or reported access, with source, timing, coverage and explicit unknowns; an agent report is not an independently verified read or token count. Record later clarifications, interventions, timestamps and recipients separately. An input hash identifies retained content but cannot reconstruct content that is unavailable or redacted.
- Observable start, output, tool/retry events if exposed, stop requests and outcomes, exit or remote status, artifacts, collection failures, and cleanup. Keep execution and evaluator evidence distinct. Do not interpret a successful exit as engineering quality or instruction adherence.
- Provider/agent usage reports with metric name, unit, scope, source, and inclusion limitations; an actual invoice is a billing observation, while tokens multiplied by a documented rate are an **estimate** with rate/version and assumptions. Guidance bytes or file counts are **proxies**; they are not actual context or token consumption.

**Illustrative provenance distinctions:** a captured pipe write is a harness observation of submitted bytes; “I read module X” in output is an agent assertion, even if the output bytes are captured; a manual operator's account is a human report; a provider's usage field is a provider-reported count, not a locally verified model-internal measurement. A retained file/patch is an observed artifact, not proof of every read or action. Later interpretations and derived metrics reference these sources and remain labeled as inferences or estimates. “Unavailable,” “not captured,” and a measured zero must remain distinct.

Raw logs and prompts can contain credentials, private subject data or sensitive outputs. Propose access control, minimization, redaction and a policy for retention/publication **before collection**; record omissions and redaction so evidence limitations remain visible. Never persist credentials just to reproduce configuration. Hashes alone may leak information about guessable sensitive content and are not a substitute for access control. Preserve authorized originals separately from redacted derivatives; do not publish unreviewed evidence. The exact policy remains open with [Issue #4](issue-004-experiment-definitions-data-contracts.md) and [SECURITY.md](../../SECURITY.md).

### Isolation, ownership and failure cases

A disposable Git worktree or temporary directory can separate working files and allow a known baseline and diff to be inspected. Linked worktrees share repository data; Git's [pinned worktree documentation](https://github.com/git/git/blob/v2.49.0/Documentation/git-worktree.adoc) describes that relationship. They do **not** isolate processes, credentials, network, host filesystem, Git metadata, other worktrees, resource use or remote services, and are neither a process nor a security sandbox. A separate clone may reduce shared Git metadata but also is not a sandbox. For untrusted agents or code, stronger boundaries appropriate to the threat model—separate identity, filesystem/credential and network restrictions, resource limits and, where needed, a container or VM—require separate design and verification. Do not claim a container alone guarantees security. Protect subject refs and do not touch the pilot testbed's protected branches.

**Proposed ownership:** one engine-controlled execution owner per active attempt, independent of a browser session, tracks its owned local process or external identifier and persists intent and observed outcomes. This is a coordination proposal, not a guarantee of session independence or exactly-once launch. A manual operator or remote provider retains control outside the engine. Recovery must first establish exclusive authority and reconcile identifiable work; silence is not proof of termination. [Issue #3](issue-003-experiment-trial-lifecycle.md) owns lifecycle transitions, duplicate prevention and authorized intervention.

| Case | Proposed behavior and evidence | Limitation / disposition |
| --- | --- | --- |
| Validation or launch failure | Record attempted configuration, capability gap or launch error and whether start is known to have occurred; preserve partial evidence. | Do not mark an unstarted agent as failed execution or silently retry. An ambiguous remote submission needs reconciliation. |
| Agent/process failure | Record exit/signal or provider error, output and collection gaps; preserve workspace/evidence before cleanup. | Exit status only describes the reported boundary; evaluation remains separate. |
| Timeout or cancellation | Record deadline, request time, requester/reason, acknowledgement and observed stop separately. Stop owned work gracefully, then escalate within an authorized bounded policy; reap owned children and collect partial output. | A timeout is a local observation, not proof that remote or escaped work stopped. Where stop is unsupported or unconfirmed, report uncertainty and do not claim clean termination. |
| Owner crash, orphan, or lost connection | Preserve last known identity and evidence; on restart acquire recovery authority and query the process/provider if possible. Verify identity before signaling: process IDs may be reused. Record reconciliation or inability to determine state. | No blind relaunch, signal of an unrelated process, or assumption that work stopped. Before any new dispatch, possible survivors must be contained or independently confirmed stopped; workspace quarantine alone is insufficient. A new invocation also requires a separately authorized new trial with lineage per Issue #3. |
| Cleanup or collection failure | After stop is confirmed, preserve evidence and attempt cleanup only within the authorized workspace boundary; record retained paths, errors and follow-up. If stop is unconfirmed, quarantine/retain the workspace and prevent reuse or deletion while work may still write. | Cleanup failure is visible independently of execution outcome; never delete shared subject data or discard the only partial evidence. |

For local subprocesses, a dedicated process group/session can help signal owned descendants on platforms that support it, but descendants can detach, process identifiers can be reused, and remote work is outside that group. A direct-child wait/reap does not establish that all descendants stopped. Platform-specific termination, escalation, resource limits and containment need validation; if ownership or liveness cannot be established, retain an explicit unresolved condition. Capture output without blocking on full pipes and bound storage without silently losing evidence. For an API, use a provider's actual cancellation/status capability only when documented and available; an HTTP timeout or closed connection is not a cancellation receipt. Manual execution needs explicit operator acknowledgement and evidence, not simulated process ownership.

Replay reuses preserved evidence without invoking the agent; a rerun is a new invocation and produces new results with lineage, not an overwrite ([Issue #3](issue-003-experiment-trial-lifecycle.md), [Issue #4](issue-004-experiment-definitions-data-contracts.md)). Internal retries, if any, must be declared and evidenced rather than silently changing the research procedure; their relationship to trial/attempt identity requires reconciliation.

## Options and tradeoffs

| Choice | Lean option | Alternative and tradeoff |
| --- | --- | --- |
| First integration | Manual capture can establish a procedure without assuming agent automation, but depends on operator reports and offers little control. | CLI can capture local process boundaries; API can expose structured responses and provider usage. Both are environment-specific and may omit internal behavior. No first adapter is selected without a reference experiment and verified capabilities. |
| Instrumentation | Preserve raw inputs/outputs and a small set of lifecycle events with provenance and explicit gaps. | Rich tool-level telemetry can answer more questions but may be unavailable, sensitive or alter behavior; add only for a stated research need. |
| Isolation | Disposable workspace for trusted, authorized research with explicit limitations. | Verified OS/container/VM controls are needed for stronger threat models, at operational cost; workspace isolation alone is not protection. |
| Execution ownership | A single local owner and explicit manual reconciliation are simpler. | A persistent supervisor can improve session independence but requires durable ownership and crash recovery; neither guarantees stopping remote work. |

## Recommendations

1. Use the proposed contract, capability states and evidence boundary as review material, not an accepted API. Select the first adapter only after testing a concrete authorized research environment.
2. Preserve guidance delivery, clarifications, configuration and source-labeled evidence because the pilot lacked comparable consumption and had uneven interventions. Record unavailable metrics rather than requiring invented ones.
3. Make stop/cleanup and unresolved remote or orphaned work visible; coordinate the authority and terminal-state implications with Issue #3. Keep replay agent-free and do not automatically repeat ambiguous executions.
4. Match isolation to the threat model, not to the existence of a worktree. Coordinate event/measurement and sensitive evidence details with Issue #4, and evidence sufficiency and comparative interpretation with Issue #6.

## Deliverables and acceptance evidence

| Issue #5 deliverable / criterion | Evidence and limitation |
| --- | --- |
| Minimal contract and capability matrix; CLI, API and manual limitations | Observable capabilities and proposed contract above; concrete sources cover examples, not validated implementations. |
| Distinguish observations, estimates, proxies and assertions | Matrix and provenance examples; source and coverage are required for each value. |
| Preserve instruction delivery and execution metadata | Instrumentation section; actual reading and full model context remain unproven without independent evidence. |
| Failure, timeout, cancellation, orphan and cleanup | Isolation and failure table; actual platform/provider behavior and ownership remain to be tested. |
| Git workspaces and temp directories are not process/security sandboxes | Isolation section and pinned Git source; threat-model-specific controls remain undecided. |
| Trace recommendations to pilot or concrete research need | Pilot context, source-linked gaps and recommendations; no new measurements or pilot execution. |
| Event provenance and isolation/lifecycle recommendations | Instrumentation and isolation sections; field choices and cross-issue reconciliation remain proposed. |

**Checks performed:** Reviewed the governing issue and related Issues #2, #3, #4, #6 and #8 and their available comments; reviewed repository guidance, related records and pinned upstream Python, Git and API type sources. No agent was invoked and no pilot was rerun. Documentation-only change; no repository application or automated documentation test infrastructure was identified.

## Decisions requiring maintainer approval

| Decision | Recommendation / alternatives | Status |
| --- | --- | --- |
| First adapter and capability contract | Defer selection; compare manual, CLI and API against an authorized reference experiment and verified environment. | Pending Issue #5 |
| Process ownership, recovery and stop semantics | Single owner with explicit reconciliation and no blind retry; consider a supervisor if session independence requires it. | Pending Issues #3 and #5 |
| Isolation and cleanup | Choose a threat-model-appropriate boundary; worktree alone is not a sandbox. Decide handling of unconfirmed external work and retained evidence. | Pending Issue #5 |
| Event granularity, clocks and evidence retention | Begin with source-labeled lifecycle and relevant delivery evidence; add richer events as justified, with privacy controls. | Pending Issues #4–#6 |
| Accept this discovery | Record explicit maintainer disposition and reconcile related specifications. | Pending Issue #5 |

## Unresolved questions and next steps

- Validate capabilities, cancellation and actual evidence coverage for the eventual CLI, API and manual environments without treating this record as an implementation mandate. No provider, agent or local platform was exercised.
- Reconcile attempt identity, retries, recovery authority and terminal states with Issue #3; event fields, clocks, missingness and retention with Issue #4; and sufficiency, quality criteria and interpretation with Issue #6. No cross-issue proposal is silently resolved here.
- Determine the reference experiment's required metrics, coverage and justified isolation; actual token/context use, cost and internal tool activity may remain unavailable. Inconclusive or contradictory outcomes remain valid.
- Record maintainer decisions and any conflicts before final acceptance; this discovery does not authorize implementation, credentials, new trials or modifications to the historical source.

## Sources and provenance

- [Issue #5](https://github.com/bdonaldharris/ThingAmaJig/issues/5), checked 2026-12-05; no issue comments. Issues [#2](https://github.com/bdonaldharris/ThingAmaJig/issues/2), [#3](https://github.com/bdonaldharris/ThingAmaJig/issues/3), [#4](https://github.com/bdonaldharris/ThingAmaJig/issues/4), [#6](https://github.com/bdonaldharris/ThingAmaJig/issues/6) and [#8](https://github.com/bdonaldharris/ThingAmaJig/issues/8) and their comments checked the same day. Related records are proposals even where issues have closed.
- [Issue #8 pilot record](issue-008-chirp-skill-loading-pilot.md) and [source index](../research/pilot-001-sources.md): archive inspection and reported historical outcomes, not fresh execution or proof of historical isolation.
- [Python 3.13.5 subprocess documentation](https://github.com/python/cpython/blob/v3.13.5/Doc/library/subprocess.rst), [Git 2.49.0 worktree documentation](https://github.com/git/git/blob/v2.49.0/Documentation/git-worktree.adoc), and OpenAI Python SDK 1.99.0 [response](https://github.com/openai/openai-python/blob/v1.99.0/src/openai/types/responses/response.py) and [usage](https://github.com/openai/openai-python/blob/v1.99.0/src/openai/types/responses/response_usage.py) types, inspected via GitHub 2026-12-05. Examples describe those versions only; no live capability was validated. Direct documentation sites were inaccessible during this review.
- This record was prepared with AI assistance; its conclusions are proposals requiring human review, not maintainer decisions.
