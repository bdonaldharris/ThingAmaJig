# Contributing to ThingAmaJig

ThingAmaJig is a public NotableBIT Labs research project, maintainer-led and community-contributed.

**Provisional:** these contribution procedures remain subject to [Define Research Contribution and Governance Standards (#10)](https://github.com/bdonaldharris/ThingAmaJig/issues/10). The branching and release strategy is unresolved.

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

1. Start from or link an issue with purpose, scope, verifiable acceptance criteria, and relevant decisions. Discuss uncertain scope with maintainers before investing in shared implementation.
2. Investigate unresolved questions and record findings on the originating issue or link a durable accessible artifact from it. Distinguish proposals from accepted decisions.
3. Submit a focused pull request linking the issue, change, validation evidence, limitations, and applicable review records. Coordinate the target branch with a maintainer while branching policy is unresolved.
4. Obtain review proportional to the change. Substantive engineering changes require review independent of their implementation. Record the reviewed revision, findings, and disposition on the issue or linked pull request.
5. Correct blocking findings and obtain independent re-review of affected changes.
6. Obtain explicit maintainer acceptance before merge and satisfy any applicable repository checks. Independent review does not authorize merge.

No Builder Garage installation, commands, skills, vendor integration, or runtime is required to contribute.

## Two kinds of review

| Review | Focus |
| --- | --- |
| Engineering review | Implementation correctness, requirements, regressions, and maintainability |
| Research review | Methodology, experimental controls, reproducibility, evidence, and whether conclusions follow from results |

Some contributions need both. A correct implementation does not establish a valid research conclusion, and an interesting finding does not establish implementation correctness.

The implementer does not perform their own independent engineering review. When agents are involved, implementation and independent review use separate invocations in separate execution contexts. Human contributors obtain review from someone other than the implementer. Automated checks and self-checks support verification but do not establish independence.

## Proportional process

Minor corrections that change no meaning, such as typos or formatting, may be proposed directly as a pull request without a separate issue. Maintainer acceptance still applies. Maintainers may request a governing issue or deeper review when a change affects behavior, standards, methodology, evidence, or conclusions.

Independent research reporting does not require the engineering integration lifecycle unless it also changes the shared implementation. Exact review thresholds, timing, and acceptance records will be resolved through governance discovery.

## AI-assisted contributions

AI assistance is welcome. Identify material AI involvement, including the tool or agent's role in implementation, review, evaluation, or evidence generation. Contributors remain responsible for the submission, its provenance, and its claims. Agent assertions must not be presented as direct measurements, and agents cannot grant maintainer acceptance.

## Decisions and open policy

[GOVERNANCE.md](GOVERNANCE.md) defines current authority. Maintainers accept shared changes; research disagreement is not by itself a reason to suppress valid findings. Decisions and reasons should remain with the relevant issue or pull request.

Whether to adopt Builder Garage's staging-to-main workflow or a simpler alternative remains open. This document establishes no release automation or branch protection settings.

