# Discovery: Issue #10 — Define Research Contribution and Governance Standards

- Governing issue: [Issue #10: Define Research Contribution and Governance Standards](https://github.com/bdonaldharris/ThingAmaJig/issues/10)
- Status: Proposed for independent review and maintainer decision; this record is not acceptance of its recommendations.
- Related work: [Issue #1: Research Backlog](https://github.com/bdonaldharris/ThingAmaJig/issues/1); [Issue #2: Project Purpose, Scope and Design Principles](https://github.com/bdonaldharris/ThingAmaJig/issues/2) and its [record](issue-002-purpose-scope-principles.md); [Issue #8: Chirp's Initial Research Pilot](https://github.com/bdonaldharris/ThingAmaJig/issues/8) and its [record](issue-008-chirp-skill-loading-pilot.md); [Issue #9: MVP Scope and Implementation Roadmap](https://github.com/bdonaldharris/ThingAmaJig/issues/9).
- Scope and exclusions: Discovery of participation, review, acceptance, branching, release and bootstrap governance. No application or experimental code, Builder Garage installation, full workflow import, branch protection changes, or release automation is authorized here.

## Context and confirmed direction

The [README](../../README.md#contributing), provisional [CONTRIBUTING.md](../../CONTRIBUTING.md), and provisional [GOVERNANCE.md](../../GOVERNANCE.md) welcome independent exploration and reporting without prior maintainer authorization. Substantive shared changes are issue-driven and require independent engineering review as appropriate and explicit maintainer acceptance. Engineering review examines correctness, requirements, regressions and maintainability; research review examines methodology, controls, reproducibility, evidence and supported conclusions. Neither replaces the other. Negative, contradictory, alternative and inconclusive findings are welcome.

The maintainer [decided](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496) that `main` is the sole permanent integration branch: work on open issues uses issue-specific branches and PRs to `main`, with applicable review and explicit maintainer acceptance. No permanent `staging` branch is required. This also confirms the initial bootstrap PR target, not a detailed release policy, branch protection policy, or review procedure. [PR #20](https://github.com/bdonaldharris/ThingAmaJig/pull/20) targets `main`; the decision does not itself approve or merge any PR.

[Issue #10](https://github.com/bdonaldharris/ThingAmaJig/issues/10) directs Copilot-led discovery, followed only by separately authorized minimal scaffolding. The scaffold needs independent engineering review and maintainer acceptance before a separately authorized `garage init`. Thereafter Builder Garage is intended to govern functional harness engineering, not become a runtime or architectural dependency; importing its full governance or release workflow is not authorized. Research review remains distinct. [Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9) owns MVP scope and readiness.

**Documentation conflict:** CONTRIBUTING.md and GOVERNANCE.md still describe the branching model as unresolved, and the README says no final branching/release workflow has been determined. The recorded single-main decision supersedes those statements about the integration branch, but not their unresolved release-policy caveats. Reconcile the documents after the remaining relevant maintainer decisions, without claiming that the whole governance proposal has been accepted.

## Discovery questions and findings

### Contribution and review matrix

The following is a **proposed proportional classification**, not an accepted policy. The provisional documents and Issue #10 establish the participation and substantive-engineering boundaries above; exact thresholds, research-review timing and records remain decisions.

| Contribution | Issue / route | Proposed review before shared acceptance | Evidence and boundaries |
| --- | --- | --- | --- |
| Independent question, exploration or report, including negative or alternative results | Discuss or submit a report without prior authorization; an issue is a convenient route, not a condition for exploring or reporting | Research review when the project is asked to accept or endorse methodology or conclusions; no engineering review merely for reporting | Identify question, method, controls, conditions, provenance, results and limitations as available; mark gaps. A submitted report need not be endorsed or integrated. |
| Typo, formatting or other correction that changes no meaning | Direct focused PR; no separate issue needed | Maintainer checks and acceptance, scaled to risk; independent engineering review is not automatically needed | Explain the correction. Escalate if it changes meaning, behavior, evidence or methodology. |
| Substantive shared engineering change, including scaffold | Governing issue and focused PR | Independent engineering review and explicit maintainer approval before merge; research review also if research methodology or claims change | Link requirements and decisions, changed revision, checks, review findings and their resolution. |
| Research methodology, evidence interpretation or project-endorsed findings without implementation changes | Focused issue or PR appropriate to the submission | Research review; engineering review only when shared implementation also changes | Inspect controls, reproducibility, provenance, missing evidence and whether conclusions follow; disagreement with a hypothesis is not itself a defect. |
| Experimental treatment or strategy proposed for shared integration | Governing issue and focused PR, separate from independent exploration | Independent engineering and research reviews, then explicit maintainer acceptance | Assess implementation and safety boundaries separately from experimental design; inclusion is not proof the treatment works or a preferred theory. |
| Mixed submission | Use the applicable routes above | Both reviews where both implementation and methodology or claims change | Keep review findings and dispositions distinct; split a PR when doing so makes review clearer. |

Research review should assess the adequacy of the actual evidence, not require a fixed metrics list or positive outcome. A report can be useful with missing data if limitations are explicit. Sharing information publicly remains subject to rights, subject-environment authorization, privacy and [responsible security disclosure](../../SECURITY.md); use the private channel for vulnerabilities rather than publishing sensitive details.

### Integrating experimental code without prescribing a theory

**Proposal:** Keep the machinery that conducts and evaluates experiments distinct from replaceable treatments. A proposed treatment should identify its research question, subject authorization, baseline, comparison or control where relevant, conditions, intended measurements, reproducibility information and limitations. Review actual implementation and isolation risks independently of claims about outcomes. Preserve original evidence and attribution; label observations, assertions, estimates, proxies and inferences rather than presenting them interchangeably. Acceptance into the repository is permission to maintain that contribution, not endorsement of its hypothesis. Do not prescribe an evaluated strategy as the harness default merely because it was submitted. Actual interfaces, storage and integration mechanisms remain with their governing issues.

### Independence, AI assistance and acceptance

The provisional governance requires independent engineering review by someone other than the implementer; agent implementation and review use separate invocations and execution contexts. Self-checks and automated checks do not substitute. **Proposal:** record in the PR or linked issue the implementer and reviewer identities or roles, material AI tools and roles, separate agent invocations/contexts where applicable, reviewed commit, review scope, checks and evidence, findings, dispositions, and affected re-review. Avoid publishing sensitive prompts or artifacts. Record research review separately; its independence threshold and timing remain pending. A separate agent invocation demonstrates a separate context, not necessarily an independent human judgment; the maintainer must assess the adequacy of the reviewer and conflicts. Agents cannot accept their own work or grant maintainer approval.

For a sole maintainer who authored a PR, **proposed acceptance record:** after independent review and resolution of blocking findings, the maintainer posts an explicit human acceptance on the PR identifying the reviewed commit, linked review and outstanding limitations, then merges only if applicable repository requirements are satisfied. If subsequent changes affect the reviewed material, obtain independent re-review and record acceptance of the resulting revision. A comment is not a substitute for any GitHub-required approving review; where those requirements cannot be met, stop and obtain an authorized resolution rather than bypassing them. This is a proposed record, not a decision that a particular reviewer or platform setting suffices.

### Lightweight bootstrap and transition checkpoint

The following procedure applies to a **separately authorized** scaffold, not this discovery record:

1. Link the governing issue, its accepted scope and any prerequisite decisions; obtain separate authorization for minimal project structure, dependency management, CLI/UI shell, baseline tests and CI. Do not add functional experiment infrastructure or infer authorization from a backlog item.
2. Open a focused issue-branch PR targeting `main`; identify the change, requirements, decisions, checks and results, limitations, and material AI assistance. Explain any unperformed checks. Keep implementation and review roles separate.
3. Obtain independent engineering review in a separate execution context covering requirements, correctness, regressions and maintainability. Record the reviewed revision, evidence, findings and resolutions; re-review affected changes. Request research review only if the contribution also changes methodology or claims.
4. Obtain explicit human maintainer acceptance of the identified revision before merge, after review and applicable checks. Neither an agent recommendation nor PR merge alone establishes acceptance of an unresolved policy.
5. **Transition gate:** after scaffold review and acceptance, request a separate maintainer authorization for Builder Garage adoption and `garage init`. Do not run it during discovery or scaffolding. Record the adoption decision and its scope; it does not automatically approve a full governance import, experimental infrastructure, or research. Functional engineering and controlled research require their respective readiness decisions under Issue #9.

This sequence is grounded in Issue #10 and Issue #9; the exact record fields and review allocation above are recommendations. No independent review, scaffold acceptance, adoption authorization or implementation readiness is claimed by this record.

## Options and tradeoffs

| Decision area | Alternatives | Assessment / status |
| --- | --- | --- |
| Integration branches | Issue branches to `main`; permanent `staging` followed by `main` | Staging offers an additional integration checkpoint but adds coordination and can delay small contributions. Single-main uses focused PRs and proportional review with less overhead. The maintainer chose single-main; staging is not required. |
| Release process | Manually designate reviewed commits on `main` when a release is justified; use a staging/release branch or automated release process | A manual approach is simpler initially; dedicated branches or automation may help later with supported releases and hotfixes but add maintenance. No software release exists; release cadence, versioning, support, hotfixes and automation remain undecided. A branch decision is not a release policy. |
| Review threshold | Classify by actual impact and risk; require the same full review for every change | Proportional review reduces ceremony for corrections and independent reports while preserving independent engineering review for substantive changes. Uniform review is easier to state but can burden low-risk participation. Exact thresholds remain pending. |
| Research submission | Accept reports with transparent gaps for review; mandate a fixed exhaustive evidence checklist before submission | Transparent gaps allow useful inconclusive findings; rigid prerequisites may exclude independent work. Research review can request more evidence before endorsement without forbidding submission. Exact endorsement criteria remain pending. |
| Acceptance record | Explicit revision-specific maintainer comment plus linked independent review; platform approval only | A comment makes the human decision visible when self-approval is unavailable, but does not satisfy mandatory platform approvals. Both review and acceptance must remain independently identifiable; exact format remains pending. |
| Builder Garage relationship | Separately authorized adoption after scaffold acceptance; import full workflow during bootstrap | The checkpoint preserves independent scaffold assessment and keeps the harness neutral and lightweight. Full import is excluded; future engineering governance does not imply a runtime dependency or automatically establish release policy. |

## Recommendations

1. Use the matrix and evidence expectations as the basis for independent review and maintainer decisions; retain open participation and proportionality.
2. Preserve distinct engineering, research and acceptance responsibilities; record reviewed revisions, AI roles, findings and dispositions without treating automation or a separate agent context as human acceptance.
3. Apply the confirmed single-main model, and defer release and branch-protection policy. Reconcile the provisional documents only after relevant decisions are recorded.
4. Use the proposed bootstrap procedure and explicit transition checkpoint in coordination with Issue #9; do not install Builder Garage or implement the scaffold under Issue #10.
5. Keep treatments replaceable, evidence transparent and subject environments authorized; leave integration design to subsequent authorized work.

## Deliverables and acceptance evidence

| Issue #10 deliverable or criterion | Evidence and status |
| --- | --- |
| Reviewed contribution/governance proposal and matrix | Matrix, findings and options above provide a reviewable proposal. Independent review and maintainer acceptance are **not yet recorded**. |
| Decision record: branching, release, acceptance, participation | Confirmed single-main decision and pending decisions below; release and acceptance format remain open. |
| Update CONTRIBUTING.md and GOVERNANCE.md when accepted | Not performed: this proposal and detailed procedures have not been accepted. The documented branch conflict requires later reconciliation. |
| Independent exploration and reporting without prior authorization | Confirmed baseline and matrix; no pre-submission issue or permission is imposed. Subject access and inclusion are separate. |
| Substantive shared engineering requires issue, independent review and maintainer approval before merge | Confirmed baseline, matrix and bootstrap steps; no actual review or approval is claimed. |
| Engineering and research review cover specified concerns | Context, matrix and bootstrap steps distinguish correctness, requirements, regressions and maintainability from methodology, controls, reproducibility, evidence and supported conclusions. |
| Welcome negative, contradictory, alternative and inconclusive findings | Context and matrix explicitly include them, without conditioning acceptance on a preferred result. |
| Proportionality and separated implementation/review | Matrix and independence section; exact thresholds and research-review independence remain pending. |
| Evaluate branching/release alternatives; retain responsible security disclosure | Options compare single-main and staging as well as manual and more elaborate releases; [SECURITY.md](../../SECURITY.md) remains the private disclosure route. Detailed release policy is pending. |
| Update documentation only after recorded maintainer decisions | This record labels recommendations as proposed; no provisional policy document has been amended. |
| Bootstrap PR/review/evidence/acceptance and Builder Garage transition | Bootstrap section proposes procedure and explicit post-acceptance authorization gate; actual review, acceptance and adoption remain future actions. |
| Distinguish research participation and engineering governance | Context, matrix and transition section; Builder Garage is not a research-review substitute or runtime dependency. |
| Record maintainer-confirmed bootstrap PR target | `main`, per the linked Issue #10 maintainer decision; the current discovery PR's base is also `main`. |

**Checks performed:** Reviewed the governing issue and maintainer comment, current repository governance and discovery conventions, and related Issue #1, #2, #8 and #9 context. This is documentary analysis, not a validated operational process or independent review.

**Not performed:** No code or experiment, pilot rerun, Builder Garage installation, branch protection or release changes. No automated Markdown or link checker is configured in this repository.

## Decisions requiring maintainer approval

| Decision | Recommendation / alternatives | Status / decision link |
| --- | --- | --- |
| Integration branch and bootstrap PR target | Issue-specific branches and PRs to `main`; no permanent staging | **Decided:** [Issue #10 maintainer comment](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496). |
| Participation and review classification, timing and records | Adopt the proportional matrix; request research review for endorsement, not as permission to report | Pending on [Issue #10](https://github.com/bdonaldharris/ThingAmaJig/issues/10). |
| Independent review, AI boundaries and sole-maintainer acceptance record | Record separate roles, contexts and reviewed revision; explicit human acceptance after independent review; respect platform requirements | Pending on Issue #10; no agent may grant acceptance. |
| Bootstrap procedure and transition evidence | Use the steps and separate authorization gate above, coordinated with Issue #9 | Direction confirmed in [Issue #10](https://github.com/bdonaldharris/ThingAmaJig/issues/10); detailed procedure proposed. |
| Release and branch protection | Defer; compare manual releases with later release branches or automation when justified | Pending; single-main decision does not settle these. |
| Accept proposal and update provisional documents | Independently review and record maintainer disposition, then reconcile CONTRIBUTING.md and GOVERNANCE.md | Pending on Issue #10; PR merge or issue closure alone is not acceptance. |

## Unresolved questions and next steps

- Obtain independent review of the proposal and explicit maintainer dispositions, including what qualifies as substantive, who can perform research review and when, and how AI-assisted independence is assessed.
- Resolve exact review, re-review and sole-maintainer acceptance records and any applicable GitHub approval requirements without bypassing them.
- Decide release, support and security-release procedures when there is a supported release; keep responsible disclosure private in the meantime.
- Coordinate scaffold scope and readiness with Issue #9; document the separate adoption authorization before any Builder Garage initialization.
- After relevant decisions, reconcile the branch conflict and update the provisional contribution and governance documents together. Do not infer acceptance from the existence or merge of this discovery PR.

## Sources and provenance

- [Issue #10](https://github.com/bdonaldharris/ThingAmaJig/issues/10), including bootstrap direction and [single-main decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496); checked 2026-12-05.
- [Issue #1](https://github.com/bdonaldharris/ThingAmaJig/issues/1), [Issue #2](https://github.com/bdonaldharris/ThingAmaJig/issues/2), [Issue #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8), and [Issue #9](https://github.com/bdonaldharris/ThingAmaJig/issues/9); related scope and sequencing, checked 2026-12-05. Closure of related issues does not itself establish acceptance of their proposals.
- Repository [README](../../README.md), [CONTRIBUTING.md](../../CONTRIBUTING.md), [GOVERNANCE.md](../../GOVERNANCE.md), [SECURITY.md](../../SECURITY.md), [discovery convention](README.md) and [template](TEMPLATE.md), current repository revision.
- No external empirical evaluation or new research measurements were used to validate these recommendations.
