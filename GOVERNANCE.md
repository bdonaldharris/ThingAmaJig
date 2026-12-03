# ThingAmaJig Governance

ThingAmaJig is a public NotableBIT Labs Experimental Agentic Engineering Harness. It is **maintainer-led and community-contributed**.

**Provisional:** this document sets an initial participation and authority baseline. Detailed procedures remain subject to [Define Research Contribution and Governance Standards (#10)](https://github.com/bdonaldharris/ThingAmaJig/issues/10). No final branching or release strategy has been adopted.

## Authority and participation

The founder, B Donald Harris ([@bdonaldharris](https://github.com/bdonaldharris)), is the initial lead maintainer. The lead maintainer holds final authority over project direction, scope, standards, governance, maintainer appointments, and unresolved project decisions.

Maintainers triage issues, participate in reviews, and decide which shared changes the project accepts. The initial maintainer is B Donald Harris. Anyone contributing questions, experiments, findings, discussion, documentation, code, or review is a contributor; no prior standing is required.

Contributors may independently explore hypotheses and report findings without prior maintainer authorization. That freedom does not grant authority to merge shared changes, modify another project, or use a shared subject environment without permission.

## Decision-making

Keep decisions and reasoning on the relevant public issue or pull request, except private conduct and security matters. Distinguish agreed direction, proposals, evidence, interpretation, and unresolved questions.

Maintainers seek agreement; the lead maintainer resolves disagreement. Backlog inclusion is neither implementation approval nor a roadmap commitment. Specifications and architecture evolve from research requirements.

The project remains neutral toward experimental strategies. Project acceptance concerns the rigor and relevance of a contribution, not whether its results support a preferred hypothesis. Contradictory, negative, and inconclusive findings are welcome.

## Review and acceptance

Substantive changes to the shared project are issue-driven and subject to appropriate independent review and maintainer acceptance. Review depth is proportional to scope, risk, and uncertainty.

| Responsibility | Purpose |
| --- | --- |
| Independent engineering review | Check correctness, requirements, regressions, and maintainability of substantive engineering changes |
| Research review | Check methodology, controls, reproducibility, evidence, and support for conclusions |
| Maintainer acceptance | Decide whether the project accepts the identified change before merge |

Some changes require both engineering and research review. Independent review and maintainer acceptance are distinct. Neither replaces the other.

The implementer cannot perform the independent engineering review of their own work. Agent implementation and review use separate invocations and execution contexts. Corrections affecting reviewed material require re-review. Record review scope, revision, evidence, findings, and disposition on the governing issue or linked pull request.

Maintainer acceptance is an explicit human decision about the identified revision. Agents may assist with work and record authorized decisions but cannot infer or grant acceptance. Where GitHub prevents a sole maintainer from approving their own pull request, project acceptance must still be explicit and separate from independent review. The exact acceptance record is an outstanding governance decision; comments do not substitute for GitHub-required approving reviews.

## Proportional participation

Independent experimentation and reporting do not require advance maintainer authorization. Small corrections that change no meaning may use a pull request without a separate issue. Substantive shared changes require an issue and applicable review before acceptance.

[CONTRIBUTING.md](CONTRIBUTING.md) describes the provisional contribution procedure. Governance discovery will establish contribution categories, review thresholds and timing, experimental code integration, AI-assisted participation, and acceptance records.

## Branching and releases

Whether ThingAmaJig adopts Builder Garage's full staging-to-main release workflow or a simpler alternative is unresolved. The initial documentation bootstrap is explicitly authorized by the founder; it does not establish a general direct-push policy.

Future shared changes use pull requests with a maintainer-confirmed target while policy is unresolved. No release automation or branch protection policy is established by this foundation.

## Conduct, security, and licensing

Maintainers enforce [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and handle responsible security disclosure under [SECURITY.md](SECURITY.md).

ThingAmaJig uses the [MIT License](LICENSE). Contributions for inclusion use the same terms with attribution and third-party rights preserved.

## Updating governance

Propose substantive governance changes through an issue and a focused pull request. Record alternatives, rationale, and applicable review. Changes require lead maintainer acceptance. Resolving foundational governance discovery includes updating this document and CONTRIBUTING.md together.

