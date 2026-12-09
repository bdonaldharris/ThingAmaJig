# Contributing to ThingAmaJig

ThingAmaJig is a public NotableBIT Labs research project, maintainer-led and community-contributed.

**Provisional:** the participation baseline remains in effect, and the [single-main branching decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496) and the [post-adoption engineering governance decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294) are approved: Builder Garage governs how we engineer, and ThingAmaJig governs what we research. The earlier [bootstrap review and acceptance procedure](https://github.com/bdonaldharris/ThingAmaJig/issues/22#issuecomment-7451799811) is kept below as history. Detailed long-term governance, release policy and branch protection remain deferred.

## Participation

Lower the barrier to participation without lowering the standard of evidence. We welcome:

- Research questions and hypotheses.
- Independent experiments and alternative approaches.
- Contradictory findings, negative results, and inconclusive results.
- Experimental strategies and methodology improvements.
- Documentation improvements and engineering contributions.

You may explore hypotheses independently and report findings without prior maintainer authorization. Prior authorization is not a condition for submitting a research report. Publishing an experiment does not imply project endorsement, integration approval, or permission to change other projects or shared environments.

Follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report security vulnerabilities privately under [SECURITY.md](SECURITY.md). Contributions submitted for inclusion use the project's [MIT License](LICENSE); preserve original attribution and identify third-party material and its licensing.

## Research submissions

Open an issue describing the research question, hypothesis, methodology, treatments, baseline, subject, conditions, and evaluation criteria. Include available measurements and artifacts, provenance, reproduction instructions, findings, and limitations. Mark missing information explicitly.

Separate captured evidence from interpretation. Label estimates, proxy measurements, manual assertions, and inferences. Report contradictory and inconclusive outcomes faithfully. Do not invent missing evidence or treat unverified artifacts as verified. Avoid exposing credentials, personal information, or confidential subject data.

A research report can be useful without adding code to the harness. Experimental code is not automatically suitable for shared integration.

## Substantive shared changes

Substantive shared changes are issue-driven. Start from or link an issue with purpose, scope, verifiable acceptance criteria, and relevant decisions; discuss uncertain scope with maintainers. Record findings and distinguish proposals from accepted decisions. Submit a focused pull request linking the issue, changes, validation evidence, limitations, and applicable review records.

Builder Garage governs how we engineer, and ThingAmaJig governs what we research ([GOVERNANCE.md](GOVERNANCE.md#engineering-and-research-authority)).

- **Builder Garage governs** engineering discovery, issue authoring, implementation readiness, implementation, independent engineering review, pull request integration, and engineering acceptance and evidence records. Its project configuration is `.garage/config.yaml`.
- **ThingAmaJig keeps authority over** project direction and governance, research questions and priorities, research methodology and integrity, experimental authorization, research-specific review and acceptance, and interpretation and publication of research findings.

Review is proportional to scope, risk, and uncertainty. Substantive engineering changes require independent engineering review; correct blocking findings and re-review affected changes. Record the review scope, revision, evidence, findings, and disposition on the issue or linked pull request. Explicit maintainer acceptance and applicable checks are required before merge. Independent review does not authorize merge. Changes to methodology or research claims also need research review, which ThingAmaJig maintainers keep ([GOVERNANCE.md](GOVERNANCE.md#engineering-and-research-authority)). Independent research contributors do not need to install or use Builder Garage.

## Bootstrap pull request procedure

**Historical; superseded for engineering changes.** Under the [post-adoption engineering governance decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294), Builder Garage's engineering workflows replace this procedure. It is kept as the record of how bootstrap changes, including the initial scaffold and the Builder Garage adoption checkpoint, were reviewed and accepted. Records accepted under it remain valid as recorded.

The [maintainer-approved](https://github.com/bdonaldharris/ThingAmaJig/issues/22#issuecomment-7451799811) procedure applies prospectively to bootstrap changes, including the separately authorized initial scaffold. It does not adopt Builder Garage's full lifecycle or establish release policy. Approval of the procedure does not accept any particular change or authorize its merge.

1. Start from an explicitly authorized issue with defined scope, verifiable acceptance criteria, and relevant decisions. Record unresolved questions and distinguish proposals from accepted decisions.
2. Submit a focused issue-branch pull request to `main` linking the issue and summarizing decisions, changes, checks and results, limitations, and material AI assistance.
3. Obtain independent engineering review of the exact full commit SHA in a separate context. Record the review scope, reviewer, evidence, findings and dispositions. Add distinct research review when methodology or research claims change.
4. Correct blocking findings and re-review affected changes at the updated revision.
5. After review and applicable checks, a human maintainer records acceptance on the pull request before merge: `Accepted for merge: <full commit SHA>; review: <link>; limitations: <summary or none>`. Acceptance applies only to that revision; changes require re-review of affected material and acceptance of the resulting revision.
6. Satisfy GitHub-required approvals and other applicable requirements. The acceptance record does not bypass either; if they cannot be satisfied, stop and seek an authorized resolution.

For a sole-maintainer contribution, independent engineering review must still come from someone other than the implementer. The maintainer records acceptance separately using the same revision-specific format; this does not replace any GitHub-required approval. Scaffold acceptance and Builder Garage adoption were separate gates; the adoption checkpoint is recorded under [Issue #33](https://github.com/bdonaldharris/ThingAmaJig/issues/33).

No Builder Garage installation, commands, skills, vendor integration, or runtime is required to contribute.

## Two kinds of review

| Review | Focus |
| --- | --- |
| Engineering review | Implementation correctness, requirements, regressions, and maintainability; follows Builder Garage's independent review workflow |
| Research review | Methodology, experimental controls, reproducibility, evidence, and whether conclusions follow from results; kept by ThingAmaJig maintainers |

Some contributions need both. A correct implementation does not establish a valid research conclusion, and an interesting finding does not establish implementation correctness.

The implementer does not perform their own independent engineering review. When agents are involved, implementation and independent review use separate invocations in separate execution contexts. Human contributors obtain review from someone other than the implementer. Automated checks and self-checks support verification but do not establish independence.

## Proportional process

Minor corrections that change no meaning, such as typos or formatting, may be proposed directly as a pull request without a separate issue, through Builder Garage's small-correction path. Maintainer acceptance still applies. Maintainers may request a governing issue or deeper review when a change affects behavior, standards, methodology, evidence, or conclusions.

Independent research reporting does not require the engineering integration lifecycle unless it also changes the shared implementation. Engineering review follows Builder Garage's workflows and `.garage/config.yaml`. Research review thresholds and timing remain deferred for future governance decisions.

## AI-assisted contributions

AI assistance is welcome. Identify material AI involvement, including the tool or agent's role in implementation, review, evaluation, or evidence generation. Contributors remain responsible for the submission, its provenance, and its claims. Agent assertions must not be presented as direct measurements, and agents cannot grant maintainer acceptance.

## Decisions and open policy

[GOVERNANCE.md](GOVERNANCE.md) defines current authority. Maintainers accept shared changes; research disagreement is not by itself a reason to suppress valid findings. Decisions and reasons should remain with the relevant issue or pull request.

`main` is the only permanent integration branch. Work on open issues uses issue-specific branches and pull requests targeting `main`; no permanent `staging` branch is required. This decision does not establish a release process, release automation, or branch protection settings. Builder Garage, adopted as a separately authorized engineering checkpoint after scaffold acceptance ([Issue #33](https://github.com/bdonaldharris/ThingAmaJig/issues/33)), governs engineering workflows, as [GOVERNANCE.md](GOVERNANCE.md#engineering-and-research-authority) describes; it is not a runtime or architectural dependency.

