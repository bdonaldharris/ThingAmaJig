# Discovery: Issue #3 — Experiment and Trial Lifecycle

- Governing issue: [#3](https://github.com/bdonaldharris/ThingAmaJig/issues/3).
- Status: **Proposed; awaiting review and explicit maintainer decisions.**
- Related: [#2 purpose](https://github.com/bdonaldharris/ThingAmaJig/issues/2), [#4 contracts](https://github.com/bdonaldharris/ThingAmaJig/issues/4), [#5 execution](https://github.com/bdonaldharris/ThingAmaJig/issues/5), [#6 evaluation](https://github.com/bdonaldharris/ThingAmaJig/issues/6), [#7 interfaces](https://github.com/bdonaldharris/ThingAmaJig/issues/7), [#8 pilot](https://github.com/bdonaldharris/ThingAmaJig/issues/8), [#9 MVP](https://github.com/bdonaldharris/ThingAmaJig/issues/9), [#10 governance](https://github.com/bdonaldharris/ThingAmaJig/issues/10).
- Completed inputs: [Issue #2 purpose/scope record](issue-002-purpose-scope-principles.md), merged in [PR #14](https://github.com/bdonaldharris/ThingAmaJig/pull/14); [Issue #8 pilot record](issue-008-chirp-skill-loading-pilot.md), merged in [PR #15](https://github.com/bdonaldharris/ThingAmaJig/pull/15).
- Scope: lifecycle discovery, illustrative traces, and execution-ownership alternatives only. No runner, service, concurrency, schemas, dependencies, experiments, or historical pilot execution.

## Context and confirmed direction

The [README](../../README.md) establishes one Python engine shared by CLI and lightweight Streamlit interfaces, strategy neutrality, isolation, transparency, falsifiability, and reproducibility. Sequential, local, single-user execution and local persistence remain proposals, not accepted implementation requirements. [Governance](../../GOVERNANCE.md) reserves acceptance for maintainers; runtime operator authorization below is not project acceptance.

Recorded direction in [#9](https://github.com/bdonaldharris/ThingAmaJig/issues/9) separates discovery, authorized minimal scaffolding, independently reviewed/accepted scaffold, separately authorized Builder Garage adoption, and functional-harness/research readiness. Scaffolding excludes the runner described here. The [#10 maintainer decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496) confirms issue branches targeting the single permanent `main` branch; repository governance text still calls branching unresolved. This discrepancy belongs to #10 reconciliation, not a lifecycle policy change in this record.

Everything called a state, rule, requirement, or recommendation below is **proposed**. The tables are a reviewable conceptual model, not production data contracts. No lifecycle decision is inferred from backlog inclusion. This revision reconciles the completed Issue #2 and Issue #8 findings; Issue #4 contract reconciliation remains necessary before final acceptance. Issue #2's [explicit acceptance](https://github.com/bdonaldharris/ThingAmaJig/pull/14#issuecomment-7402767166) accepts the documentation artifact, not its pending recommendations. Issue #8 is completed through PR #15; its record still labels recommendations proposed. Neither completion approves this lifecycle or implementation.

Evidence labels:

- **Observed repository facts:** documentation-only foundation; no executable harness or existing test infrastructure.
- **Documented external behavior:** Streamlit sessions are per browser tab, scripts rerun on interactions, and Session State does not survive tab reload/closure or server crashes [S5].
- **Inferences/recommendations:** the lifecycle and ownership design below; not measured or validated by a prototype.
- **Verified supplied evidence:** Issue #8 records a 2026-12-05 archive download and 106/106 included-manifest checks; this revision uses that linked verification record, not a new download or replay. Manifest consistency does not establish authorship or execution history [S4].
- **Archived observations/reported findings:** pilot outputs, scorer results, blinded-review judgments and replay logs are preserved contents, not freshly executed or independently reproduced results [S4].
- **Unavailable evidence:** no interruption, cancellation, duplicate-start, or recovery measurements; exact pilot model revision, comparable token use, cost and model-only elapsed time are unavailable. Examples remain synthetic, not historical trial results.

### Reconciliation with completed Issues #2 and #8

Issue #2 defines useful research independently of hypothesis confirmation: preserve enough procedure, provenance and limitations for readers to assess positive, contrary or inconclusive findings. Its minimum report and scope test remain proposals, not universal metrics or schemas. Accordingly, lifecycle completion below means the declared procedure and evidence collection finished, not a quality pass, a confirmed hypothesis or project acceptance. The gate applies experiment-selected required evidence and records optional gaps rather than demanding unavailable provider measurements.

Issue #8 provides concrete evidence needs without authorizing infrastructure. The following mapping uses its manifest-checked inventory and archived findings; it does not claim that the pilot followed this proposed lifecycle:

| Completed finding / limitation | Lifecycle implication and remaining decision |
| --- | --- |
| Six fresh sessions, three per arm; assignment, pinned task/baseline/skill, model label/settings, patches, handoffs, scoring and review packets retained | Freeze run membership and per-trial conditions; preserve separate execution and evaluator provenance. Historical counts are not a sample-size rule |
| Archived baseline is `665a4ace0d09f974a8291bbd1c71ac27c7698ec0`; the source comment/handoff used a truncated 37-character value | Preserve exact resolved identifiers and source discrepancies in the gate; do not silently reconstruct a baseline from a malformed reference |
| Guidance file bytes are recorded; progressive opened-file totals are upper-bound proxies from self-reports, not actual token/context use | Preserve initial instructions, module availability/access and evidence class; expose unavailable measurements, never fill them with inferred token counts |
| All six archived common scorer outputs are 45/45, but only one trial per arm passed every blinded review dimension | Preserve scorer checks, test/build outcomes and independent rubric judgments separately; completed can include failed quality gates without an engine failure |
| Common clarification arrived after launch at varying times; directory ownership/instructions were not filesystem isolation | Freeze clarifications before future launch where possible; record delivery timing, recipients and deviations. Preserve actual isolation limits, not a sandbox claim |
| Archived replay artifacts exist, but Issue #8 ran no pilot/replay scripts; sample-size justification and a materiality margin are absent | Agent-free rescore/inspection stays distinct from new invocation; retain incomplete trials and their denominators. Quality margins, assignment order and incomplete-trial analysis remain Issue #6 decisions |

The pilot's common postlaunch clarification is a documented confounder, not proof of an unauthorized human action; its report separately says there was no direct user intervention in individual trials. The prospective conservative policy below would record such a delivery and stop affected trials if frozen conditions changed. Applying that policy to future trials does not relabel, invalidate or overwrite historical pilot results. If a future treatment deliberately includes adaptive guidance, its authorization and measurement protocol need a separate Issue #4/#5/#6 decision.

## Discovery questions and findings

### 1. Vocabulary and contract reconciliation

Use the README vocabulary without introducing another nesting level:

| Concept | Proposed lifecycle meaning | Boundary to reconcile |
| --- | --- | --- |
| Experiment | Versioned research question/hypothesis, rationale, declared comparison and evaluation criteria | #2 defines scope; #4 decides identity, revision and validation contracts |
| Treatment | Strategy/configuration selected for a trial; not a lifecycle owner | #4 representation; #5 adapter-visible configuration |
| Baseline | Preserved starting state, not automatically a control treatment | #4 baseline identity; a control condition is a treatment |
| Subject | Authorized repository/application/task being studied | #4 subject and workspace references; #5 isolation |
| Run | One fixed execution batch with an ordered, nonempty trial plan | #4 membership/order/lineage; no implicit equivalence to a process |
| Trial | One treatment execution under recorded conditions, including its evaluation | #4 identifiers and result envelope; #5 invocation boundary |
| Agent Adapter | Invocation/observation mechanism, not the owner of lifecycle decisions | #5 dispatch, stop acknowledgement and instrumentation; #4 provenance |
| Evaluator / evaluation | Assessment mechanism / its assessment, with provenance distinct from agent execution outcome | #6 criteria, independence, blinding, result validity |
| Artifact / measurement | Preserved evidence / observed result, with availability and provenance | #4 references/integrity; #6 interpretation |

One run references one frozen experiment revision and its plan. Each planned trial has an identity before dispatch. A trial permits at most one experimental agent invocation in this conservative model; adapter-internal retries and multi-invocation treatments need an explicit #4/#5 decision rather than hidden retries. Run and trial states are separate: a run can be active while a trial is preparing or evaluating.

There is no finalized data-contract specification in the current repository. These names align with the README and #4's discovery scope, not an accepted schema. State spellings, serialization, identity generation, revisioning, optionality, and event representation remain #4 decisions.

### 2. Transition authority and evidence shared by all tables

Proposed roles:

- **O — operator:** a human authorized to use the subject and environment; creates definitions, requests starts/stops, and authorizes interventions.
- **E — engine owner:** sole writer for a claimed run and its trials; validates requests and commits transitions. CLI/UI submit commands, not state mutations.
- **R — recovery authority:** an explicitly authorized operator using the engine's reconciliation path, only after exclusive ownership is established. It cannot infer that a silent external agent has stopped.
- Adapters/evaluators report observations to E; neither they nor an experimental agent grant human authorization or change state directly.

Every transition, including creation, proposes a durable record of entity/parent identities, frozen revision, previous/next state, per-entity sequence, timestamp, trigger/reason, requester, committing owner and ownership generation, expected prior state, relevant authorization, and evidence references with integrity/availability status. Evidence also identifies its producer/source, collection time, and class: observed measurement, archived record, reported assertion/judgment, estimate/proxy, inference or unavailable. Integrity verification never promotes a historical assertion to a fresh observation. These are semantic obligations, not a prescribed JSON/JSONL/database schema. Table evidence is **additional** to that common record.

E accepts a transition only from its expected state and current ownership generation. Repeated commands return the recorded result rather than another transition; rejected/stale commands retain an audit reason. Only the transitions listed below are permitted. A set of source states in a row means the same rule applies individually to each. Non-transition observations, annotations, and rejected commands do not invent state changes.

Persist intent before an external side effect, then persist its observed result. A crash between those records leaves an uncertain effect, not proof it did not occur. If evidence cannot be persisted, do not launch further work; reconcile the last durable state later and label any lost interval unknown. Never manufacture a terminal event that the crashed process could not write.

Terminal states have no outgoing transitions. Corrections, late evidence, cleanup results, and later evaluations are linked addenda, not overwrites. Completion records evidence collection, not hypothesis confirmation.

### 3. Experiment creation and definition

These are definition states, not execution outcomes. Runs never mutate a frozen definition.

| From → to | Trigger / guard | Requester → committing owner | Additional persisted evidence |
| --- | --- | --- | --- |
| Absent → draft | Create a research question or a new linked revision | O → E | Question, author, initial hypothesis or explicit missing fields; source revision when revising |
| draft → draft | Edit before freezing | O → E | Revision/diff, treatments, subject/baseline, controls, selected measurements and criteria |
| draft → defined | Definition validation passes and O freezes it | O → E | Hypothesis, falsifying/contrary outcomes, validation report, immutable resolved definition and digest |
| draft → draft | Definition validation fails | O → E | Field/semantic errors; no execution permitted |
| draft, defined → archived | Retire definition from future starts | O → E | Reason and retained revision/run links; existing active runs are not cancelled |

`archived` is terminal for that revision, not deletion. `defined` means frozen, not scientifically endorsed or necessarily runnable in today's environment. Changes after freezing create a new draft revision linked to the old one; they do not reopen `defined` or alter existing runs. Definition validation checks treatment completeness, resolvable baseline/subject references, compatible conditions and declared evaluation criteria without invoking agents.

### 4. Run lifecycle

| From → to | Trigger / guard | Requester → committing owner | Additional persisted evidence |
| --- | --- | --- | --- |
| Absent → created | Submit a deliberate start intent for a defined, nonarchived revision | O → E | Start-intent identity, definition digest, proposed ordered plan |
| created → ready | Resolve and validate the entire batch without experimental invocation | E → E | Frozen plan, trial identities, configuration checks, planned stopping/evaluation policy |
| created → invalid | Batch validation fails | E → E | Errors; zero dispatched trials |
| ready → active | Exclusive owner claim and execution authorization confirmed | O or recorded start authorization → E | Owner generation, environment/preflight evidence, claim and start acknowledgement |
| created, ready → cancelled | Authorized cancellation before execution | O → E | Request receipt; not-started dispositions against proposed plan positions in created, or frozen plan/allocated identities in ready |
| active → stopping | Cancellation, first unsuccessful trial, or unrecoverable run-level fault | O or E → E | Stop cause, boundary, affected trials; prohibit further dispatch |
| active → completed | Every planned trial is completed and batch evidence is sealed | E → E | Trial/result index, completeness and limitations, aggregate summary |
| stopping → cancelled | Operator cancellation is the recorded stop cause; all work is quiescent | E → E | Stop acknowledgements, remaining planned trials marked cancelled, any uninstantiated plan positions recorded as not started |
| stopping → failed | Failure is the recorded stop cause; all work is quiescent | E → E | Failure category; completed trials retained, remaining planned trials cancelled with batch-stop reason, any uninstantiated plan positions recorded as not started |
| created, ready, active, stopping → interrupted | Ownership lost or explicitly relinquished; R reconciles durable records and uncertain effects | R → R | Last known phase/owner, evidence gaps, live-work disposition and reconciliation basis |

`created`, `ready`, `active`, and `stopping` are nonterminal; `invalid`, `completed`, `cancelled`, `failed`, and `interrupted` are terminal. E may encounter validation infrastructure faults while created/ready: do not label them invalid input. If progress cannot safely continue, E stops dispatch and explicitly relinquishes ownership before R can reconcile to interrupted. If that handoff cannot be persisted, R must establish exclusive recovery authority from the last durable evidence; an error or heartbeat timeout alone does not grant takeover.

Trial identities are allocated during `created → ready`, but trial lifecycle records are instantiated as `planned` only after the run enters `active`, before selecting its first trial. A cancellation in `created` refers to positions in the preserved proposed plan, not nonexistent trial identities; in `ready` it refers to the frozen plan and allocated identities. Neither creates trial execution records. If instantiation is interrupted partway, reconcile existing nonterminal trial records and record the remaining plan positions as not started.

Proposed simplest batch policy is **fail-fast**: an invalid/failed trial stops the batch; an individually cancelled trial also stops it with cancellation cause. No implicit skipping or retry. Trials already completed remain completed. Cancellation or failure cannot turn those results into successes or erase them. A run cancellation before `active` has no instantiated trial records; preserve the full plan and explicitly record each planned position as not started.

Issue #8's sample-size and incomplete-trial findings expose a tradeoff: fail-fast can leave arms imbalanced and make missingness depend on treatment or order. It is an operational safety proposal, not an accepted comparison policy. Predeclare ordering, stopping rules and incomplete-trial treatment with Issue #6 before a comparison. Reports retain planned, started, terminal and not-started counts by treatment and stop reasons; do not silently exclude failures, score not-started trials as zero, or substitute reruns for originals. Whether to continue safely after a failure, and how to analyze failures/missingness, remain pending decisions.

The first durably accepted stop cause wins for run classification; subsequent causes are recorded too. A cancellation arriving after `completed` is recorded as too late. An interruption overrides neither history nor known trial outcomes: the run becomes interrupted because its batch finalization was not confirmed. Continue-on-failure and resuming batches are alternatives needing acceptance.

### 5. Trial lifecycle

| From → to | Trigger / guard | Requester → committing owner | Additional persisted evidence |
| --- | --- | --- | --- |
| Absent → planned | Run has entered active; instantiate each frozen plan position before any trial selection | E → E | Allocated trial identity, run/position, treatment, subject/baseline, intended conditions |
| planned → validating | Select next trial while run is active | E → E | Resolved inputs and validation start |
| validating → invalid | Input/compatibility checks fail | E → E | Specific validation errors; no agent invocation |
| validating → preparing | Checks pass | E → E | Validation report, resolved configuration digest |
| preparing → executing | Pre-invocation gate passes; persist dispatch intent before invoking | E → E | Gate manifest, invocation identity/intent, adapter acknowledgement when available |
| executing → evaluating | Agent exit/output collection confirmed; required outputs available | Adapter observation → E | Exit status, output/artifact manifest, missing optional measurements |
| evaluating → completed | Declared evaluation finishes and evidence is sealed | Evaluator observation → E | Evaluator versions/inputs, separate check and rubric-dimension outcomes, reviewer identity/role, independence and blinding status/limits, aggregate decision and unavailable evidence |
| preparing, evaluating → awaiting_intervention | Declared safe checkpoint requires human action; no agent in flight | E → E | Prior phase, question/reason, permitted actions, deadline and authorizing policy |
| awaiting_intervention → preparing or evaluating | Authorized unchanged-condition continuation to **the recorded prior phase only** | O → E | Actor, decision, reason, before/after evidence and deviation classification |
| preparing, executing, evaluating → stopping | Phase failure, timeout, or cancellation received | E or O → E | Failure/stop intent, last confirmed progress, target work and stop deadline |
| awaiting_intervention → stopping | Rejection, expired deadline, changed-condition request, or cancellation | O or E → E | Decision/timeout, prior phase, requested change; never silently apply it |
| planned, validating → cancelled | Cancel trial or stop its batch before side effects | O or E → E | Request or parent stop reason; explicitly not invoked |
| stopping → failed | Failure caused stop and quiescence is confirmed | E → E | Phase/category, error/exit details, partial artifacts, missing evidence |
| stopping → cancelled | Cancellation caused stop and quiescence is confirmed | E → E | Stop acknowledgement, any partial effects and intervention/deviation links |
| planned, validating, preparing, executing, evaluating, awaiting_intervention, stopping → interrupted | Ownership lost or explicitly relinquished; R reconciles without resuming execution | R → R | Last durable event, unknown interval/effects, known external-work status |

All source/destination names in the table are states. `invalid`, `failed`, `cancelled`, `interrupted`, and `completed` are terminal. Nonterminal states describe the current phase; `awaiting_intervention` is a checkpoint, not successful completion. No transition from `executing` directly to a human checkpoint is offered: stop the agent first and create a linked new trial if further invocation is needed.

An evaluator's negative quality finding is a **completed** trial, not an engine failure. As Issue #8 demonstrates, a perfect automated score cannot substitute for independent review or erase failed rubric dimensions; preserve each gate and its provenance even when an aggregate is reported. Record blinding breaches and independence limitations rather than claiming independence from a role label alone. Evaluator crash or missing required output is a phase failure; optional unavailable measurements may yield completed/inconclusive only under the predeclared criteria. A nonzero experimental agent exit is a failure under this proposal, not a fabricated evaluation; alternative experiments that intentionally study such exits need a declared #5/#6 policy.

### 6. Pre-invocation preservation gate

Before `preparing → executing`, E must durably preserve or explicitly fail on missing required material:

1. Frozen hypothesis/criteria and plan; trial/run/treatment identities and lineage; resolved treatment parameters, task/clarifications and instructions, including ordering/loading policy. Preserve initial guidance and planned module availability; capture actual module access/delivery during execution with its source and measurement limits.
2. Authorized subject and exact baseline, pinned source/dependency/adapter versions, selected model identity/settings/seed where available, environment facts, and declared unknown provider details.
3. Isolation/workspace identity and starting-state integrity; authorization and allowed tools/network/paths, resource/time/cost limits and cancellation capabilities. Disposable Git workspaces are not security sandboxes.
4. Evaluator definitions/versions, independent-review rubric and blinding plan where applicable, selected measurements, required versus optional evidence, and declared intervention/stopping policy. For comparisons, preserve the primary outcome, analysis, quality/materiality decision rule and sample-size rationale; this record supplies no numeric thresholds or fixed counts.
5. Capture destination readiness, input manifest/digests, ownership claim, durable invocation intent and cancellation recheck at dispatch. A run-level preflight does not replace this per-trial check.

Do not persist secret values: preserve safe credential references and availability only. Retain originals in an appropriately restricted evidence location, publish only reviewed safe material, and link any redaction derivative and reason without disclosing sensitive content. Integrity digests establish identity, not authorization or trust. The gate preserves known conditions; it cannot promise identical outputs from nondeterministic or changing providers.

### 7. Failures, cancellation, intervention, and recovery

- **Partial failure:** retain valid earlier outputs and complete trials; mark incomplete artifacts and unavailable measurements explicitly. Cleanup is separately recorded and cannot erase evidence or rewrite the trial outcome. No new work in an unverified workspace.
- **Cancellation boundary:** a command receipt is not a stopped agent. Persist request and stop intent, cease scheduling, request cooperative stop, and confirm exit/quiescence before `cancelled`. A race with dispatch leaves a recorded in-flight invocation to stop, never an assumption that it did not run.
- **Unresponsive/external work:** forced termination requires preauthorized scope or fresh O authorization. Use a configured grace deadline; if exit cannot be confirmed, retain stopping/unknown status until R reconciles to interrupted. Quarantine the workspace and block new experimental dispatch until possible survivors are contained or independently confirmed stopped. Browser closure alone is not cancellation.
- **Interruptions:** a stale heartbeat or PID alone is not proof of death. R checks ownership generation, process identity and adapter/provider evidence; it preserves uncertainty if confirmation is impossible. Mark unfinished instantiated trials and the run interrupted; never alter already terminal trials. Uninstantiated plan positions are recorded as not started.
- **Recovery:** read and verify the last durable record and artifact integrity; record missing/torn evidence, do not reconstruct success from logs alone. Reattach read-only to a proven live owner, or establish exclusive recovery authority and reconcile. Recovery takeover claims a new ownership generation that rejects later writes or dispatch attempts from the old generation; this does not stop already dispatched external work, which still requires containment/quiescence checks. The fencing mechanism remains unselected, and takeover must be refused if exclusivity cannot be established. An interrupted trial stays terminal. New agent work requires a separately authorized rerun with new identities, clean baseline, and lineage. No exactly-once external invocation guarantee is claimed.
- **Authorized interventions:** start/cancel; checkpoint continuation/rejection; force-stop; recovery ownership takeover; rerun; and any proposed condition, scope, limit, instruction, or criterion change require attributable authority and a reason. Agent output requesting permission is evidence, not permission. Record requests, approvals/denials, timing, prior phase, evidence and deviations, including manual edits.
- **Changes versus continuation:** an unchanged-condition checkpoint may return only to its prior preparing/evaluating phase. A changed input, new agent guidance, manual subject modification, relaxed limit or revised evaluation criterion cannot masquerade as an ordinary continuation. Stop this trial and propose a new revision/trial, or a separately labelled post-hoc evaluation; preserve both versions. Record clarification content, sender/authority, recipients, delivery time relative to dispatch, acknowledgement and whether frozen conditions changed. A declared unchanged-condition approval differs from a new task clarification. Unauthorized effects are recorded as deviations and stop the trial; Issue #6 determines comparative eligibility and confounder handling without rewriting observed outcomes.
- **Timeouts while waiting:** a predeclared checkpoint deadline triggers failure via stopping, not consent. If ownership itself is lost, use interruption instead. No unrecorded human repair or automatic experimental retry.

### 8. Replay versus rerun

| Operation | Inputs / permitted work | New records and limits |
| --- | --- | --- |
| Inspect | Read preserved records/artifacts | No agent, evaluator, or trial state change |
| Replay | Verify preserved inputs/outputs and rerun declared deterministic checks on copies | **No experimental or evaluator agent invocation**; separate replay identity, source trial/artifact digests, evaluator revision/environment and result; original trial unchanged |
| Rerun | Recreate recorded procedure, invoke the experimental agent again under fresh authorization | New run and trial identities/results, linked source run/trial, original and changed conditions, purpose and differences; never reuse an old result as the new observation |

Replay can reproduce checks and derived measurements only when necessary artifacts, evaluator versions and environment are available. It cannot recreate missing prompts/tool traces, provider state, true token counts from file sizes, agent reasoning, or original nondeterministic outputs. A changed evaluator is a new post-hoc assessment, not confirmation of the original evaluation. An agent-based reassessment is separately authorized new evaluation work, **not replay**; #4/#6 must settle its record/lineage model.

Do not execute preserved scripts merely because they are artifacts. Review/authorize checks, use isolated copies and appropriate execution controls, and disable agent/provider dispatch during replay. Missing or corrupt evidence yields an explicit unavailable/failed replay assessment, not guessed values or mutation of the source trial. Historical pilot replay or rerun is not authorized by this record.

## Options and tradeoffs

### Session independence and execution ownership

Streamlit's documented rerun/session lifetime [S5] supports the inference that Session State or a disabled button alone is not durable execution ownership. Browser independence, Streamlit server independence, and survival of OS/process failure are different promises.

| Option | Refresh/closure behavior | Costs, limitations and disposition |
| --- | --- | --- |
| Synchronous Streamlit script owns execution | Tied to script/session lifecycle; no reliable independence claim | Simplest demonstration, but fails candidate session independence; widget guards are insufficient duplicate protection |
| In-process thread/cache owns execution | Could separate work from an individual script rerun | Shared server lifetime; reload/crash/redeployment loses ownership; requires thread/context and shutdown validation; not a demonstrated durable solution |
| Explicit local CLI-owned engine process; UI observes/requests actions | Can outlive browser and Streamlit server if independently launched | Smallest recommended candidate: user must keep owner alive and know its identity; no automatic restart or host-crash survival |
| UI launches a separate local engine process | Could outlive browser; server-exit behavior platform-dependent | Convenient but adds launch/acknowledgement races, process supervision and shutdown obligations; defer until #7 validates need |
| Service/broker/distributed worker | Could decouple client/server and supervise ownership | More deployment/security/transaction complexity; no demonstrated need; outside this issue |

Recommend investigating **explicit CLI ownership of the same Python engine**, not a second engine or API service. UI configuration, monitoring and control should use the eventual shared command semantics; how requests reach an independently owned process remains an open #4/#7 interface decision, not an adopted transport. No detached worker or service is implemented or authorized here.

### Duplicate prevention proposal

One authorized start intent should map durably to one run. A local exclusive owner claim prevents concurrent dispatch, while an idempotency record handles repeated commands. Neither alone solves both problems.

1. Explicit confirmation creates/preserves a start-intent identity bound to a frozen definition/plan digest, before submission. UI reruns only read status; reconnection lists existing intents/runs rather than auto-starting.
2. Atomically claim the intent and record its run identity. Repeated identity plus matching digest returns that run; a mismatched digest is rejected. A deliberate replicate/rerun needs a new intent, not deduplication by configuration hash.
3. Claim one active local execution owner across CLI/UI; only the current generation can dispatch or mutate state. A second start is rejected as busy under the sequential proposal.
4. Persist invocation intent before dispatch and reconcile an uncertain acknowledgement; never automatically redispatch after an owner crash. An external provider may have accepted work despite a lost response.

Tradeoffs: UI-only flags are cheap but fail across sessions/processes. An exclusive file/OS lock plus durable intent journal could suit a single host, but atomic claim/commit, filesystem durability, stale ownership and portability need validation. Transactional storage could simplify atomic uniqueness/state updates but adds a storage decision not yet justified. Content-hash-only deduplication wrongly merges intentional replicates. No filesystem layout, database, locking library, heartbeat timeout, or transport is selected.

Acceptance investigation for later authorized implementation: submit the same intent twice and from CLI/UI; disconnect after submission before acknowledgement; reload/close the browser; restart Streamlit with the CLI owner live; kill the owner before/after provider acceptance; simulate incomplete persistence and stale ownership; attempt a new intentional replicate. Expected observations are one run per intent, no second dispatch on uncertainty, preserved gaps, and no experimental execution owned by a browser session. These are **proposed checks, not tests run here**.

## Traceable illustrative examples

All identities and evidence labels below are hypothetical. Every arrow uses the tables' common transition evidence; named records illustrate additional evidence, not a required file format. Unless stated otherwise, each run follows `created → ready → active`.

| Case | Trace | Evidence and terminal interpretation |
| --- | --- | --- |
| X1 Completion, contrary result | Definition `draft → defined`; run R1 active; T1 `planned → validating → preparing → executing → evaluating → completed`; R1 `active → completed` | D1 frozen hypothesis/criteria; V1 validation; G1 gate; I1 dispatch/exit; A1 artifacts; E1 negative quality judgment. Trial completed; hypothesis not supported |
| X2 Validation failure | R2 active; T2 `planned → validating → invalid`; R2 `active → stopping → failed` | V2 incompatible treatment/adapter; no dispatch intent or agent call. Remaining planned trials cancelled. Invalid batch input caught earlier instead gives run `created → invalid` with no dispatched trials |
| X3 Agent failure | R3 active; T3 `planned → validating → preparing → executing → stopping → failed`; R3 `active → stopping → failed` | G3/I3 preserved inputs and exit failure; partial A3 logs/output retained; evaluation unavailable, not zero quality. No automatic retry |
| X4 Cancellation during execution | R4 active; T4 `planned → validating → preparing → executing → stopping → cancelled`; R4 `active → stopping → cancelled` | C4 actor/reason/receipt and stop intent; I4 confirmed exit; partial A4 and not-started dispositions. Without exit confirmation do not claim cancelled; use X5 reconciliation |
| X5 Owner interruption and recovery | R5 active; T5 last durable state executing; owner disappears; R confirms lost ownership, then T5 `executing → interrupted`, R5 `active → interrupted` | I5 dispatch intent without reliable exit; Q5 recovery actor/claim, last sequence, possible survivor and unknown effects. Contain/verify survivor before new dispatch. Authorized rerun R6/T6 links R5/T5 and uses new baseline workspace/results |
| X6 Human intervention | R7 active; T7 `planned → validating → preparing → awaiting_intervention → preparing → executing → evaluating → completed`; R7 `active → completed` | H7 checkpoint asks for scoped authorization already described in the plan; O records unchanged-condition approval before proceeding, G7/I7/E7 retained. Refusal cancels via stopping; deadline expiry fails via stopping; changed instructions require a new trial, not this continuation |
| X7 Evaluation failure and replay | R8 active; T8 `planned → validating → preparing → executing → evaluating → stopping → failed`; R8 `active → stopping → failed`; later replay P8 | A8 intact outputs and evaluator error retained. Authorized deterministic replay records separate evaluator inputs/version/results; T8 remains failed. No agent invocation and no promotion to completed |
| X8 Duplicate request / reconnect | Start intent S9 submitted twice for the same digest returns R9; reconnect reads R9 while T9 is executing | S9 → R9 receipt, owner generation and one I9 invocation intent; a fresh intent S10 is required for a deliberate replicate. A crash after I9 with unknown acceptance follows X5, not a second invocation |

X1–X8 are logical walkthroughs, not observed measurements, pilot findings, or evidence that process survival/atomicity works.

## Recommendations

Propose the conservative state model, pre-invocation evidence gate, fail-fast batch policy, explicit authorized checkpoints, and immutable terminal trials with linked reruns. This makes failed and inconclusive outcomes visible without building infrastructure. Investigate CLI-owned, sequential local execution and durable start-intent deduplication first; select mechanisms only after #4/#5/#7 reconciliation and #9 acceptance.

## Deliverables and acceptance evidence

| Governing deliverable / question / criterion | Coverage and remaining gap |
| --- | --- |
| Lifecycle specification: states, transitions, terminal outcomes and authorities | Sections 2–5 enumerate allowed edges, triggers, guards, owners and common/additional persisted evidence; conceptual review only, awaiting #4 contract reconciliation |
| Partial failure, cancellation, interruption and recovery effects | Sections 6–7; X2–X7 preserve partial/unknown evidence and prevent implicit retry |
| Conditions preserved before agent runs | Section 6 gate; X1/X3 reference manifests; adapter-specific capture feasibility pending #5 |
| Failure/intervention examples including validation, agent failure, interruption, cancellation and completion | X1–X7 cover each; illustrative, not executed tests |
| Replay avoids agents; rerun creates new results and retains lineage | Section 8; X5/X7; post-hoc agent assessment contract still open |
| Execution outlives refresh/closure without duplicate initiation; alternatives and tradeoffs | Ownership and duplicate-prevention options; S5 documented motivation and X8; no runtime validation or guarantee |
| Authorized and recorded interventions | Sections 2 and 7; X6; authorization representation pending #4/#10 |
| Unresolved decisions and data-contract terminology reconciliation | Completed-input reconciliation above and Section 1 mapping; Issue #2 scope and Issue #8 pilot findings incorporated, with proposals still pending; no finalized Issue #4 artifact exists in this checkout |

Checks performed: repository/governance/template review, source inspection, state/trace walkthrough, and issue acceptance mapping; revised on 2026-12-05 against the completed Issue #2 and Issue #8 records and their PR/issue status. This reconciliation relies on Issue #8's verification record; it does not redownload the archive or repeat its checks. No application, prototype, test suite, benchmark, historical replay, or pilot rerun is executed by this documentation discovery. Publication checks and independent review findings belong in the PR; acceptance remains a human decision.

## Decisions requiring maintainer approval

| Decision | Recommendation | Alternatives / rationale | Status / decision link |
| --- | --- | --- | --- |
| State names, scope and event contracts | Adopt semantic boundaries only after #4 alignment | Fewer phases simplify storage but hide failure location | Pending — #3/#4 |
| Batch stopping policy | Fail-fast for operational safety; preserve all planned dispositions and treatment counts | Issue #8 incomplete-trial/sample-size findings require comparing safe continuation and predeclared missingness/order policies; fail-fast may bias comparisons | Pending — #3/#6 |
| Recovery semantics | Terminal interrupted trials; explicit new rerun; no automatic redispatch | In-place resume needs adapter checkpoints and stronger effect guarantees | Pending — #3/#5 |
| Cancellation and deadlines | Confirm quiescence; record unknown effects; preauthorize force-stop scope | Some external adapters cannot cancel; constrain eligibility or preserve uncertainty | Pending — #3/#5 |
| Human checkpoints / deviations | Unchanged-condition safe checkpoints only; changed conditions create new lineage | In-trial adaptation may be a valid future treatment if declared and traceable | Pending — #3/#6/#10 |
| Execution ownership | Investigate separately launched CLI-owned engine | UI-launched process is easier to use but requires supervision validation | Pending — #3/#7/#9 |
| Duplicate prevention / persistence | Durable intent identity plus exclusive owner; no exactly-once claim | File/OS primitives versus transactional storage require evidence and #4 decision | Pending — #3/#4/#7 |
| Invocation and reassessment boundaries | One experimental invocation per trial; separate replay/assessment identities | Adapter retries, multi-agent treatments and evaluator-agent calls need explicit contracts | Pending — #4/#5/#6 |

## Unresolved questions and next steps

- Obtain remaining maintainer decisions; this record incorporates completed Issue #2 and Issue #8 findings without accepting their pending recommendations or resolving Issues #4, #5, #6, #7 or #10 on their behalf.
- Reconcile configuration revisions, parent identities, result/evaluation lineage, missing evidence, ordering, atomic commits and schema evolution with #4; transport and lock recovery remain unselected.
- Ask #5 which adapters can acknowledge dispatch, expose external work identity, cancel, isolate effects and capture the proposed gate. Define time/cost limits, checkpoint deadlines and secret-safe evidence requirements per adapter.
- Ask #6 when unavailable observations permit inconclusive completion, how partial trials/fail-fast ordering affect comparisons and denominators, and how separate quality gates, replay/evaluator changes and timed clarifications affect validity/blinding. Use Issue #8's documented confounders and missing materiality/sample-size justification, not its historical six-session count as a default.
- Ask #7 how start intents survive a lost acknowledgement and how a UI requests cancellation from a CLI owner without owning execution. Acceptance should explicitly distinguish browser, server and host failure guarantees.
- Use the completed Issue #8 inventory, manifest verification and gap register as the pilot input. Archive consistency is verified there; historical trials, scripts, replay and branch observations were not rerun or independently audited. Do not modify its source archive, subject branches or verification history, or assume pilot scripts satisfy the proposed replay restrictions.
- Let #9 determine minimal executable scope and separately authorize validation. No storage, worker, service or experimental code is approved here.

## Sources and provenance

Originally inspected on 2026-12-04; reconciled on 2026-12-05 after merging `main` at `50b1d0a5487c8e80749803e67472d23c37473f8f`. Issue contents may evolve. These sources establish scope, verification provenance and documented facts, not acceptance of this proposal.

- **S1:** [Issue #3](https://github.com/bdonaldharris/ThingAmaJig/issues/3), governing discovery questions, deliverables and exclusions; no issue comments at inspection.
- **S2:** Repository [README](../../README.md), [CONTRIBUTING](../../CONTRIBUTING.md), [GOVERNANCE](../../GOVERNANCE.md), [SECURITY](../../SECURITY.md), [discovery convention](README.md) and [template](TEMPLATE.md), originally inspected at `da90708049554be14de86411ad363b6af88894e7`, with merged updates inspected at the `main` revision above. [Issue #2 record](issue-002-purpose-scope-principles.md) and [PR #14 acceptance](https://github.com/bdonaldharris/ThingAmaJig/pull/14#issuecomment-7402767166) establish completed purpose discovery and documentation-only acceptance; pending recommendations remain pending.
- **S3:** Related discovery issues linked above, especially [#4](https://github.com/bdonaldharris/ThingAmaJig/issues/4) for contracts and [#6](https://github.com/bdonaldharris/ThingAmaJig/issues/6) for evaluation/reproducibility. They coordinate unresolved work, not adopted contracts.
- **S4:** Completed [Issue #8 record](issue-008-chirp-skill-loading-pilot.md) and [pilot source index](../research/pilot-001-sources.md), merged in [PR #15](https://github.com/bdonaldharris/ThingAmaJig/pull/15). They record a 183,553-byte archive, measured SHA-256 `fe8f6b67ca8b62a2da57733844b00284d433490c33d9cf75ac668a5ffd13b2d7`, 106/106 manifest checks, inventory, corrected baseline, archived outcomes and explicit gaps. No new download, checksum verification or execution was performed for this reconciliation. Neither manifest consistency nor issue completion independently validates historical execution or approves proposed requirements.
- **S5:** Streamlit's [Session State documentation at revision `af1f79c9f47f24b8cdc44701f929f7c8db08e2a3`](https://github.com/streamlit/docs/blob/af1f79c9f47f24b8cdc44701f929f7c8db08e2a3/content/develop/concepts/architecture/session-state.md), especially introduction and caveats. Source retrieved through GitHub after the documentation website was unreachable; this documents session behavior, not a tested ownership design or a selected Streamlit dependency version.

AI assistance: GitHub Copilot drafted this proposal and assisted source/consistency review. Synthetic examples are explanatory artifacts, not agent-generated experimental observations or maintainer acceptance.
