# Discovery: Issue #7 — User Interfaces and Research Workbench

- Governing issue: [Issue #7: User Interfaces and Research Workbench](https://github.com/bdonaldharris/ThingAmaJig/issues/7).
- Status: **Proposed; awaiting review and explicit maintainer decisions.** Nothing here establishes implemented functionality, final navigation, or approved MVP scope.
- Related records: [Issue #2 purpose](issue-002-purpose-scope-principles.md), [Issue #3 lifecycle](issue-003-experiment-trial-lifecycle.md), [Issue #4 contracts](issue-004-experiment-definitions-data-contracts.md), [Issue #5 execution](issue-005-agent-execution-instrumentation.md), [Issue #6 evaluation](issue-006-evaluation-evidence-reproducibility.md), [Issue #8 pilot](issue-008-chirp-skill-loading-pilot.md), and [Issue #9 roadmap](https://github.com/bdonaldharris/ThingAmaJig/issues/9).
- Scope: Interface responsibilities, conceptual reference flow, session-independent execution, and UI validation for a local single user. No UI implementation, final navigation, separate frontend or API service is authorized.

## Context and confirmed direction

The [README](../../README.md#architectural-direction) and Issue #7 agree on one Python research engine shared by a CLI and a lightweight Streamlit interface; research logic belongs in the engine. The repository has no implemented application, runner, CLI, or workbench. Issue #9 records a separate bootstrap sequence with a minimal CLI/UI shell, but does not approve functional MVP content. Functional harness work and experiments require separate authorization and readiness decisions.

**Evidence and inference:** The first reference experiment is proposed, not selected. Issue #8 documents an archived Chirp skill-loading pilot, not a new experiment: automated scores and independent review differed, byte counts were not token counts, and some model and cost information was unavailable. These observations motivate showing evidence, provenance, uncertainty, and contradictory results together; they do not establish which UI features or experiment design are necessary. No pilot was rerun for this record. [Issue #8 record](issue-008-chirp-skill-loading-pilot.md).

## Discovery questions and findings

### Which tasks belong in the CLI, UI, or both?

The following is a **proposed reference slice**, not a command specification or MVP commitment. Both interfaces should be able to access the same engine operations and persisted results, without requiring each to duplicate every convenience.

| Research task | Proposed CLI role | Proposed Streamlit role | Shared engine responsibility |
| --- | --- | --- | --- |
| Define and validate conditions | Submit a definition and display actionable validation results | Edit or select a definition, show field and cross-field errors | Resolve and validate inputs, capabilities and effective configuration; freeze the accepted version |
| Start and monitor | Explicitly initiate; query status and events by run identity | Confirm initiation; display identity, status and event history | Authorize and coordinate trials, retain identity, lifecycle and evidence |
| Failure and intervention | Inspect failure, request supported stop or record an intervention | Show failure and available actions; distinguish a request from its outcome | Record failures, intervention and stop/reconciliation outcomes without inventing success |
| Inspect and compare | Inspect/export available records and evaluations | Navigate evidence and compare selected trials or treatments | Retrieve provenance, evaluation and comparison inputs, limitations and missingness |
| Replay or rerun | Explicitly select a source and action | Explain consequences and require explicit selection/confirmation | Replay evaluation without agent invocation; rerun through a new execution and new trial identities with lineage |

The CLI can support repeatable, scriptable and accessible text workflows; the UI adds interactive configuration and inspection. The engine is authoritative for validation, isolation and execution, lifecycle transitions, instrumentation, evaluation, comparison semantics and evidence persistence. Interfaces translate user intent and present results; neither should run agents, independently decide research outcomes, infer missing metrics, or hold the only copy of execution state. Names, signatures, schemas and output formats remain open with Issues #3–#6.

### Which workbench areas are justified initially?

Areas are **conceptual groupings**, not screens or navigation requirements. For the proposed reference flow, combine them or use manual steps where sufficient. Issue #9 decides the eventual MVP.

| Area | Initial rationale / proposed disposition |
| --- | --- |
| Overview | Optional summary of active/recent runs and links back to their evidence; a run list may suffice. |
| Experiments | Definition selection, configuration and validation are needed conceptually; a dedicated editor is not established. |
| Runs | Start, status, events and failure/intervention are central to the proposed flow. |
| Analysis | Compare selected results with method and limitations; can initially be a view alongside evidence. |
| Evidence | Inspect provenance, artifacts, evaluations and missing data; can be integrated into run detail. |
| Agents | Show selected adapter identity and capability/availability relevant to validation; defer a management area. |
| Subjects | Show selected subject and baseline/isolation context; defer a management area. |
| Settings | Display effective configuration when relevant; defer a general settings area until a need is demonstrated. |

No separate dashboard, agent registry, subject catalog, configuration editor, or visualization suite is implied. A CLI-only manual research path is simpler but does not satisfy the agreed direction for a graphical interface; a minimal shell can precede functional capabilities under the separate bootstrap authorization.

### Can execution outlive a session, and how should repeated starts behave?

**Proposed, not demonstrated:** A local engine-owned execution facility outlives a browser session; Streamlit is a reconnectable client, not the owner of the run. A separately managed local worker/process is a candidate, not an accepted implementation. A synchronous operation tied to the UI session is simpler but cannot provide the requested closure behavior reliably. A database, broker, distributed service, or separate API is not justified by this discovery.

Before any agent side effect, propose that the engine durably records the frozen request, a run identity, an initiation key and ownership/intent. It should persist status and events independently of the browser and expose a way to rediscover runs and read their recorded history. The UI reconnects by run identity or a recent-run list and displays recorded state, including stale, incomplete or unknown state; it must not restart work on reconnect. Live updates may be polling or another mechanism, still undecided. The engine owns event ordering, retention, recovery and consistency; UI state and button disabling are conveniences, not durability or concurrency guarantees. A worker/server or machine crash is different from browser closure: do not promise uninterrupted execution or exactly-once agent effects across crashes. Reconcile ownership and external execution before any retry; if the outcome is uncertain, expose it and require an explicit decision rather than silently relaunching. Coordinate the lifecycle and stop semantics with Issues #3 and #5.

**Proposed initiation protocol:** Generate one stable key per deliberate start intent, retain it across UI reruns, refresh and response loss, and send it with the frozen request. The engine atomically associates the key and request with at most one run before launching. Repeated or concurrent submissions of the same key and request return the existing run identity/status; a reused key with different inputs is rejected, not silently mapped to a different experiment. Keep the mapping long enough for recovery under a retention policy to be decided; an expired or unavailable mapping must not be interpreted as permission to relaunch an uncertain run. A deliberate new run uses a new key after explicit user intent, even for identical inputs. UI disabling and a confirmation reduce accidental clicks but do not replace engine-side deduplication. Atomic persistence and recovery mechanisms are proposals requiring validation, not guarantees of any selected storage technology.

### How are replay and rerun distinguished?

| Action | User interaction and proposed engine behavior |
| --- | --- |
| **Replay** | Select preserved trial artifacts and evaluation inputs; state that no agent will be called. Re-evaluate only available artifacts, record evaluator/version and provenance separately, preserve originals, and report missing inputs or inability to reproduce. It is not a new agent trial and is not proof of identical results. |
| **Rerun** | Show the source configuration, subject/baseline and any changed or unavailable conditions; warn that agents will be invoked and costs or side effects may occur. Require explicit confirmation; validate again and create new run/trial identities linked to the source, without overwriting it. |

Issue #6 owns evaluation and reproducibility details; Issue #4 owns lineage and data contracts. Neither interface should label a new invocation as replay or imply that a replay recreates missing evidence.

### Are argparse, Streamlit charts/Altair, and AppTest appropriate?

| Option | Assessment and limitations |
| --- | --- |
| `argparse` | Plausible standard-library starting point for a small CLI, with no additional CLI dependency. More complex commands, completion or rich output may justify alternatives later; command surface and usability have not been tested. |
| Native Streamlit charts | Plausible for simple, small comparisons and fewer choices. Tables and downloadable evidence may be sufficient initially; chart expressiveness, accessibility and suitability for the actual metrics need validation. |
| Altair | Candidate for more tailored encodings and uncertainty displays if native charts are inadequate; introduces an additional technology choice and potentially more complexity. Do not select solely for visual polish. |
| Streamlit AppTest | Candidate for automated UI interaction and rendering checks using a fake engine. It does not by itself establish real browser closure, multi-process durability, concurrency, or visual/accessibility behavior; combine with engine integration tests and targeted browser/manual checks. |

The [Python argparse documentation](https://docs.python.org/3/library/argparse.html), [Streamlit architecture](https://docs.streamlit.io/develop/concepts/architecture/architecture), [session state](https://docs.streamlit.io/develop/concepts/architecture/session-state), [chart documentation](https://docs.streamlit.io/develop/api-reference/charts), and [AppTest guide](https://docs.streamlit.io/develop/concepts/app-testing/get-started) are primary sources to verify during technology selection. Fetch attempts on 2026-12-05 were blocked by DNS/network access; this record does not claim their contents or current version were verified. No framework, browser, performance or usability experiment was performed.

## Proposed reference user flow

This illustrative flow applies to a future authorized skill-loading reference experiment, not the historical pilot:

1. Select the subject, baseline, treatments, task, intended measurements and evaluator. Inspect provenance and unavailable capabilities; validate through the engine. Block invalid starts with actionable errors, not silent substitutions. A successful validation identifies the effective frozen inputs.
2. Review and confirm an explicit start, including agent invocation and possible costs. Submit the stable initiation key; show the returned run identity even if the request is repeated.
3. Monitor run and trial status and timestamped events, with source and missingness where known. Refresh or reconnect to recorded history; distinguish no event from unavailable capture.
4. On failure, show what is known, evidence and available interventions. An operator can record an intervention or request a supported stop; a stop request is not confirmation of agent termination. If termination or external execution is uncertain, show that uncertainty and reconcile before another start.
5. Inspect the preserved configuration, trial outputs, artifacts and evaluations with provenance, missing data and limitations. Do not expose secrets or sensitive subject data; access and redaction policy must be decided before real data is presented.
6. Compare selected treatments/trials with criteria, evaluator and context visible; show contradictory, negative and inconclusive outcomes, and distinguish observations, assertions, proxies and inferences. Do not imply causal or statistical conclusions unsupported by the design.
7. Offer separately labeled replay and rerun as described above; retain original records and their lineage.

## Options, acceptance scenarios and validation plan

The following are proposed future acceptance scenarios, not tests already passed:

| Scenario | Expected observable result |
| --- | --- |
| Invalid configuration in either interface | Same engine validation rejects initiation; actionable errors appear and no agent is invoked. |
| Refresh while a run is active | The original run continues independently of the browser; reopening retrieves the same identity, recorded status and ordered available events, without a new launch. |
| Close browser and return while the local execution facility remains alive | The run continues and is discoverable after return, including events/status produced during absence. Completed and failed runs remain inspectable. |
| Rapid double-click, simultaneous submissions, or lost response followed by retry | Same intent key and inputs resolve to one run and at most one accepted start; status is retrieved even after refresh. Different inputs with the same key are rejected. |
| Intentional second run | Explicit new intent uses a new key and produces a distinct run; identical configuration alone does not collapse deliberate replications. |
| Worker/server crash or uncertain external agent outcome | Show last durable status and gaps; reconcile before retry, never infer completion or automatically invoke again. Browser closure alone is not a process crash. |
| Failure, stop or manual intervention | Failure/evidence and intervention are recorded; a requested stop remains distinct from confirmed termination, including unavailable or unknown outcomes. |
| Replay versus rerun | A fake/counting adapter observes zero invocations for replay; rerun invokes the adapter and creates new trial identities and lineage, preserving source evidence. Missing replay artifacts are reported. |
| Comparison with absent or conflicting results | Display source, criteria, missingness and disagreement; no fabricated value, automatic favorable conclusion or concealed uncertainty. |

**Proposed validation layers:** unit-test engine validation and deduplication including concurrent submissions and key/input mismatch; integration-test persistence, restart/reconciliation, event retrieval, stop outcomes and replay/rerun using a controlled fake adapter; contract-test CLI and UI against the same engine results; use AppTest if selected for form errors, confirmation, status and evidence presentation; exercise actual browser refresh/closure and process separation with a real browser plus controlled worker; manually assess keyboard access, readable errors, charts and missing evidence. Browser tests alone cannot prove crash safety or exactly-once external side effects. Include negative and partial-evidence cases, not just successful runs. The repository currently has no application or test infrastructure, so none of these are existing passing tests.

## Recommendations and coordination

Prefer a small shared-engine contract and a local, single-user reconnectable client over a separate service or broad workbench platform. Use text/table inspection first; add visualization, editors and management areas only when an accepted research need warrants them. Preserve strategy neutrality and keep experimental treatments outside interface and engine control logic.

The proposals depend on reconciliation, not unilateral resolution: Issue #3 owns lifecycle/stop and recovery; #4 owns frozen inputs, identities and lineage; #5 owns agent invocation, capability reporting and event capture; #6 owns evaluation, comparison and replay; #8 preserves pilot evidence; #9 selects MVP and readiness. In particular, session-independent execution and deduplication may require a durable owner and atomic storage beyond a minimal shell. Their feasibility, process lifetime, storage semantics, retention, event completeness and supported stop guarantees are unvalidated and must be reconciled before implementation. This record selects no persistence format, exact state machine or isolation/security guarantee.

## Deliverables and acceptance evidence

| Issue #7 deliverable / criterion | Evidence and limitation |
| --- | --- |
| Interface responsibilities and shared engine contract; research logic assigned to engine | Task table and engine boundary above; operation details remain proposed. |
| Minimal user flow and conceptual layout; navigation/capabilities not implemented or approved MVP | Workbench table and reference flow; Issue #9 owns scope. |
| Flow covers validation, start, monitoring, failure/intervention, evidence and comparison | Steps 1–6 above; no executable reference experiment exists. |
| Session ownership and explicit refresh/closure and repeated-start scenarios | Execution proposal and acceptance scenarios above; no persistence or concurrency guarantee has been demonstrated. |
| Replay evaluates artifacts without agents; rerun invokes agents and creates new trials | Replay/rerun table and counting-adapter scenario; lineage details await Issues #4 and #6. |
| UI validation and technology evaluation with limitations | Technology table and validation layers; primary documentation access and all runtime tests remain unverified. |

**Checks performed:** Reviewed repository guidance, Issues #2 and #7 and their comments, Issue #9 and its recorded bootstrap direction, related local discovery records and comments on Issues #3–#6 and #8. Reviewed recent Actions runs; no completed failures were listed and a recent completed run had no failed jobs. This is documentary analysis, not a measured capability or an independent review.

**Not performed:** No code or UI tests, live execution, pilot rerun, framework evaluation, or external documentation verification. There is no repository Markdown or link-checking infrastructure. External documentation fetches were blocked; verify sources and the future implementation before treating these scenarios as satisfied.

## Decisions requiring maintainer approval

| Decision | Recommendation / alternatives | Status |
| --- | --- | --- |
| Reference flow, CLI surface and initial workbench scope | Use the small shared flow and conceptual groupings above; retain manual/text approaches where sufficient. | Pending Issue #7 and Issue #9. |
| Execution lifetime, durable ownership, recovery and duplicate prevention | Evaluate a local independently owned execution facility and engine-side initiation keys against simpler session-bound execution. | Pending Issues #3, #5, #7 and #9; no process or storage choice accepted. |
| Replay, rerun and comparison presentation | Clearly separate actions and preserve lineage, missing evidence and limitations. | Pending Issues #4, #6 and #7. |
| CLI parser, charts and UI test tooling | Evaluate argparse, native charts, Altair and AppTest against actual needs and verified documentation; select none here. | Pending Issue #7 and Issue #9. |
| Accept this discovery | Record explicit maintainer disposition on Issue #7; PR existence or closure is not approval. | Pending. |

## Unresolved questions and next steps

- Select the reference experiment and minimal workflow in Issue #9; validate usability and accessibility with representative users and real data.
- Resolve whether a local worker can survive client closure on supported platforms, its lifecycle and shutdown behavior, and how durable state, events and keys are retained or reconciled after failure.
- Agree intervention authorization, sensitive-evidence access/redaction, event completeness, validation/capability semantics, comparison criteria and handling of missing artifacts with the owning issues.
- Verify technology documentation, dependencies, version-specific behavior and test coverage once network access and a separately authorized implementation are available. Do not infer framework guarantees from these proposals.

## Sources and provenance

- [Issue #7](https://github.com/bdonaldharris/ThingAmaJig/issues/7), [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2), and [Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9), checked 2026-12-05; Issue #7 and #2 had no comments; #9 includes the maintainer's bootstrap/adoption sequence.
- [README](../../README.md), [CONTRIBUTING](../../CONTRIBUTING.md), [GOVERNANCE](../../GOVERNANCE.md), [discovery convention](README.md) and [template](TEMPLATE.md), current repository revision; project direction, authority and proposal status.
- Local discovery records for [Issues #3](issue-003-experiment-trial-lifecycle.md), [#4](issue-004-experiment-definitions-data-contracts.md), [#5](issue-005-agent-execution-instrumentation.md), [#6](issue-006-evaluation-evidence-reproducibility.md) and [#8](issue-008-chirp-skill-loading-pilot.md), current repository revision; proposals and pilot evidence limitations, not accepted implementation contracts.
- Python and Streamlit documentation links in the technology table are primary-source candidates; access failed on 2026-12-05 and their current contents were not independently verified.
- AI assistance: GitHub Copilot drafted this discovery record and assisted with related-record review; maintainer and independent review remain separate.
