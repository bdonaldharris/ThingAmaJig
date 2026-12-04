# Discovery records

Use this directory for reviewable, issue-driven discovery and specification proposals. GitHub issues remain the durable record of maintainer decisions and governing scope.

## Convention

- Specification epic titles use `[EPIC-SPEC] - Issue Title`. Use the GitHub issue number as the sole work identifier (e.g., `Issue #2`), and explicitly distinguish it from `PR #N`. Keep existing issue-based discovery filenames.

- Use one primary record per scoped discovery issue, named `issue-NNN-short-slug.md` (for example, `issue-002-purpose-scope-principles.md`). Keep issue #1 as a standing index rather than a one-time deliverable.
- Start from [TEMPLATE.md](TEMPLATE.md); adapt headings proportionally without omitting required issue deliverables or acceptance evidence. Keep records readable and focused.
- Link the governing issue and related records. Include sources with specific versions, revisions, dates or stable URLs when available; identify unverified, missing or inaccessible material. Prefer primary sources.
- Separate agreed direction, observed findings, reported claims, estimates/proxies, inferences, proposed requirements, and pending decisions. Never invent measurements or claim a proposal is accepted.
- Describe plausible alternatives and tradeoffs, including simpler approaches. Tie recommendations to actual research needs and the issue's scope.
- Map every discovery question and acceptance criterion to findings/evidence or an explicit gap. Note cross-issue conflicts and dependencies for reconciliation.
- Submit a focused PR against the maintainer-confirmed target. Include the record path, scope, checks performed, limitations, and explicit decisions needed. Do not close the governing issue or treat the proposal as accepted solely because a PR exists.
- Keep historical evidence immutable; link original artifacts and use new records for later interpretation. Do not commit sensitive material. See [the pilot source index](../research/pilot-001-sources.md).

Discovery is documentation only unless a governing issue separately authorizes implementation. Maintainer decisions must be recorded on the issue or durably linked; update accepted status only after explicit approval.
