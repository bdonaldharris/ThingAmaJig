# Discovery: Issue #9 — MVP Scope and Implementation Roadmap

- Governing issue: [Issue #9: Define MVP Scope and Implementation Roadmap](https://github.com/bdonaldharris/ThingAmaJig/issues/9)
- Status: **Proposal; not accepted or implementation authorization.** Decisions require a recorded maintainer decision even if this record is merged or the issue is closed.
- Related records: [Issue #2](issue-002-purpose-scope-principles.md), [Issue #3](issue-003-experiment-trial-lifecycle.md), [Issue #4](issue-004-experiment-definitions-data-contracts.md), [Issue #5](issue-005-agent-execution-instrumentation.md), [Issue #6](issue-006-evaluation-evidence-reproducibility.md), [Issue #7](issue-007-user-interfaces-research-workbench.md), [Issue #8](issue-008-chirp-skill-loading-pilot.md), and [Issue #10](issue-010-research-contribution-governance.md).
- Scope: a bounded proposal, issue plan, readiness checkpoints and provisional phases. No application, experiments, strategy implementation, production contracts, dependencies, release automation or delivery dates are authorized here.

## Context and confirmed direction

The agreed architectural direction is one Python research engine shared by a CLI and lightweight Streamlit UI; research logic belongs in the engine. Builder Garage is a research beneficiary, not a harness runtime or architecture dependency ([README](../../README.md#architectural-direction)). The harness must be neutral to treatments, transparent about missing evidence, isolated, reproducible and capable of reporting contrary or inconclusive results.

[Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9) records a **confirmed sequence**, not accepted MVP content: review and reconcile discovery; separately authorize a minimal scaffold; independently review and obtain explicit maintainer acceptance of that scaffold; separately authorize Builder Garage adoption; then engineer the functional harness. Controlled research follows acceptance of both the functional harness and reference methodology. The scaffold is limited to approved structure, dependency management, a basic shared-engine CLI/Streamlit shell, baseline tests and CI; it contains no runner, adapter, treatment logic, orchestration or automation. Builder Garage governs subsequent engineering, not runtime execution.

The proposed reference question from [Issue #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8) is whether progressive instruction loading reduces guidance consumption without materially reducing engineering quality compared with full loading. The [pilot record](issue-008-chirp-skill-loading-pilot.md) inventories the original archive and reports verification of its included manifest, not an independent rerun or publisher authentication. Historical results are reported evidence, not new measurements or a validated confirmatory design. Guidance bytes are a proxy, not measured tokens; quality margin, outcomes, analysis and sample size remain unresolved. Do not alter the pilot or Builder Garage verification history, rerun it without authorization, or use protected testbed branches as experimental workspaces.

## Discovery questions and findings

### Reference requirements and smallest end-to-end slice

The following requirements are **proposed for the reference question**, derived from the [pilot requirements and gaps](issue-008-chirp-skill-loading-pilot.md#requirements-traceable-to-this-pilot) and [evaluation discovery](issue-006-evaluation-evidence-reproducibility.md). They are not yet an accepted methodology:

- **R1 — Comparable conditions:** declare the question, full/progressive treatments, task and subject baseline, assignment, agent/settings, environment and versions; preserve deviations, interventions and provenance.
- **R2 — Observable delivery:** preserve what guidance was delivered or accessed and its source; distinguish direct observations from assertions, estimates and proxies, and explicitly mark unavailable token, cost or other measurements.
- **R3 — Assess quality and consumption:** apply criteria, materiality threshold, comparison and missing-data rules specified before conclusions; retain checks, review evidence, evaluator identity/independence and blinding limitations separately from interpretation.
- **R4 — Inspectable outcomes:** preserve inputs, outputs, patches, failures, timestamps where available, evaluator evidence, and links to source artifacts; support negative and inconclusive outcomes and distinguish procedure reproducibility from identical agent output.
- **R5 — Safe, attributable execution:** isolate subject work from protected history; attribute each trial and intervention; expose failures and interruptions without inventing success. A disposable Git workspace is **not** a process or security sandbox ([Issue #5 record](issue-005-agent-execution-instrumentation.md)).
- **R6 — Shared access:** the agreed Python engine and CLI/Streamlit direction must provide researchers access without placing research logic in either interface ([README](../../README.md#architectural-direction)).

| Candidate capability, all **proposed** | Trace | Smallest role and acceptance evidence to seek after separate authorization |
| --- | --- | --- |
| Definition and validation | R1, R3 | Capture a reference design and reject missing required conditions before execution; retain the exact approved definition. Demonstrate missing baseline, treatment or criteria are surfaced, not silently defaulted. Format and validation library remain open. |
| Sequential local runner and workspace preparation | R1, R4, R5 | Coordinate one trial at a time from recorded inputs through execution, evaluation and terminal outcome. Demonstrate distinct trial identities, isolated authorized workspaces, preserved failed/partial evidence and no overwrite of earlier trials. Resolve cancellation, interruption, cleanup and security boundaries before execution. |
| One adapter boundary and delivery capture | R1, R2, R5 | Supply treatment inputs without making either strategy harness policy; record capabilities, delivery evidence and unavailable observations. A **manual adapter candidate** is the smallest initial integration where a researcher can supply attributable outputs; its assertions do not prove agent access or execution. A subprocess adapter is an alternative if the accepted question needs verifiable invocation or observations a manual path cannot provide. Neither choice is approved; demonstrate actual capabilities and failures before selecting. |
| Evaluation | R2, R3, R4 | Record predeclared deterministic check results and a separately attributed independent quality assessment, potentially performed manually; preserve rubric, raw evidence and limits of treatment blinding. Do not claim a comparison where quality thresholds or required observations are missing. Evaluator choice and actual independence/blinding remain decisions. |
| Evidence store | R1–R5 | Preserve definitions, trial status, outputs, measurements with provenance and missingness, and evaluation evidence in a portable local bundle; protect sensitive material and original artifacts. Show a reviewer can trace each conclusion to evidence and distinguish partial, unavailable, proxy and reported values. Filesystem storage and formats are proposals, not accepted contracts. |
| CLI over engine | R1–R6 | Propose commands to validate, start a run, inspect status/evidence and obtain assessment for the reference flow; show failure and unavailable data clearly. Exact command surface and whether assessment is imported or invoked are open. |
| Streamlit over the same engine | R1–R6 | Propose a minimal configuration/validation, start, status and evidence/comparison view, including failures and manual intervention. No separate frontend or research logic. Demonstrate same underlying records and outcomes as CLI. Start, refresh/closure and duplicate behavior must meet the chosen ownership policy below. |

**Candidate path:** a researcher specifies the agreed design and authorized subject baseline; the engine validates and preserves conditions; an operator prepares an isolated workspace; the runner records each trial and invokes or coordinates the selected adapter with the assigned treatment; evidence and explicit gaps are retained even on failure; checks and an independent quality assessment are recorded; a researcher inspects and compares results with predeclared criteria, reporting uncertainty and limitations. CLI and UI are alternate entry points to the same engine and evidence, not two execution implementations. This is a proposed functional slice, not the scaffold or evidence of an existing implementation.

### Manual work, execution ownership and alternatives

Manual task selection, workspace provisioning, treatment delivery, independent review, blinding/packet preparation, review of sensitive evidence, and final report writing may initially be manual **if** their inputs, actors, deviations and limitations are recorded and the approved methodology permits them. Manual capture cannot substitute for unavailable direct measurements; unverified delivery is an assertion. Manual steps must not mutate originals or protected subject branches. Automated evaluation or report generation is justified only when the design requires it or manual work cannot provide adequate fidelity or provenance.

[Issue #3](issue-003-experiment-trial-lifecycle.md) and [Issue #7](issue-007-user-interfaces-research-workbench.md) propose session-independent execution and duplicate prevention; they are not accepted implementation requirements. For the reference flow, compare (a) a CLI-owned local process with UI inspection and a clearly disclosed lack of UI-start continuity, against (b) a separately owned local execution process with persisted state and UI reconnection. The latter better supports UI starts across refresh/closure but needs process ownership, crash reconciliation and duplicate-start rules. Before accepting a UI-starting MVP, decide the model and verify: repeated starts cannot silently duplicate a trial; refresh and browser closure either preserve the same run and show its real status, or clearly disclose any interruption; a process failure is not displayed as success. No background service or distributed system is presumed.

Replay means evaluation of preserved artifacts **without invoking an agent**; rerun invokes the agent and creates new trial results with lineage ([Issue #3](issue-003-experiment-trial-lifecycle.md), [Issue #6](issue-006-evaluation-evidence-reproducibility.md)). A manual re-evaluation of preserved evidence may suffice initially; automated replay and rerun controls remain deferred until justified and accepted. Any eventual feature must preserve that distinction.

### Technology and complexity

Python, CLI and Streamlit are agreed direction; `argparse`, Pydantic, YAML, JSON/JSONL, Markdown reports, local filesystem, pytest, AppTest, disposable Git workspaces and sequential local execution are **candidates**, not selected by this record ([README technology direction](../../README.md#technology-direction)). Compare the simplest manual/file-based path against automation using the accepted reference requirements, actual adapter observability, safety and portability. Avoid new dependencies unless their specific benefit outweighs maintenance and research risks.

No database, broker, distributed infrastructure, separate frontend or API service is proposed for the MVP. Reconsider one only with a documented research requirement, evidence that the simpler approach fails it, a comparison of alternatives and costs, security/isolation implications, and a recorded maintainer decision in a separately authorized issue. Scale, convenience or a speculative later phase alone is not evidence.

## Provisional roadmap and checkpoints

| Phase | Assessment, not a commitment | Dependencies and exit evidence to propose |
| --- | --- | --- |
| **0 — Research and specification foundation** | Retain now as discovery; records exist but recommendations and cross-issue decisions require reconciliation and explicit acceptance. | Review Issues #2–#8 and #10, including pilot gaps; record accepted boundary, contracts, governance and reference methodology or identify blockers. Discovery acceptance is distinct from permission to scaffold. |
| **1 — Minimal executable harness** | Retain as a candidate, split into scaffold and functional harness; neither is authorized by this record. | Separate scaffold authorization and acceptance; separate adoption authorization; accepted functional scope, safety and engineering issues. Show functional reference-flow evidence and independent review before readiness acceptance. |
| **2 — Skill-loading experiments** | Retain as the first **candidate** research domain because the preserved pilot supplies a concrete question and limitations, not a validated new result. | Accepted functional harness and reference methodology, including measurement availability, quality margin, analysis and justified sample design; research review and explicit readiness decision before a controlled project experiment. No historical pilot rerun is implied. |
| **3 — Orchestration experiments** | Defer implementation and scheduling: initial questions exist but no accepted reference design or demonstrated infrastructure need is supplied here. | A separately reviewed question and methodology, evidence of needs beyond the accepted harness, and authorized scope. Do not infer agent coordination requirements from the phase name. |
| **4 — Automation experiments** | Defer implementation and scheduling for the same reason; deterministic safeguards or workflow transitions are research questions, not preapproved features. | Separately reviewed question, controls, intervention and safety model, evidence of need and authorized scope. |

**Readiness record as of this proposal:** discovery is documented but shared decisions are not reconciled/accepted; scaffold authorization and acceptance are not recorded here; Builder Garage adoption is not authorized here; no functional harness or accepted reference methodology is evidenced. Therefore implementation and controlled project experimentation are **not ready on this record**. Closure of a discovery issue or merging its record is not acceptance of its proposals.

## Separate issue plan and prerequisites

These are proposed issue scopes, **not existing issue numbers, created issues or authorizations**. Maintainers may split, combine or reject them. Each needs its own scope, verifiable criteria, target and explicit authorization; substantive engineering requires independent engineering review and explicit human acceptance, with separate research review when methodology is affected ([governance](../../GOVERNANCE.md#review-and-acceptance)).

1. **Scaffold issue** — prerequisite: reviewed/reconciled discovery, approved scaffold boundary and technology/dependency decisions, and explicit authorization. Only project structure, dependency management, shared-engine CLI/Streamlit shells, baseline tests and CI. Record setup and verification, independent review of the revision and explicit maintainer acceptance; no functional experiment infrastructure.
2. **Builder Garage adoption issue** — prerequisite: the independently reviewed and explicitly accepted scaffold, plus separate authorization to perform `garage init`. Record adoption and its verification; do not make Builder Garage a runtime dependency. This is a distinct checkpoint, not a consequence of scaffold merge.
3. **Reference methodology and safety decision issue** — can be prepared during discovery; prerequisite for functional scope and controlled experiments: settle question, baseline and authorized subject, treatment definitions, observable measurements, quality rubric/margin, analysis, sample rationale, missing data, blinding/independence, and isolation/security. Obtain research review and recorded acceptance; preserve pilot provenance.
4. **Functional engine and evidence issue(s)** — prerequisite: adoption checkpoint, accepted methodology and MVP boundary, lifecycle/contracts/adapter/evaluator/ownership decisions, and separate authorization. Implement only accepted slices for R1–R5 with failure, provenance, isolation and verification evidence. Split definition/evidence, runner/adapter and evaluation as needed with explicit dependencies.
5. **Functional CLI and UI issue(s)** — prerequisite: accepted engine contract and execution ownership policy; coordinate with issue(s) above so both use the same engine. Verify reference flow, errors, duplicate starts, refresh/closure behavior and evidence parity. A UI shell in the scaffold is not this functional interface.
6. **Functional readiness and reference experiment issue** — prerequisite: reviewed and accepted functional changes and methodology; verify end-to-end evidence, safety, known gaps and review dispositions; request explicit human readiness acceptance before any separately authorized controlled project run. Record negative or inconclusive outcomes without treating a readiness check as a historical pilot rerun.

The [Issue #10 maintainer decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496) selects issue branches and `main` as the sole permanent integration branch, subject to review and maintainer acceptance. The current [GOVERNANCE.md](../../GOVERNANCE.md#branching-and-releases) still describes branching as unresolved; reconcile that documentation through the appropriate accepted governance update, not by treating this roadmap as that update. Release policy, review details and branch protection remain separate decisions.

## Options, decisions and deferred work

| Decision needing maintainer approval | Candidate / tradeoff | Status |
| --- | --- | --- |
| Reference design and MVP boundary | R1–R6 above; narrower manual steps reduce infrastructure but may not establish delivery or quality evidence. | Pending; reconcile Issues #2, #6 and #8. |
| First adapter and evaluator | Manual capture plus deterministic checks and independent manual review is simplest; subprocess or another evaluator may be required by observable evidence and reproducibility needs. | Pending; demonstrate actual capabilities and limitations under Issues #5 and #6. |
| Lifecycle, ownership and isolation | Sequential local execution is simple; a UI-reconnectable owner adds robustness and complexity. Git workspaces alone are not security isolation. | Pending; reconcile Issues #3, #5 and #7, including authorization and cleanup. |
| Contracts, storage and technology baseline | Portable local evidence is a candidate; formats, validators, versions, integrity, sensitive data policy and migration remain open. | Pending; reconcile Issue #4 and accepted research needs. |
| Interface scope and evidence | Minimal shared-engine CLI and Streamlit views; richer charts and navigation are unnecessary without a research need. | Pending; reconcile Issue #7 and refresh/duplicate-start scenarios. |
| Readiness and sequencing | Distinct discovery, scaffold, adoption, functional readiness and research checkpoints above. | Sequence agreed in Issue #9; individual scope and readiness decisions pending. |

Deferred absent separate evidence and authorization: additional adapters, API integrations, concurrency/distributed execution, automatic orchestration, automated workflow decisions, rich workbench navigation/charts, automatic replay/rerun, broad statistical tooling, database/broker/API service, and release automation. Deferral does not waive safe failure handling, evidence provenance, independent assessment, or explicit unavailable measurements for whatever MVP is eventually accepted.

## Deliverables and acceptance evidence

This record is review evidence, **not proof that implementation criteria have passed**. Proposed future checks above must be performed on the authorized implementation and recorded with its revision.

| Issue #9 criterion or deliverable | Evidence in this record / remaining gap |
| --- | --- |
| Bounded proposal, every capability traceable | R1–R6 and capability table; methodology and capability selection remain pending. |
| Accepted scope versus proposals, dependencies and unresolved decisions | Context, decision table, issue plan and readiness record; no functional scope accepted here. |
| All five phases evaluated without dates or assumed requirements | Provisional roadmap; later phases explicitly deferred. |
| Shared Python engine, CLI and Streamlit minimum roles | Capability table and candidate path; interface details await decision. |
| No unjustified database, broker, distributed system, frontend or API | Technology and complexity section; no such infrastructure selected. |
| Implementation gated by scope and readiness decisions | Readiness record, decisions and separate issue plan; no authorization inferred. |
| Discovery, scaffold acceptance, adoption and functional readiness distinct | Roadmap and issue plan; each requires its own recorded evidence and decision. |
| Separate implementation issues and prerequisites | Issue plan describes proposed scopes and dependencies, not existing or authorized issues. |
| Confirmed sequencing versus MVP proposals | Context, roadmap and decision table distinguish them; maintainers must resolve remaining decisions. |

## Unresolved questions and next steps

Review the reference question and quality threshold, primary outcome, availability of actual instruction and cost measures, task strata, comparison and sample-size rationale before deriving final capabilities. Reconcile lifecycle and contract terminology, failure/cancellation and interruption semantics, storage integrity and sensitive evidence handling, adapter capability and workspace security, evaluator independence and treatment blinding, and UI ownership/duplicate-start behavior across Issues #3–#7. Record conflicts and decisions on their governing issues or linked artifacts; this proposal does not settle them. Decide the scaffold technology baseline and acceptance evidence separately from functional MVP choices. No implementation or pilot execution has been performed for this discovery.

## Sources and provenance

- [Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9), including maintainer bootstrap direction dated 2026-12-03; governing scope and sequencing.
- [README](../../README.md), [CONTRIBUTING](../../CONTRIBUTING.md), and [GOVERNANCE](../../GOVERNANCE.md): project direction, principles and provisional contribution/review rules.
- Discovery records for [Issues #2–#7](issue-002-purpose-scope-principles.md), [Issue #8](issue-008-chirp-skill-loading-pilot.md) and [Issue #10](issue-010-research-contribution-governance.md), linked individually at the top. They distinguish evidence from proposals and outstanding decisions.
- [Pilot source index](../research/pilot-001-sources.md): original archive and provenance; verification and limitations are reported in Issue #8's record, not independently repeated here.
- [Issue #10 maintainer branching decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496): decision separate from remaining governance and release questions.
