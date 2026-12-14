# Reference Harness Readiness Verification (#32)

This directory holds the infrastructure that verifies whether the harness is ready for a controlled reference skill-loading experiment ([#32](https://github.com/bdonaldharris/ThingAmaJig/issues/32)). Everything it produces is **harness readiness evidence, not experimental evidence** (#32 R32-1). It is not a feasibility result or a pilot rerun, and completing it authorizes neither Stage A nor Stage B.

Under [R32-11](https://github.com/bdonaldharris/ThingAmaJig/issues/32#issuecomment-7709978269), this infrastructure is reviewed and merged first; the host evidence follows in a later PR under #32.

The record of the verification is [docs/readiness/reference-harness-readiness.md](../docs/readiness/reference-harness-readiness.md). How to run it is [runbook.md](runbook.md).

Nothing here is part of the engine (`src/thingamajig`), and the engine does not depend on it (R32-8).

## Contents

| Path | What it is |
| --- | --- |
| `fixture/baseline/` | `tally`, a synthetic Python project written for this verification. It is not a research subject and is unrelated to Testbed Issue #14 and to every task defined under #29 (R32-1, R32-5). |
| `fixture/skill/` | Synthetic guidance in three parts: a foundation and two modules (`plan`, `build`), with an index and a phase trigger. |
| `fixture/task/` | The task, its acceptance criteria, the rubric and the frozen check suite. |
| `fixture/conditions.yaml` | The pinned conditions: Claude Code version, models, time and turn limits, tools, seed. |
| `fixture/protected.yaml` | The protected repositories and the pilot archive a run plan must pin. |
| `fixture/baseline.tar`, `fixture/full.md` | Generated: the baseline snapshot and the full guidance (foundation and modules, in order). |
| `fixture/readiness-adapter-demo.yaml` | Generated definition: the adapter demonstration, arms B and C (#41 AC1). |
| `fixture/readiness-end-to-end.yaml` | Generated definition: the end-to-end verification, arms A, B and C. |
| `tools/build_fixture.py` | Builds the generated files from the sources, deterministically. `--check` compares instead of writing. |
| `tools/budget.py` | Counts agent sessions against the cap of nine and the single infrastructure retry (R32-2). |
| `tools/make_plan.py` | Writes a run plan for one readiness experiment from the recorded experiment and the live protected refs. |
| `tools/review.py` | Runs one reviewer pass from the maintainer's terminal, after verifying the reviewer user's containment (R32-7, R32-8, R32-9, R32-12). |
| `tools/review_launcher.py` | Runs as the dedicated reviewer OS user, through its own narrow sudoers rule. Each label's session runs with its own home and Claude Code state, which `review.py` moves to the operator-only records between passes (R32-9, R32-12). |
| `tools/convert_verdict.py` | Turns a reviewer pass's raw output into a verdict file, without changing the judgment. |
| `reviewer/instructions-*.md` | The fixed reviewer instructions for each pass. |

After changing anything under `fixture/` (except the generated files), rebuild:

```bash
uv run --locked python readiness/tools/build_fixture.py
```

The tests in `tests/test_readiness.py` check that the committed generated files match a fresh build, that both definitions validate, that the check suite fails the baseline and passes a correct solution, and the run-plan and reviewer tooling's refusals. They start no agent and use no key.
