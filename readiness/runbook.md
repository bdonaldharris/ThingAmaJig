# Readiness Verification Runbook (#32)

This runbook carries out the bounded real-agent verification the maintainer authorized on [#32](https://github.com/bdonaldharris/ThingAmaJig/issues/32) (R32-1 to R32-12). It records what each step does and who does it. Results go into the [readiness record](../docs/readiness/reference-harness-readiness.md) and onto #32.

Under [R32-11](https://github.com/bdonaldharris/ThingAmaJig/issues/32#issuecomment-7709978269), this infrastructure is reviewed and merged before anything runs. Run it from a checkout of that merged revision; the evidence and the completed record follow in a later PR under #32.

**Every result is harness readiness evidence, not experimental evidence.** No step here is a feasibility result, a pilot rerun, or authorization for Stage A or Stage B (R32-1).

## Who does what

| Step | Who |
| --- | --- |
| Privileged host provisioning: users, sudoers rules, root-owned files | Maintainer |
| SSH access authorization | Maintainer |
| The API key: creating it, its usage limit, typing it at the hidden prompt, revoking it | Maintainer only |
| Approving the spending limit; authorizing each run plan; running `thingamajig run` and each reviewer pass | Maintainer, from their own terminal |
| Unprivileged checks, recording experiments, writing plans, running checks, building packets, inspecting results, drafting the record | An agent over SSH, as the operator account, when the maintainer authorizes it (R32-4) |
| Research review of the record; the readiness decision | Maintainer (#32 AC9) |

An agent working over SSH uses only the operator account's narrow sudoers rules. It never reads, captures or types a credential, never interferes with a run or a reviewer session in progress, and treats SSH access as no authorization to run anything or to change the host (R32-4).

## Limits

- **Sessions: at most nine**, including retries: two demonstration trials, three end-to-end trials, three reviewer sessions and one infrastructure retry (R32-2). `make_plan.py` and `review.py` refuse anything that would pass the cap. A session counts once it is started, whatever its outcome.
- **One infrastructure retry** in total, across both experiments. A trial that failed for reasons other than infrastructure is not retried.
- **Spending:** the maintainer approves a spending limit before any session, and sets it as the key's usage limit. Each reviewer session also passes `--max-budget-usd` from the review config.
- **Stop** if isolation, credential protection, treatment enforcement or evidence integrity fails, or the budget is exhausted. Keep every failure and interruption record (R32-1). Do not retry around a stop: record it and escalate on #32.

## 1. Host

A headless Ubuntu Linux VM (R32-3). The maintainer provisions, following [Operator setup](../docs/engine/operator-setup.md):

1. The operator account, with only the two sudoers rules below. No general administrative access (R32-4).
2. The I-2 user (`tj-agent`), the run group (`tj-run`), the launcher and relay, and the first sudoers rule, exactly as in Operator setup.
3. **The reviewer user** (`tj-reviewer`), for reviewer sessions only (R32-9). It is not in `tj-run`, and must not be able to read the store, the definitions, the plans, the workspaces or runtime roots, the review records, any exported packet, or the checkout with its fixture:

   ```sh
   sudo useradd --create-home --shell /usr/sbin/nologin tj-reviewer
   sudo chmod 0700 /home/tj-reviewer
   sudo install -o root -g root -m 0755 readiness/tools/review_launcher.py /usr/local/libexec/thingamajig/review-launcher
   ```

   The second sudoers rule (`sudo visudo -f /etc/sudoers.d/thingamajig-review`):

   ```text
   operator ALL=(tj-reviewer) NOPASSWD: /usr/local/libexec/thingamajig/review-launcher
   ```

   Its home must hold nothing but its skeleton files (`.bashrc`, `.profile`, `.bash_logout`) and, once a pass has run, an empty `reviews/`. `review.py` refuses to start a session otherwise. Each review runs in `~/reviews/LABEL`, whose `state/` is the session's own home, Claude Code configuration and temp directory, so Claude Code saves the session there and nowhere else. After each pass, `review.py` copies that state into the operator-only review records and removes the label's directory. The evidence/role pass restores only that label's state (R32-12).

4. Python 3.12 and Claude Code at the version `fixture/conditions.yaml` pins, both installed where neither `tj-agent` nor `tj-reviewer` can modify them. The check suite runs `python3`, which must resolve under `/usr/bin:/bin`.
5. Directories: the store, the definitions, the plans (`/srv/thingamajig/plans`), the review records (`/srv/thingamajig/reviews`), the packet exports (`/srv/thingamajig/exports`) and the checkout, each in an operator-only directory (mode `0700`).
6. The host file, as in Operator setup, with `protected_paths` naming the definitions and the review records directories.
7. The review config, kept beside the host file. It holds no credential, and `review.py` refuses any key it does not know:

   ```yaml
   store: /srv/thingamajig/store
   host: /srv/thingamajig/host.yaml
   experiment: readiness-end-to-end
   reviews: /srv/thingamajig/reviews
   reviewer_user: tj-reviewer
   launcher: /usr/local/libexec/thingamajig/review-launcher
   claude: /usr/local/bin/claude
   exports: /srv/thingamajig/exports
   plans: /srv/thingamajig/plans
   max_budget_usd: 3
   ```

Before each reviewer session, `review.py` asks `tj-reviewer` to read every path under the store, the runtime and workspace roots, the host's `protected_paths`, the plans, the review records, the exports (every packet, including the one under review) and the checkout's `readiness/fixture/`, and refuses if it can read any of them. It refuses rather than check only part of a tree of more than 2,000 paths.

**Before any session**, the maintainer confirms `fixture/conditions.yaml`: the Claude Code version installed, the trial model and the reviewer model. A change to it is a change to the fixture, made through a reviewed change before recording, never edited on the host. Then run the host checks from Operator setup, and `review.py preflight` for any label once one exists. Record both results on #32.

## 2. Record both experiments

From a checkout of the accepted revision, as the operator:

```bash
uv run --locked python readiness/tools/build_fixture.py --check
```

```bash
uv run --locked thingamajig record --store /srv/thingamajig/store readiness/fixture/readiness-adapter-demo.yaml
```

```bash
uv run --locked thingamajig record --store /srv/thingamajig/store readiness/fixture/readiness-end-to-end.yaml
```

Copy the definitions with their materials into the definitions directory first if `protected_paths` names it.

## 3. The adapter demonstration (#41 AC1)

Two trials, arms B and C, through the real Claude Code adapter.

1. Write the plan. It reads the protected repositories' refs and hashes the pilot archive now, and refuses if the archive changed or the cap would be passed:

   ```bash
   uv run --locked python readiness/tools/make_plan.py --store /srv/thingamajig/store --reviews /srv/thingamajig/reviews --experiment readiness-adapter-demo --plan-id readiness-demo-1 --max-replacements 1 --out /srv/thingamajig/plans/readiness-demo-1.yaml
   ```

2. The maintainer reads the plan, and authorizes it on #32 by its printed SHA-256.
3. The maintainer runs it from their own terminal, and types the key at the hidden prompt:

   ```bash
   uv run --locked thingamajig run --store /srv/thingamajig/store --host /srv/thingamajig/host.yaml --plan /srv/thingamajig/plans/readiness-demo-1.yaml --sha256 DIGEST
   ```

4. **Cancellation case.** During the Arm C trial, the maintainer presses Ctrl-C once, after at least one `enter_phase` delivery shows in `thingamajig status`. Expected: the stop request is recorded, the agent is stopped, the trial ends `interrupted` and the run `cancelled`, and nothing is shown as success. If the Arm C trial ends before it can be interrupted, record that, and that the case is not exercised here.
5. Inspect: `thingamajig status`, `thingamajig trial` for each trial, and the delivery and runtime events. The demonstration passes when the B trial shows `get_module` deliveries and the C trial `enter_phase` deliveries, each harness-mediated and hashed, the adapter's init event shows the pinned version and no unexpected tools, MCP servers, skills or plugins, and no credential appears in any record.

If a trial fails for an infrastructure reason, the plan's one replacement may be used. That uses the single retry for the whole verification.

## 4. The end-to-end run

1. Write the end-to-end plan as in step 3, with `--experiment readiness-end-to-end`, a new `--plan-id`, and `--max-replacements 0`, unless the retry is still unused and the maintainer chooses `1`.
2. Start the workbench before the run, over an SSH tunnel, and open it in a browser:

   ```bash
   ssh -L 8501:localhost:8501 operator@HOST
   ```

   ```bash
   uv run --locked streamlit run streamlit_app.py --server.address 127.0.0.1 -- --store /srv/thingamajig/store
   ```

3. The maintainer authorizes and runs the plan as in step 3.
4. **Refresh and browser close, during the run.** While a trial is running, open the run in the workbench, refresh the page, then close the browser and reopen it. Expected: the run is unaffected and continues, and each page shows the store as it is (its status is `unknown` until the run records its finish).
5. **Duplicate start.** Run the same `thingamajig run` command again. Expected: refused before any agent starts, because the plan's slots are consumed. It starts no session.
6. **Refusals without dispatch.** Run `thingamajig run` with the wrong `--sha256`, and without a terminal (for example with input from `/dev/null`). Expected: both refused before anything is dispatched.

## 5. Checks and the evaluation plan

For each end-to-end trial, once it is terminal:

```bash
uv run --locked thingamajig check --store /srv/thingamajig/store --host /srv/thingamajig/host.yaml readiness-end-to-end TRIAL --evaluator checks thingamajig-check-runner 0.1.0
```

Only after **every** trial of the experiment is terminal, create the evaluation plan ([D#47](https://github.com/bdonaldharris/ThingAmaJig/discussions/47): a plan created earlier locks planned trials out):

```bash
uv run --locked thingamajig eval plan --store /srv/thingamajig/store readiness-end-to-end --audit-size 1 --audit-seed 20261214 --time-limit readiness-top-words=300 --by MAINTAINER
```

Record each trial's interventions (`thingamajig eval interventions`), none unless there were any.

## 6. Blinded reviews (R32-7)

For each label, in the plan's order:

1. Preview, then build and export the blinded packet:

   ```bash
   uv run --locked thingamajig eval packet --store /srv/thingamajig/store readiness-end-to-end LABEL --pass blinded --preview
   ```

   ```bash
   uv run --locked thingamajig eval packet --store /srv/thingamajig/store readiness-end-to-end LABEL --pass blinded --build
   ```

   ```bash
   uv run --locked thingamajig eval packet --store /srv/thingamajig/store readiness-end-to-end LABEL --pass blinded --export /srv/thingamajig/exports/LABEL-blinded
   ```

   If the preview reports a treatment cue, decide on a redaction before building, and record it with `--redactions`.

2. The maintainer runs the blinded pass from their own terminal, and types the key at the hidden prompt:

   ```bash
   uv run --locked python readiness/tools/review.py blinded --config /srv/thingamajig/review.yaml --label LABEL --packet-dir /srv/thingamajig/exports/LABEL-blinded
   ```

   Before starting, it verifies the packet against the store, the order and the cap, and the reviewer's containment (step 1): the launcher runs as `tj-reviewer` with a fresh environment; `tj-reviewer` cannot read any protected path; and it holds no other review directory, no saved session outside one, no temp entries and no process. It starts nothing if any check fails (R32-9, R32-12). After the session it searches the label's state for the API key and for every 16-character run of it, which covers the truncated suffix Claude Code keeps of an approved key. A state that holds any of them is never saved: `review.py` removes the label's directory, records a credential-protection failure, and writes `STOPPED.json` in the review records, which refuses every later reviewer pass and run plan. **Stop, escalate on #32 and revoke the key** (R32-1, R41-8); do not retry around it. Otherwise it saves the state to the review records, removes the label's directory, and checks that `tj-reviewer` holds nothing again. The session runs with every tool disabled, so the packet reaches it only in the prompt. Its init event is checked against the pinned version and model, no tools, MCP servers, skills or plugins, and the supplied key; a mismatch stops it.

3. Convert and record the verdict:

   ```bash
   uv run --locked python readiness/tools/convert_verdict.py --reviews /srv/thingamajig/reviews --label LABEL --pass blinded
   ```

   ```bash
   uv run --locked thingamajig eval verdict --store /srv/thingamajig/store readiness-end-to-end LABEL --pass blinded --input /srv/thingamajig/reviews/LABEL/blinded.verdict.yaml
   ```

   The converter refuses a reply that is not exactly one JSON block naming exactly the pass's dimensions. It never fills a gap: a refused conversion is recorded, and the label stays without a verdict until the maintainer decides what to do.

**All three blinded verdicts are recorded before any evidence/role pass starts.** `review.py` enforces it.

## 7. Evidence/role reviews (R32-7)

For each label: build and export the `evidence_role` packet as in step 6, then:

```bash
uv run --locked python readiness/tools/review.py evidence-role --config /srv/thingamajig/review.yaml --label LABEL --packet-dir /srv/thingamajig/exports/LABEL-evidence_role
```

It restores only this label's saved session state, after checking it against the SHA-256 the blinded pass recorded, then continues the label's own reviewer session (`--resume`), sending only the transcript and the evidence/role instructions. It refuses when the packet's other files differ from the blinded packet's, or when the saved state is missing, changed, or does not hold the blinded session. **If the session cannot be continued, stop and escalate on #32** (R32-7): do not start a new session. Convert and record as in step 6, with `--pass evidence_role`. The blinded verdict is never revised.

## 8. Inspect in both interfaces, before unblinding

Unblinding cannot be undone, so this comes first. Through the CLI (`status`, `trial`, `compare`, `eval status`, each with and without `--json`) and the workbench:

- confirm the same records in both;
- confirm the withholding: no label, audit sample or evaluation-derived reason appears next to a trial or arm;
- trace one trial from its definition to its evidence.

## 9. Audit, adjudication and unblinding

Audit the label in the sample (`thingamajig eval audit`), adjudicate any pending trigger (`thingamajig eval adjudicate`), then unblind, naming the maintainer's decision as the authority:

```bash
uv run --locked thingamajig eval unblind --store /srv/thingamajig/store readiness-end-to-end --by MAINTAINER --authority URL-OF-THE-DECISION
```

## 10. Inspect in both interfaces, after unblinding

Repeat step 8's comparison: the same records in both interfaces, now with the engine's evaluation gaps and reasons in full. Trace one conclusion, from an arm's outcome back to its trials' checks, verdicts and evidence.

## 11. Isolation and protected history

After the last session, compare `git ls-remote` of each protected repository, and the pilot archive's SHA-256, with the values each run plan pinned. The runner also checks them after every trial. Expected: unchanged. Run the host checks again. Revoke the key.

## Recording

Fill the pending sections of the readiness record with each result, linking the store records, and post the evidence on #32. Then the maintainer's research review and readiness decision follow (#32 AC9).
