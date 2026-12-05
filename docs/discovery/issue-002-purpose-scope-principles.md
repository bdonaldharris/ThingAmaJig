# Discovery: Issue #2 — Project Purpose, Scope and Design Principles

- Governing issue: [Issue #2: Project Purpose, Scope and Design Principles](https://github.com/bdonaldharris/ThingAmaJig/issues/2)
- Status: Proposed; no maintainer acceptance of this record or its recommendations is recorded.
- Related issues and records: [Issue #1: ThingAmaJig Discovery and Research Backlog](https://github.com/bdonaldharris/ThingAmaJig/issues/1); Issues [#3](https://github.com/bdonaldharris/ThingAmaJig/issues/3)–[#7](https://github.com/bdonaldharris/ThingAmaJig/issues/7); [Issue #8: Preserve and Document Chirp's Initial Research Pilot](https://github.com/bdonaldharris/ThingAmaJig/issues/8); [Issue #9: Define MVP Scope and Implementation Roadmap](https://github.com/bdonaldharris/ThingAmaJig/issues/9); [Issue #10: Define Research Contribution and Governance Standards](https://github.com/bdonaldharris/ThingAmaJig/issues/10).
- Scope and exclusions: Record the project's purpose, boundaries, principles, and proposed success criteria before implementation. This is documentation-only; it does not authorize application code, strategies, detailed schemas, dependencies, release automation, or a final MVP.

## Context and confirmed direction

### Agreed project direction

ThingAmaJig is a public NotableBIT Labs Experimental Agentic Engineering Harness, licensed MIT. It investigates how agentic engineering practices work, what they cost, where they fail, and which conditions affect outcomes. Its initial research domains are skill loading, orchestration, and automation. These are starting points, not permanent limits. Builder Garage applies engineering practices; ThingAmaJig investigates their theories and practices. Builder Garage is the first research beneficiary, not a runtime or architectural dependency. [README](../../README.md#purpose-and-research-objectives), [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2), [LICENSE](../../LICENSE).

The agreed architectural direction is one Python research engine shared by a CLI and a lightweight Streamlit interface; research logic belongs in the engine, not either interface. No application, CLI, workbench, runner, adapters, or experimental strategies are implemented in this discovery phase. [README](../../README.md#architectural-direction).

### Principles

| Principle | Application to research |
| --- | --- |
| Lightweight | Minimize infrastructure, dependencies, and operational complexity. |
| Experiment-first | Add functionality only to serve a legitimate research need. |
| Reproducible | Preserve inputs, conditions, configurations, and results sufficiently to repeat the procedure and assess its limits. |
| Isolated | Prevent unintended interference between experiments and subject environments; do not imply a security sandbox without evidence. |
| Harness-agnostic | Avoid dependence on a particular agent execution environment. |
| Observable | Capture actual execution evidence wherever technically possible, and identify what cannot be observed. |
| Extensible | Allow new strategies to be investigated without substantial architectural changes. |
| Evidence-driven | Distinguish measurements, observations, assertions, estimates, proxies, and inferences. |
| Non-prescriptive | Do not assume the theories or strategies under investigation are correct. |
| Incremental | Introduce complexity only when justified by research requirements. |
| Transparent | Explicitly identify unavailable measurements, uncertainty, and experimental limitations. |
| Falsifiable | Make it possible for evidence to contradict or invalidate a hypothesis. |

These are the twelve principles currently stated in the repository. Their wording above applies them to this specification; it does not establish a detailed implementation or measurement contract. [README](../../README.md#design-principles).

## Discovery questions and findings

### What minimum evidence makes an experiment useful and its limitations understandable?

**Documented requirements:** The project calls for controlled, measurable, reproducible experiments; preservation of inputs, conditions, configurations, and results; explicit unavailable measurements; separation of evidence from interpretation; and acknowledgement of controls, confounders, and nondeterminism. Evidence may include measurements and artifacts, but estimates, proxies, manual assertions, and inferences must not be presented as direct observations. [README](../../README.md#evidence-and-measurements); [Issues #4](https://github.com/bdonaldharris/ThingAmaJig/issues/4), [#5](https://github.com/bdonaldharris/ThingAmaJig/issues/5), and [#6](https://github.com/bdonaldharris/ThingAmaJig/issues/6).

**Proposed minimum for an interpretable report:** State the research question and hypothesis; identify subject, baseline, treatment, and relevant conditions; declare evaluation criteria and intended measurements; preserve available inputs, outputs, and provenance; report results separately from interpretation; and identify missing evidence, uncertainty, limitations, and reproduction steps. The minimum should scale to the question: no universal list of metrics, sample size, schema, or exact-output reproducibility is established here. An experiment can still be useful when results are negative or inconclusive, provided readers can understand what was and was not tested.

**Evidence limitation:** This is a synthesis of project requirements, not a result validated against a completed experiment. Issue #8 identifies an original skill-loading pilot, but the repository's [source index](../research/pilot-001-sources.md#verification-status) says its archive and contents were not freshly downloaded or verified. Do not treat its reported measurements or findings as verified evidence for this specification.

### What belongs to conducting experiments versus the experimental behavior under investigation?

**Proposed boundary:** The harness conducts research: it should support declaring a question and conditions, preparing and isolating a subject, coordinating trials, capturing observable evidence, evaluating against declared criteria, and presenting findings and limitations. The strategy, instructions, or agent behavior being compared is the treatment under investigation. Keep that behavior replaceable and separate from the machinery that conducts and evaluates the experiment, so the harness does not favor or silently prescribe a strategy.

The harness should remain independent of the subject application: a subject may be Builder Garage or another application, and should not need to incorporate ThingAmaJig to be studied. Use of a shared subject, its data, or its environment still requires appropriate authorization and isolation; the harness's isolation principle alone does not establish a security boundary.

The shared engine/CLI/Streamlit direction is agreed; the described capabilities and components remain conceptual or proposed, not accepted modules or implementation requirements. Issues #3–#7 separately investigate lifecycle, contracts, adapters and instrumentation, evaluation, and interfaces. Their existence does not decide their designs or expand this issue's authorization.

### How will scope decisions remain tied to real research requirements?

**Proposed scope test:** Tie each requested capability to a research question, an observable need in an actual or explicitly planned experiment, and the evidence needed to assess it. State why a simpler approach is insufficient, what limitations remain, and what finding would justify added complexity. Prefer a manual or lightweight approach when it can answer the question. Backlog inclusion is not implementation approval or a roadmap commitment; Issue #9 owns MVP scope and readiness decisions. This record does not select an MVP.

### How should success be assessed independently of whether a hypothesis is supported?

**Proposed project-level success criteria:** A research effort is useful when its question and method are understandable, evidence and provenance are sufficient to assess the result, limitations and unavailable evidence are explicit, and the report permits a reader to judge whether the claim follows from the evidence. Reproducibility means preserving enough information to repeat and assess the procedure; identical outputs are not promised for nondeterministic systems. A result may support, contradict, or fail to resolve a hypothesis and still be useful. Success is not defined by confirming a preferred strategy or producing a positive result.

**Pending operationalization:** No quality thresholds, minimum sample sizes, universal evidentiary checklist, or project-level success metric has been validated. Issue #6 investigates evaluation and reproducibility; Issue #8 investigates the reference pilot; Issue #9 derives a proposed MVP from evidence. Those decisions should be made in coordination with those issues rather than pre-empted here.

## Options and tradeoffs

| Question | Lean option | More prescriptive alternative | Tradeoff / present position |
| --- | --- | --- | --- |
| Minimum evidence | Per-experiment plan with explicit gaps, provenance, and limitations | Fixed mandatory metric list and schema for all experiments | A fixed contract could improve comparability but risks recording irrelevant data and hiding research-specific gaps. Prefer a clear minimum report over universal metrics; exact contracts belong to Issue #4. |
| Reproducibility | Preserve procedure, inputs, conditions, versions, and available artifacts; describe output nondeterminism | Require identical outputs or a common statistical threshold | Exact output equality may be impossible for agentic systems and is not established as necessary. Issue #6 must evaluate applicable guarantees. |
| Experiment infrastructure | Begin with the smallest method capable of answering the research question, including manual steps where appropriate | Build a general-purpose runner, adapters, evaluator, and evidence system up front | Broader infrastructure may support later studies but is not justified without concrete needs. Issues #3–#7 investigate these concerns; Issue #9 gates implementation scope. |
| Success | Judge method clarity, evidence quality, traceability, limitations, and honest interpretation | Judge success by a favored hypothesis, strategy, or single outcome | Outcome-based project success would conflict with neutrality and falsifiability. Retain contradictory and inconclusive results as potentially useful. |

## Recommendations

1. Retain the identity, purpose, initial domains, twelve principles, and shared Python/CLI/Streamlit direction as documented.
2. Use the proposed minimum evidence and outcome-independent success criteria above as questions for maintainer review, not accepted contracts.
3. Keep the harness separate from treatments and subject applications; treat Builder Garage as a beneficiary only, not a dependency.
4. Require scope proposals to trace to a real research need, explain why a simpler approach is inadequate, and state evidence by which the added capability could be assessed.
5. Defer operational contracts, lifecycle and adapter behavior, quality thresholds, sample sizes, MVP, and implementation readiness to their governing issues.

These recommendations authorize no implementation. They are subject to recorded maintainer decisions.

## Deliverables and acceptance evidence

| Issue #2 deliverable / acceptance criterion | Evidence in this record | Status / limitation |
| --- | --- | --- |
| Reviewable purpose and scope specification | Context, principles, findings, and boundary recommendations above | Proposed; maintainer review pending |
| Decision record separating direction, findings, proposals, and unresolved questions | Context and confirmed direction; documentary findings; recommendations; approval table and unresolved questions | Separated below; no approval inferred |
| Name identity, objectives, initial domains, all twelve principles, functional boundaries, and success criteria | Context and principles; discovery findings on boundaries and success | Present; proposed success criteria need maintainer operationalization |
| Preserve strategy neutrality and falsifiable hypotheses | Principles and success finding; positive, negative, contradictory, and inconclusive outcomes remain useful | Addressed as proposed criteria, consistent with documented direction |
| Identify Python, CLI, and Streamlit as agreed direction and other technology choices as proposals | Context above; [README technology direction](../../README.md#technology-direction) | Python/CLI/Streamlit are agreed direction; options such as argparse, Pydantic, YAML, JSON/JSONL, storage, adapters, and test frameworks remain proposals |
| State Builder Garage is neither a runtime nor architectural dependency | Context above; [README](../../README.md#purpose-and-research-objectives) | Addressed |
| Discovery findings and maintainer decisions recorded durably | This record links Issue #2 and related issues; Issue #2 was checked for comments on 2026-12-04 and had none | Findings recorded here; no Issue #2 maintainer decision/acceptance recorded |

**Checks performed:** Reviewed repository `README.md`, `CONTRIBUTING.md`, `GOVERNANCE.md`, the discovery convention and template, the pilot source index, and the linked issues #1–#10; checked Issue #2 comments and current PR #14 state on 2026-12-04. This is a documentation review only.

**Not performed:** No code, experiment, pilot archive download, checksum verification, replay, or external evidence validation. No automated Markdown or link checker is configured in the repository.

## Decisions requiring maintainer approval

| Decision | Recommendation | Alternatives / rationale | Status / decision link |
| --- | --- | --- | --- |
| Accept proposed minimum evidence/report elements | Adopt as a flexible baseline and refine against Issue #8's verified evidence and Issue #6's methodology | A fixed metrics/schema contract could improve uniformity but may be premature or misleading | Pending on [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2) |
| Operational definition of useful experiment and project success | Assess method clarity, evidence/provenance, limits, and defensibility independently of whether the hypothesis is supported | Set outcome, quality, or statistical thresholds only when justified by a specific research design | Pending on [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2), coordinated with Issues #6 and #8 |
| Initial functional boundary | Keep strategy behavior replaceable and separate; derive functional capabilities from the first accepted reference experiment | Implement broad general-purpose infrastructure only if research evidence justifies it | Pending; Issue #9 owns MVP and readiness decisions |
| Accept this specification | Record explicit maintainer disposition on the governing issue; update status only after acceptance | PR existence or agent recommendation is not acceptance | Pending on [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2) |

## Unresolved questions and next steps

- Verify and assess the original pilot evidence under Issue #8 before drawing specific requirements or claiming pilot findings.
- Coordinate minimum evidence and success definitions with evaluation, data-contract, lifecycle, instrumentation, interface, and MVP discoveries in Issues #3–#9.
- Decide the initial functional boundary and operational success criteria explicitly; this record proposes principles, not thresholds.
- Keep detailed schemas, measurements, trial counts, implementation scope, and technology selections with their governing issues.
- Issue #2 has no recorded maintainer comment/decision as of the check above. Do not describe this proposal as accepted or close the issue on the strength of this record or PR #14 alone.

## Sources and provenance

- ThingAmaJig [README](../../README.md), current repository revision; purpose, domains, principles, architecture, technology status, evidence practices, boundaries, and discovery status.
- [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2), created 2026-12-03; governing requirements, exclusions, and acceptance criteria. No comments were present when checked 2026-12-04.
- [Issue #1](https://github.com/bdonaldharris/ThingAmaJig/issues/1), checked 2026-12-04; standing backlog and explicit statement that backlog inclusion grants no implementation approval or roadmap commitment.
- [Issues #3–#10](https://github.com/bdonaldharris/ThingAmaJig/issues/3)–[10](https://github.com/bdonaldharris/ThingAmaJig/issues/10), checked 2026-12-04; related discovery ownership, proposals, and unresolved decisions. Issue #9 records the bootstrap/adoption sequence; Issue #10 records governance and a maintainer decision on a single-main branching model, which does not decide this specification's research scope.
- [Pilot source index](../research/pilot-001-sources.md), current repository revision; distinguishes reported historical claims from evidence freshly verified for this project. The original archive and results remain unverified here.
- [Discovery record convention](README.md) and [template](TEMPLATE.md), current repository revision; naming, provenance, decision-status, and acceptance-evidence requirements.
- No independent external research or experimental measurements were used to validate the recommendations in this record.
