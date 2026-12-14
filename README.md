# ThingAmaJig

**A NotableBIT Labs research project | Experimental Agentic Engineering Harness**

ThingAmaJig is a lightweight, extensible research harness for controlled, measurable, and reproducible experiments involving agentic engineering. It provides an environment for testing hypotheses without introducing experimental behavior into Builder Garage or other applications under active development.

**Status: research engine in progress; no trial has been run.** The engine provides experiment definitions, a local evidence store, a sequential trial runner with I-2 isolation and a Claude Code adapter, deterministic check execution, and evaluation records ([docs/engine](docs/engine/)). The CLI records and runs experiments and drives the evaluation workflow; the Streamlit workbench inspects them read-only ([docs/interfaces.md](docs/interfaces.md)). Running a trial or a check suite needs an operator-provisioned host and a maintainer-authorized run plan.

## Setup and usage

The supported scaffold baseline is Python 3.12 with [uv](https://docs.astral.sh/uv/getting-started/installation/). From a clean checkout, install the locked application and development dependencies:

```sh
uv sync --locked --python 3.12
uv run --locked thingamajig --help
uv run --locked thingamajig --version
uv run --locked thingamajig info
uv run --locked streamlit run streamlit_app.py -- --store /path/to/store
```

The reference flow, with an evidence store outside any Git working tree:

```sh
uv run --locked thingamajig validate definition.yaml
uv run --locked thingamajig init /srv/thingamajig/store
uv run --locked thingamajig record --store /srv/thingamajig/store definition.yaml
uv run --locked thingamajig run --store /srv/thingamajig/store --host host.yaml --plan plan.yaml --sha256 <authorized digest>
uv run --locked thingamajig status --store /srv/thingamajig/store
uv run --locked thingamajig compare --store /srv/thingamajig/store <experiment>
```

Only `thingamajig run` starts a run. It invokes an agent, reads the agent's API key at a hidden prompt, and owns the run until it ends; Ctrl-C requests a stop. The Streamlit workbench only reads the store: refreshing or closing it never affects a run. [docs/interfaces.md](docs/interfaces.md) describes every command, the evaluation workflow and what the views show; [operator setup](docs/engine/operator-setup.md) describes the host file.

Run the unit, CLI, and Streamlit tests with `uv run --locked pytest`. The resolved dependency versions are recorded in `uv.lock`; the CI workflow uses the same lockfile and Python baseline.

## Purpose and research objectives

Investigate how agentic engineering practices work, what they cost, where they fail, and which conditions affect their outcomes. Preserve enough evidence to assess the methods and conclusions, including results that contradict the original hypothesis.

Builder Garage applies engineering practices. ThingAmaJig investigates the theories and practices behind them. [Builder Garage](https://github.com/bdonaldharris/builder-garage) is the first research beneficiary, not an architectural or runtime dependency.

## Initial research domains

| Domain | Initial questions |
| --- | --- |
| Skill loading | Full versus progressive instruction loading; conditional and deterministic guidance loading; context consumption; skill composition and orchestration; instruction retrieval and adherence; engineering quality relative to instruction consumption |
| Orchestration | Agent definitions versus role assignments; multi-agent coordination; context handoffs; task routing; execution context isolation; shared state; workflow transitions; coordination failures and recovery |
| Automation | Deterministic safeguards; automated engineering decisions; conditional workflow transitions; execution boundaries; human authorization and intervention; failure detection and recovery |

These domains are starting points, not permanent limitations.

## Design principles

| Principle | Meaning |
| --- | --- |
| Lightweight | Minimize infrastructure, dependencies, and operational complexity. |
| Experiment-first | Functionality must serve legitimate research needs. |
| Reproducible | Preserve inputs, conditions, configurations, and results. |
| Isolated | Prevent unintended interference between experiments and subject environments. |
| Harness-agnostic | Avoid dependence on a particular agent execution environment. |
| Observable | Capture actual execution evidence wherever technically possible. |
| Extensible | Support new strategies without substantial architectural changes. |
| Evidence-driven | Distinguish measurements, observations, assertions, and inferences. |
| Non-prescriptive | Do not assume the theories under investigation are correct. |
| Incremental | Introduce complexity only when justified by research requirements. |
| Transparent | Identify unavailable measurements and experimental limitations explicitly. |
| Falsifiable | Support outcomes that contradict or invalidate hypotheses. |

## Architectural direction

The agreed direction is a **Python research engine with both a CLI and a lightweight Streamlit graphical interface**. Both interfaces use the same underlying engine. Core research logic belongs in the engine, not either interface.

Proposed conceptual components:

| Component | Proposed responsibility |
| --- | --- |
| CLI | Command-oriented access to the research engine |
| Streamlit Research Workbench | Graphical configuration, monitoring, and analysis |
| Experiment Runner | Conduct runs and coordinate trial lifecycles |
| Experiment Definition and Validation | Describe and validate experimental conditions |
| Workspace Manager | Prepare and clean isolated subject workspaces |
| Experimental Treatments and Strategies | Supply the behavior being investigated |
| Agent Adapters | Invoke or interact with different agents |
| Instrumentation | Capture events and observable execution evidence |
| Evaluation Engine | Assess trial outcomes against declared criteria |
| Research Evidence Repository | Preserve definitions, records, artifacts, and reports |

The infrastructure conducting an experiment must remain separate from its experimental behavior. The harness must remain neutral toward the strategies it evaluates. These are conceptual boundaries, not implemented modules or a finalized architecture.

## Technology direction

| Selection | Status |
| --- | --- |
| Python, CLI, Streamlit | Agreed architectural direction |
| Python 3.12, uv, argparse, Streamlit, pytest, Streamlit AppTest | Approved and used for the scaffold ([Issue #23](https://github.com/bdonaldharris/ThingAmaJig/issues/23#issuecomment-7465227925)) |
| Pydantic; YAML experiment definitions | Proposed, requiring discovery and validation |
| JSON trial records; JSONL events; Markdown reports | Proposed |
| Streamlit native charts and/or Altair | Proposed |
| Local filesystem persistence | Proposed |
| Disposable Git workspaces and temporary directories | Proposed workspace isolation; not a security sandbox |
| Adapter-based agent integration, including subprocess and manual adapters | Proposed |
| Sequential execution; local, single-user deployment | Proposed initial execution baseline |

Databases, separate frontend frameworks, message brokers, distributed execution infrastructure, and separate API services require demonstrated research needs before introduction.

### Execution questions to investigate

- Experiments executing independently of a Streamlit session, surviving browser refresh or closure.
- Persisted execution state and evidence.
- Protection against accidental duplicate starts from UI interactions.
- Replay evaluating preserved artifacts without invoking agents.
- Rerun invoking agents again and producing new trial results.

These are proposed requirements for specification discovery.

## Initial research vocabulary

| Entity | Responsibility |
| --- | --- |
| Experiment | A research question or hypothesis to investigate |
| Treatment | A particular strategy being evaluated |
| Baseline | The known starting state of the research subject |
| Subject | The application, repository, or task being examined |
| Trial | One execution of a treatment under defined conditions |
| Run | An execution batch containing one or more trials |
| Agent Adapter | A mechanism for invoking or interacting with an agent |
| Evaluator | A mechanism for assessing trial outcomes |
| Measurement | An observed quantitative or qualitative result |
| Artifact | A captured input, output, patch, log, or report |

Definitions may be refined during discovery.

## Proposed Research Workbench

Conceptual application areas are Overview, Experiments, Runs, Analysis, Evidence, Agents, Subjects, and Settings.

Potential capabilities include creating and validating definitions; configuring treatments and conditions; starting and monitoring experiments; inspecting events and artifacts; comparing treatments and measurements; reviewing evaluations; replaying and rerunning trials; and generating reports.

These are concepts, not finalized navigation, approved MVP requirements, or available functionality.

## Evidence and measurements

Potential categories include instruction and context consumption; tokens and execution cost; execution time; tool calls and retries; engineering quality; behavioral test results; governance and scope compliance; orchestration and automation effectiveness; human intervention; and correction cycles and convergence.

Each experiment selects the measurements it needs. Unavailable measurements must be explicit. Estimates and proxies must not be presented as directly observed values. Findings must separate evidence from interpretation and acknowledge controls, confounders, nondeterminism, and other limitations.

## Public discovery and project boundaries

Research questions, specification findings, and decisions are developed publicly through [GitHub issues](https://github.com/bdonaldharris/ThingAmaJig/issues) and [GitHub Discussions](https://github.com/bdonaldharris/ThingAmaJig/discussions). Research candidates, explorations, suggestions, and non-blocking suspected bugs are recorded in Discussions (report security vulnerabilities privately under [SECURITY.md](SECURITY.md)); governing work and decisions stay on issues. Backlog inclusion is neither implementation approval nor a roadmap commitment.

The initial reference experiment is proposed to build on Chirp's full versus progressive skill-loading pilot. The [Issue #8 discovery record](docs/discovery/issue-008-chirp-skill-loading-pilot.md) verifies access to the original archive and its included checksum manifest, inventories the reported evidence, and documents limitations. No pilot or replay was rerun; archived outcomes are not fresh measurements. Trial counts and sample sizes remain research design decisions.

ThingAmaJig has no runtime or architectural dependency on Builder Garage. Its engineering workflows use Builder Garage project configuration (`.garage/config.yaml`), adopted under [Issue #33](https://github.com/bdonaldharris/ThingAmaJig/issues/33). Experiments must preserve Builder Garage's verification history and remain isolated from its testbed's main and staging branches. The scaffold does not implement strategies or configure release automation. The repository uses `main` as its only permanent integration branch; release policy remains deferred.

Provisional phases are research/specification foundation, minimal executable harness, skill-loading experiments, orchestration experiments, and automation experiments. The MVP will be derived from the first reference experiment and foundational decisions.

## Contributing

**Lower the barrier to participation without lowering the standard of evidence.**

Research questions, independent experiments, alternative approaches, contradictory findings, negative and inconclusive results, experimental strategies, documentation improvements, and engineering contributions are welcome.

Independent exploration and reporting require no prior maintainer authorization. Substantive changes to the shared project remain issue-driven, independently reviewed as appropriate, and subject to maintainer approval before merge. Engineering review and research review answer different questions; some contributions need both. Builder Garage governs how we engineer; ThingAmaJig governs what we research.

See [CONTRIBUTING.md](CONTRIBUTING.md), [GOVERNANCE.md](GOVERNANCE.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md). The [single-main branching decision](https://github.com/bdonaldharris/ThingAmaJig/issues/10#issuecomment-7400392496) and the [post-adoption engineering governance decision](https://github.com/bdonaldharris/ThingAmaJig/issues/33#issuecomment-7558587294) are approved; the earlier [bootstrap review and acceptance procedure](https://github.com/bdonaldharris/ThingAmaJig/issues/22#issuecomment-7451799811) is kept in GOVERNANCE.md as history. Detailed long-term governance, release policy and branch protection remain deferred.

## Foundational discovery

Specification epics use the title format `[EPIC-SPEC] - Issue Title`. GitHub issue numbers are the authoritative work identifiers; refer to them explicitly as `Issue #N` and to pull requests as `PR #N`.

- [#1: ThingAmaJig Discovery and Research Backlog](https://github.com/bdonaldharris/ThingAmaJig/issues/1), now closed; its research candidates moved to [GitHub Discussions](https://github.com/bdonaldharris/ThingAmaJig/discussions)
- [Issue #2: Project Purpose, Scope and Design Principles](https://github.com/bdonaldharris/ThingAmaJig/issues/2) — [discovery record](docs/discovery/issue-002-purpose-scope-principles.md)
- [Issue #3: Experiment and Trial Lifecycle](https://github.com/bdonaldharris/ThingAmaJig/issues/3)
- [Issue #4: Experiment Definitions and Data Contracts](https://github.com/bdonaldharris/ThingAmaJig/issues/4)
- [Issue #5: Agent Execution and Instrumentation](https://github.com/bdonaldharris/ThingAmaJig/issues/5)
- [Issue #6: Evaluation, Evidence and Reproducibility](https://github.com/bdonaldharris/ThingAmaJig/issues/6)
- [Issue #7: User Interfaces and Research Workbench](https://github.com/bdonaldharris/ThingAmaJig/issues/7)
- [#8: Preserve and Document Chirp's Initial Research Pilot](https://github.com/bdonaldharris/ThingAmaJig/issues/8)
- [#9: Define MVP Scope and Implementation Roadmap](https://github.com/bdonaldharris/ThingAmaJig/issues/9)
- [#10: Define Research Contribution and Governance Standards](https://github.com/bdonaldharris/ThingAmaJig/issues/10)

## License

[MIT](LICENSE). Copyright (c) 2026 B Donald Harris.
