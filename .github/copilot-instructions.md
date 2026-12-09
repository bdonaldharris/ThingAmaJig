# ThingAmaJig: repository instructions

ThingAmaJig is a lightweight, MIT-licensed NotableBIT Labs research harness for controlled, measurable, reproducible agentic engineering experiments. Initial domains are skill loading, orchestration and automation. Builder Garage is a research beneficiary, not a runtime or architectural dependency.

## Before working

- Specification epic titles use `[EPIC-SPEC] - Issue Title`; do not introduce sequential SPEC numbers. Refer explicitly to `Issue #N` and `PR #N`, and verify the linked issue title and number before working.

- Read [README.md](../README.md), [CONTRIBUTING.md](../CONTRIBUTING.md), [GOVERNANCE.md](../GOVERNANCE.md), the assigned issue and relevant linked issues, including recorded maintainer decisions.
- Treat the assigned issue as the scope of authorization. Distinguish agreed direction, validated findings, proposals and unresolved decisions. If evidence or authority is missing, document the gap; do not invent it or silently resolve a consequential decision.
- The current direction is one Python research engine shared by a CLI and lightweight Streamlit UI. Other libraries, formats, storage, adapters and execution approaches remain proposals until accepted.
- Keep the harness neutral toward evaluated strategies. Introduce complexity only for a demonstrated research need. Preserve the design principles in the README, including isolation, transparency, falsifiability and reproducibility.

## Discovery work

- The foundational issues authorize discovery and documentation only. Do not implement application code, experiments, strategies, production schemas, dependencies, or release automation as part of them. Non-executable illustrative examples are allowed where the issue requests them.
- Engineering discovery about the existing system follows Builder Garage's engineering discovery workflow. For research and specification discovery, which ThingAmaJig governs, create a focused Markdown record using [the discovery convention](../docs/discovery/README.md) and [template](../docs/discovery/TEMPLATE.md). Address every discovery question and acceptance criterion; explicitly record missing evidence and unresolved decisions.
- Cite inspectable sources, preferably primary documentation, pinned revisions or durable issue/artifact links. Distinguish observed measurements, reported assertions, estimates, proxies and inferences. Do not imply that unavailable evidence was verified.
- Preserve original research artifacts and provenance. Never change Builder Garage or its testbed, their verification history, or protected research subject branches. Do not rerun a historical pilot without separate authorization.
- Keep related specifications consistent; note conflicts and dependencies for reconciliation rather than making unilateral decisions.

## Engineering workflow and review

- Builder Garage governs how we engineer; ThingAmaJig governs what we research. Builder Garage's workflows replaced the bootstrap procedure ([post-adoption decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294)): engineering discovery, issue authoring, implementation readiness, implementation, independent engineering review, pull request integration, and engineering acceptance and evidence records. The bootstrap procedure in GOVERNANCE.md is historical.
- Use an issue-specific branch and a focused pull request targeting `main`, the sole permanent integration branch. Link the governing issue, summarize changes, record applicable checks and evidence, and disclose AI assistance and remaining limitations. Do not self-approve, review your own implementation, or claim or infer maintainer acceptance; merge only when the Builder Garage workflow's gates, including explicit human acceptance, are satisfied. Substantive engineering changes require independent review in a separate execution context and explicit human acceptance; apply review proportionally. Follow the Builder Garage workflow for the role you are invoked in.
- Builder Garage was adopted for engineering workflows as a separately authorized checkpoint after scaffold acceptance (see #33). `.garage/config.yaml` records the project's workflow configuration; change it only through a reviewed issue and pull request, and do not run `garage init` again without explicit authorization. Builder Garage governs engineering, not the harness's runtime or architecture: do not add a runtime dependency on it. Functional harness engineering and experimentation follow their respective readiness decisions (see #9, #29 and #32).
- Keep research review distinct from engineering review. ThingAmaJig keeps authority over project direction and governance, research questions and priorities, methodology and integrity, experimental authorization, research review and acceptance, and interpretation and publication of findings. Welcome negative, contradictory and inconclusive results.

Do not publish secrets, private data or unreviewed sensitive artifacts. Follow SECURITY.md for security concerns.
