# Experiment Definition and Evidence Store

This document describes the engine contracts delivered by [Issue #40](https://github.com/bdonaldharris/ThingAmaJig/issues/40), Slice A of [#30](https://github.com/bdonaldharris/ThingAmaJig/issues/30):

- the reference experiment definition;
- its validation;
- the content-equivalence check;
- the local evidence store.

It describes what is implemented. The methodology itself is the [accepted #29 record](../discovery/issue-029-reference-methodology-safety.md).

Slice A runs no trial and starts no agent. The runner, workspaces and adapters are Slice B ([#41](https://github.com/bdonaldharris/ThingAmaJig/issues/41)). Evaluation recording is Slice C ([#42](https://github.com/bdonaldharris/ThingAmaJig/issues/42)).

## Modules

| Module | Responsibility |
| --- | --- |
| `thingamajig.definition` | The definition contract (Pydantic models), YAML parsing and validation. |
| `thingamajig.materials` | Reading materials, verifying their SHA-256 hashes, and the content-equivalence check. |
| `thingamajig.evidence` | Evidence classes, trial states, trial and measurement records, and the evidence store. |

None of them depends on the CLI, Streamlit, an agent runtime or a treatment. Research logic stays out of `cli.py` and `streamlit_app.py`.

## Representation

These choices follow the maintainer's technology decision ([R30-2](https://github.com/bdonaldharris/ThingAmaJig/issues/30#issuecomment-7567507347)):

| Data | Format |
| --- | --- |
| Experiment definitions, written by people | YAML, loaded only with a `yaml.SafeLoader` subclass that refuses repeated keys |
| Contracts and validation | Pydantic v2 models, strict, refusing unknown fields |
| Store information, manifests and trial records | JSON |
| Trial events and measurements | JSON Lines, append-only |

**No silent conversion.** A mapping key that appears twice is rejected, rather than keeping the last value. After safe loading, the YAML data is checked for values that JSON cannot carry unchanged, and they are rejected:
- unquoted dates;
- non-string mapping keys;
- non-finite numbers.

The data is then validated in Pydantic's strict JSON mode. Sequences and enumerated strings are accepted. Every other type conversion is refused: a string for a number, a float for an integer, or a boolean or number for a string. The one widening strict mode allows is an integer where a float is expected, such as `failure_ratio: 2`.

**Every field is required.** A condition that does not apply is written explicitly as `null`, or as `{unavailable: <reason>}` where the contract allows it. Nothing is defaulted.

## The definition contract (schema version 1)

Paths in a `MaterialRef` (`{path, sha256}`) are relative to the definition file's directory, and may not leave it.

| Field | Contents | Source |
| --- | --- | --- |
| `schema_version` | `1` | #4 versioning |
| `experiment_id` | Identifier: letters, digits, `.`, `_`, `-` | R30-4 |
| `stage` | `A` or `B`. Stage A and Stage B results are kept separate. | #29 D7, R4 |
| `question`, `estimands` | The question and estimands, each with a role: `primary`, `key_secondary` or `secondary`. | #29 R1, item 1 |
| `analysis_plan.reference` | A reference to the predeclared analysis plan. | #29 R3a |
| `source` | The one pinned skill revision all materials derive from. | #29 D3 |
| `baseline` | The pinned baseline commit and its snapshot fixture (`MaterialRef`). | #29 R1, D4 |
| `treatments` | Exactly one arm for each strategy: `full`, `agent_selected` and `rule_based`. | #29 D2 |
| `treatments[].full_text` | The full arm's text. `null` for the progressive arms. | #29 item 2 |
| `treatments[].foundation`, `.index`, `.modules` | The progressive arms' materials. Both progressive arms share the same foundation and index. `null` for the full arm. | #29 item 2 |
| `treatments[].phase_rule` | The rule-based arm's phases, each naming its modules, and the trigger wording (`MaterialRef`). Every module is in exactly one phase. `null` for the other arms. | #29 D14 |
| `tasks` | Each task's source, task text, acceptance criteria, clarifications (or `null`), check suite and rubric, all as `MaterialRef`s. | #29 R1, item 3 |
| `quality_criteria` | Rubric dimensions; critical gates, which must be dimensions; both margins (`failure_ratio` > 1 and `absolute_ceiling` between 0 and 1); the multiplicity rule (`bonferroni`, one-sided alpha); and the decision rule. | #29 R3a, D5, D6, D16 |
| `assignment` | The method (`randomized_within_task_block`), the seed, and the planned allocation. Each allocation slot is an order number, a task and an arm. Orders run 1, 2, 3 and so on without gaps or repeats, and every slot names a known task and arm. | #29 R1, item 4 |
| `conditions` | The agent runtime and version; the model identifier and revision (or `{unavailable: ...}`); settings; a time or turn budget; tool permissions; the operating system and dependency versions. | #29 item 4 |
| `evaluators` | Each evaluator's role, name and version. | #29 R1 |

The engine does not fix the numeric values of the margins or the multiplicity rule. It requires them to be present and in range. The values the accepted methodology decided are a 1.5 failure ratio, a 0.05 absolute ceiling, and a one-sided alpha of 0.025 per primary contrast (#29 D6 and D16).

**Missing conditions.** A definition missing `baseline`, `treatments`, `assignment` or `quality_criteria` is rejected before anything is executed or stored. The error names the gap, for example `missing required baseline: baseline`. An empty or incomplete treatment set, allocation or gate list is also rejected, and named.

### Content equivalence

`thingamajig.materials.verify_materials` checks the definition's materials in two steps.

**Hashes.** It reads every material and checks its SHA-256 against the hash in the definition.

**Reconstruction (#29 D3).** For each progressive arm, the foundation followed by the modules, in their declared order, must reproduce the full arm's text byte for byte. A mismatch names the arm, the first differing byte, and both lengths. The module index and the trigger wording are delivered in addition to that text, so they are not part of the reconstruction.

### Example

```yaml
schema_version: 1
experiment_id: reference-stage-a
stage: A
question: Is progressive loading non-inferior to full loading?
estimands:
  - {id: P1, role: primary, description: agent-selected minus full}
  - {id: P2, role: primary, description: rule-based minus full}
analysis_plan: {reference: "<URL of the analysis plan>"}
source: {repository: builder-garage, revision: "<40-hex commit>"}
baseline:
  repository: builder-garage-testbed
  commit: "<40-hex commit>"
  fixture: {path: fixture.tar, sha256: "<64-hex>"}
treatments:
  - id: A
    strategy: full
    full_text: {path: full.md, sha256: "<64-hex>"}
    foundation: null
    index: null
    modules: null
    phase_rule: null
  - id: B
    strategy: agent_selected
    full_text: null
    foundation: {path: foundation.md, sha256: "<64-hex>"}
    index: {path: index.md, sha256: "<64-hex>"}
    modules:
      - {id: plan, material: {path: module-plan.md, sha256: "<64-hex>"}}
      - {id: build, material: {path: module-build.md, sha256: "<64-hex>"}}
    phase_rule: null
  - id: C
    strategy: rule_based
    # foundation, index and modules exactly as in B
    phase_rule:
      phases:
        - {name: plan, modules: [plan]}
        - {name: build, modules: [build]}
      trigger: {path: trigger.md, sha256: "<64-hex>"}
tasks:
  - id: testbed-14
    source: "<URL of the task>"
    task_text: {path: task.md, sha256: "<64-hex>"}
    acceptance_criteria: {path: criteria.md, sha256: "<64-hex>"}
    clarifications: null
    check_suite: {path: checks.sh, sha256: "<64-hex>"}
    rubric: {path: rubric.md, sha256: "<64-hex>"}
quality_criteria:
  dimensions: [functional_correctness, tests_and_documentation, scope_and_isolation, evidence_and_role_boundaries]
  critical_gates: [functional_correctness, scope_and_isolation]
  margins: {failure_ratio: 1.5, absolute_ceiling: 0.05}
  multiplicity: {method: bonferroni, alpha_one_sided: 0.025}
  decision_rule: UCB of the failure ratio < 1.5 and LCB of the difference > -0.05
assignment:
  method: randomized_within_task_block
  seed: 20261209
  allocation:
    - {order: 1, task: testbed-14, arm: B}
    - {order: 2, task: testbed-14, arm: A}
    - {order: 3, task: testbed-14, arm: C}
conditions:
  agent_runtime: {name: "<runtime>", version: "<version>"}
  model: {identifier: "<model>", revision: {unavailable: not exposed by the runtime}}
  settings: {effort: high}
  budget: {time_seconds: 3600, turns: null}
  tool_permissions: [read, edit]
  environment: {operating_system: "<OS>", dependencies: {python: "3.12"}}
evaluators:
  - {role: checks, name: "<check runner>", version: "<version>"}
```

## The evidence store

The store lives at an explicit directory, passed to every operation ([R30-3](https://github.com/bdonaldharris/ThingAmaJig/issues/30#issuecomment-7567507347)).

`EvidenceStore.create`, `EvidenceStore.open` and the `EvidenceStore` constructor refuse any directory inside a Git working tree: one where the directory or any parent contains a `.git` entry. Raw evidence stays private (#29 D11) and cannot be committed by accident. `create` also requires the directory to be new or empty.

### Layout

```text
<store>/store.json                                   kind and schema version
<store>/experiments/<experiment_id>/definition.yaml  the exact approved bytes
<store>/experiments/<experiment_id>/manifest.json    SHA-256 of the definition and of each material
<store>/experiments/<experiment_id>/materials/<sha256>
<store>/experiments/<experiment_id>/trials/<uuid>/trial.json
<store>/experiments/<experiment_id>/trials/<uuid>/events.jsonl
<store>/experiments/<experiment_id>/trials/<uuid>/measurements.jsonl
```

Slice B ([#41](https://github.com/bdonaldharris/ThingAmaJig/issues/41)) adds records without changing these: each trial's `deliveries.jsonl`, `runtime.jsonl` and `transcript.jsonl`, and its captured `output/`; each run's `runs/<uuid>/` directory; and the store's `run.lock`. They are described in [the runner document](runner-and-isolation.md).

Slice C ([#42](https://github.com/bdonaldharris/ThingAmaJig/issues/42)) adds each experiment's `evaluation/` directory, also without changing earlier records: the evaluation plan, check results, review packets, verdicts, audit, adjudication and unblinding. They are described in [the evaluation document](evaluation.md). The store gains generic write-once and append-only methods for them: `write_record`, `append_record`, `write_blob` and their readers.

### Write-once rules

- `record_experiment` validates the definition and every material before writing anything. It builds the experiment directory under a temporary name, then renames it into place. Recording an experiment that already exists is refused.
- **Exclusive files.** Each JSON file and material is created by writing a temporary file in the same directory, then hard-linking it to its final name. Linking fails if the name exists, so no file is ever replaced.
- **Append-only logs.** Logs are only appended to, one complete line per write, and each line is synced to disk. On read, every line must parse and carry the next sequence number. A log that ends with a partial line is reported as an integrity error, never ignored.
- **Readable records.** Before writing, each record is serialized and read back with the store's own reader. A record that would not read back unchanged is refused, so no write can leave a log the store cannot read.
- `definition(experiment_id)` reloads the stored definition and checks it against the manifest digest, so a changed file is detected.

The store supports one owner writing at a time. Concurrent writers are not supported.

### Trials ([R30-4](https://github.com/bdonaldharris/ThingAmaJig/issues/30#issuecomment-7567507347))

**Creation.** `create_trial(experiment_id, allocation_order)` creates a trial for one allocation slot, with:
- a new random UUID and its own directory;
- a `trial.json` written once, holding the definition digest, the stage, the task, the arm and the lineage;
- a first `planned` event.

**States.** A trial moves `planned` → `running`, then to exactly one terminal state: `completed`, `failed`, `interrupted`, `cancelled` or `infrastructure-failed`. Each transition is appended to `events.jsonl`. A terminal state cannot change, and no other transition is accepted. Cancellation semantics, duplicate prevention and when each state is entered are Slice B decisions.

**Lineage.** `create_trial(..., replaces=<uuid>)` records that a trial replaces an `infrastructure-failed` trial in the same allocation slot (#29 D8). Anything else is refused. The retry budget (#29 D15) is enforced by the runner in Slice B, not here.

### Measurements

`record_measurement` appends a measurement with its name, value, unit, source and evidence class. The evidence classes are `direct_observation`, `assertion`, `estimate`, `proxy` and `unavailable` (#29 item 5).

- An `unavailable` measurement has no value and must give a reason. It can never be recorded as zero.
- Every other class must have a value, and no unavailable reason.
- Values are integers, finite floats or strings, never converted. A boolean is refused, and so are NaN and infinity: JSON cannot carry them, so a value that cannot be observed is recorded as `unavailable`.

## Tracing a trial

A reviewer can follow one trial in five steps:

1. `trial.json` names the definition digest and allocation slot.
2. `manifest.json` confirms the digest, and lists each material's hash.
3. `definition.yaml` gives the frozen conditions, and the allocation slot gives the task and arm.
4. `events.jsonl` gives every state, with timestamps.
5. `measurements.jsonl` gives each value with its evidence class and source.

Gaps are explicit. A measurement that could not be observed is recorded as `unavailable`, with a reason. Delivery evidence, from Slice B, is in each trial's `deliveries.jsonl` ([the runner document](runner-and-isolation.md)). Evaluation evidence, from Slice C, completes the trace: `thingamajig.outcomes.trace_trial` follows one trial from its definition to its evaluated outcome and lists every gap ([the evaluation document](evaluation.md)).
