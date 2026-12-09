# ThingAmaJig Governance

ThingAmaJig is a public NotableBIT Labs Experimental Agentic Engineering Harness. It is **maintainer-led and community-contributed**.

**Provisional:** this document sets an initial participation and authority baseline. The [single-main branching decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496) and the [post-adoption engineering governance decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294) are approved. The earlier [bootstrap review and acceptance procedure](https://github.com/bdonaldharris/ThingAmaJig/issues/22#issuecomment-7451799811) is kept below as history. Detailed long-term governance, release policy and branch protection remain deferred.

## Authority and participation

The founder, B Donald Harris ([@bdonaldharris](https://github.com/bdonaldharris)), is the initial lead maintainer. The lead maintainer holds final authority over project direction, scope, standards, governance, maintainer appointments, and unresolved project decisions.

Maintainers triage issues, participate in reviews, and decide which shared changes the project accepts. The initial maintainer is B Donald Harris. Anyone contributing questions, experiments, findings, discussion, documentation, code, or review is a contributor; no prior standing is required.

Contributors may independently explore hypotheses and report findings without prior maintainer authorization. That freedom does not grant authority to merge shared changes, modify another project, or use a shared subject environment without permission.

## Decision-making

Keep decisions and reasoning on the relevant public issue or pull request, except private conduct and security matters. Distinguish agreed direction, proposals, evidence, interpretation, and unresolved questions.

Maintainers seek agreement; the lead maintainer resolves disagreement. Backlog inclusion is neither implementation approval nor a roadmap commitment. Specifications and architecture evolve from research requirements.

The project remains neutral toward experimental strategies. Project acceptance concerns the rigor and relevance of a contribution, not whether its results support a preferred hypothesis. Contradictory, negative, and inconclusive findings are welcome.

## Engineering and research authority

Under the [post-adoption engineering governance decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294), Builder Garage governs how ThingAmaJig is engineered, and ThingAmaJig governs what it researches. Builder Garage replaces the temporary bootstrap engineering procedure. It does not run alongside it as a second engineering workflow.

**Builder Garage governs:**
- engineering discovery;
- issue authoring;
- implementation readiness;
- implementation;
- independent engineering review;
- pull request integration;
- engineering acceptance and evidence records.

Its project configuration is `.garage/config.yaml`, which changes only through a reviewed issue and pull request.

**ThingAmaJig keeps authority over:**
- project direction and governance;
- research questions and priorities;
- research methodology and integrity;
- experimental authorization;
- research-specific review and acceptance;
- interpretation and publication of research findings.

Builder Garage is an engineering framework, not a runtime or architectural dependency of ThingAmaJig. Independent research contributors do not need to install or use it.

## Review and acceptance

Substantive changes to the shared project are issue-driven and subject to appropriate independent review and maintainer acceptance. Review depth is proportional to scope, risk, and uncertainty.

| Responsibility | Governed by | Purpose |
| --- | --- | --- |
| Independent engineering review | Builder Garage workflows | Check correctness, requirements, regressions, and maintainability of substantive engineering changes |
| Research review | ThingAmaJig maintainers | Check methodology, controls, reproducibility, evidence, and support for conclusions |
| Maintainer acceptance | The lead maintainer, recorded as Builder Garage's engineering workflows define | Decide whether the project accepts the identified change before merge |

Some changes require both engineering and research review. Independent review and maintainer acceptance are distinct. Neither replaces the other.

The implementer cannot perform the independent engineering review of their own work. Agent implementation and review use separate invocations and execution contexts. Corrections affecting reviewed material require re-review. Record review scope, revision, evidence, findings, and disposition on the governing issue or linked pull request.

Maintainer acceptance is an explicit human decision about the identified revision. Agents may assist with work and record authorized decisions but cannot infer or grant acceptance. Where GitHub prevents a sole maintainer from approving their own pull request, project acceptance must still be explicit and separate from independent review, and is recorded in the form Builder Garage's engineering workflows define. That record does not substitute for GitHub-required approving reviews.

## Bootstrap review and acceptance procedure

**Historical; superseded for engineering changes.** Under the [post-adoption engineering governance decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294), Builder Garage's engineering workflows replace this procedure. It is kept as the record of how bootstrap changes, including the initial scaffold and the Builder Garage adoption checkpoint, were reviewed and accepted. Records accepted under it remain valid as recorded.

The [maintainer-approved](https://github.com/bdonaldharris/ThingAmaJig/issues/22#issuecomment-7451799811) lightweight procedure applies prospectively to bootstrap changes, including the separately authorized initial scaffold. It does not adopt Builder Garage's full lifecycle or establish release policy. Approval of the procedure does not accept any particular change or authorize its merge.

1. Work from an explicitly authorized issue with defined scope and verifiable acceptance criteria.
2. Submit a focused issue-branch pull request to `main` that links the issue and summarizes decisions, changes, checks and results, limitations, and material AI assistance.
3. Obtain independent engineering review of the exact full commit SHA in a separate context. Record the review scope, reviewer, evidence, findings and dispositions. Add distinct research review when methodology or research claims change.
4. Correct blocking findings and re-review affected changes at the updated revision.
5. After review and applicable checks, a human maintainer records acceptance on the pull request before merge: `Accepted for merge: <full commit SHA>; review: <link>; limitations: <summary or none>`. Acceptance applies only to that revision; changes require re-review of affected material and acceptance of the resulting revision.
6. Satisfy GitHub-required approvals and other applicable requirements. The acceptance record does not bypass either; if they cannot be satisfied, stop and seek an authorized resolution.

For a sole-maintainer contribution, the independent engineering review must still come from someone other than the implementer. The maintainer records acceptance separately using the same revision-specific format; this record does not replace any GitHub-required approval. Scaffold acceptance and Builder Garage adoption were separate gates; the adoption checkpoint is recorded under [Issue #33](https://github.com/bdonaldharris/ThingAmaJig/issues/33).

## Proportional participation

Independent experimentation and reporting do not require advance maintainer authorization. Small corrections that change no meaning may use a pull request without a separate issue, through Builder Garage's small-correction path. Substantive shared changes require an issue and applicable review before acceptance.

[CONTRIBUTING.md](CONTRIBUTING.md) describes the contribution procedure. Engineering review roles, thresholds and records follow Builder Garage's workflows and `.garage/config.yaml`. Research review thresholds and timing, experimental code integration and other detailed long-term governance remain deferred.

## Branching and releases

`main` is the only permanent integration branch. Work on open issues uses issue-specific branches and pull requests targeting `main`; no permanent `staging` branch is required. This decision does not establish a release process, release automation, or branch protection policy. Builder Garage, adopted as a separately authorized engineering checkpoint after scaffold acceptance ([Issue #33](https://github.com/bdonaldharris/ThingAmaJig/issues/33)), governs engineering workflows, as [Engineering and research authority](#engineering-and-research-authority) describes; it is not a runtime dependency.

## Conduct, security, and licensing

Maintainers enforce [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and handle responsible security disclosure under [SECURITY.md](SECURITY.md).

ThingAmaJig uses the [MIT License](LICENSE). Contributions for inclusion use the same terms with attribution and third-party rights preserved.

## Updating governance

Propose substantive governance changes through an issue and a focused pull request. Record alternatives, rationale, and applicable review. Changes require lead maintainer acceptance. Resolving foundational governance discovery includes updating this document and CONTRIBUTING.md together.

