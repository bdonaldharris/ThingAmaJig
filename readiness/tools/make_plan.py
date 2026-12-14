"""Make a #32 readiness run plan for a recorded readiness experiment, and print its SHA-256.

    python3 readiness/tools/make_plan.py --store STORE --reviews REVIEWS --experiment readiness-adapter-demo \\
        --plan-id readiness-demo-1 --out PLAN.yaml [--max-replacements 1]

The plan names every allocation slot of the experiment, its recorded digests, the frozen budgets from
``readiness/fixture/conditions.yaml``, and the protected history from ``readiness/fixture/protected.yaml``, with
each protected ref read now by read-only ``git ls-remote``. The pilot archive is hashed now too, and a mismatch
refuses the plan.

Making a plan starts nothing and authorizes nothing. The maintainer reviews the plan, then passes its digest to
``thingamajig run`` themselves (#32 R32-4; R41-9). The plan is refused when it could take the readiness
verification past its session cap or retry allowance (R32-2, R32-7), counting what the store and the review
records already hold, and reserving the sessions the later steps need.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import yaml

from thingamajig.evidence import EvidenceStore, EvidenceStoreError
from thingamajig.protected import ArchiveHasher, RefReader, git_ls_remote, https_sha256
from thingamajig.runplan import RunPlanError, parse_run_plan, plan_problems

sys.path.insert(0, str(Path(__file__).resolve().parent))
from budget import READINESS_EXPERIMENTS, RETRY_ALLOWANCE, SESSION_CAP, usage

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"
AUTHORIZATION = (
    "#32 R32-1 and R32-2: bounded real-agent readiness verification, recorded at "
    "https://github.com/bdonaldharris/ThingAmaJig/issues/32#issuecomment-7708897889. Harness readiness evidence "
    "only: not experimental evidence, not a feasibility result, not a pilot rerun. The maintainer asserts this "
    "authorization by supplying the plan's digest; the digest does not prove it."
)
# Sessions the later steps still need when a plan is made (R32-2): after the demonstration come three trials and
# three reviewer sessions; after the end-to-end trials, three reviewer sessions.
RESERVED_AFTER = {"readiness-adapter-demo": 6, "readiness-end-to-end": 3}


class PlanRefused(Exception):
    pass


def make_plan(
    store: EvidenceStore,
    reviews: Path | None,
    experiment_id: str,
    plan_id: str,
    max_replacements: int,
    *,
    read_refs: RefReader = git_ls_remote,
    hash_archive: ArchiveHasher = https_sha256,
) -> bytes:
    """The plan's exact bytes. Raises ``PlanRefused`` naming every reason it cannot be made."""
    if experiment_id not in READINESS_EXPERIMENTS:
        raise PlanRefused(f"{experiment_id!r} is not a readiness experiment ({', '.join(READINESS_EXPERIMENTS)})")
    if max_replacements not in (0, 1):
        raise PlanRefused("--max-replacements must be 0 or 1 (R32-2 allows one retry in all)")
    try:
        manifest = store.manifest(experiment_id)
        loaded = store.definition(experiment_id)
    except EvidenceStoreError as err:
        raise PlanRefused(f"the experiment is not recorded in the store: {err}") from err
    definition = loaded.definition
    used = usage(store, reviews)
    problems = []
    if reviews is not None and (reviews / "STOPPED.json").exists():
        problems.append(f"the verification is stopped (R32-1): see {reviews / 'STOPPED.json'}; escalate on #32")
    if max_replacements and used.retries >= RETRY_ALLOWANCE:
        problems.append(f"the retry allowance is used up: {used.describe()}")
    slots = definition.assignment.allocation
    needed = used.sessions + len(slots) + max_replacements + RESERVED_AFTER[experiment_id]
    if needed > SESSION_CAP:
        problems.append(
            f"this plan could need {len(slots) + max_replacements} sessions and the later steps {RESERVED_AFTER[experiment_id]}, "
            f"past the cap: {used.describe()}"
        )
    if problems:
        raise PlanRefused("; ".join(problems))
    conditions = yaml.safe_load((FIXTURE / "conditions.yaml").read_bytes())
    protected = _protected(read_refs, hash_archive)
    data: dict[str, Any] = {
        "schema_version": 1,
        "plan_id": plan_id,
        "authorization": AUTHORIZATION,
        "experiment": {"experiment_id": experiment_id, "definition_sha256": manifest.definition_sha256, "materials": dict(manifest.materials)},
        "slots": [{"order": s.order, "task": s.task, "arm": s.arm} for s in slots],
        "subject": {"repository": definition.baseline.repository, "baseline_commit": definition.baseline.commit},
        "budgets": {
            "trial_time_seconds": int(conditions["trial_time_seconds"]),
            "max_turns": int(conditions["trial_turns"]),
            "max_attempts": len(slots) + max_replacements,
            "max_replacements": max_replacements,
        },
        "protected": protected,
    }
    raw = b"# Made by readiness/tools/make_plan.py for #32. Review it before passing its digest to thingamajig run.\n"
    raw += yaml.safe_dump(data, sort_keys=False, width=1000).encode()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        plan = parse_run_plan(raw, digest).plan
    except RunPlanError as err:
        raise PlanRefused("; ".join(err.problems)) from err
    mismatch = plan_problems(plan, definition=definition, definition_sha256=manifest.definition_sha256, materials=dict(manifest.materials))
    if mismatch:
        raise PlanRefused("; ".join(mismatch))
    return raw


def _protected(read_refs: RefReader, hash_archive: ArchiveHasher) -> dict[str, Any]:
    spec = yaml.safe_load((FIXTURE / "protected.yaml").read_bytes())
    repositories = []
    for entry in spec["repositories"]:
        try:
            listed = read_refs(entry["url"])
        except OSError as err:
            raise PlanRefused(f"could not read refs of {entry['url']}: {err}") from err
        if entry.get("all_refs"):
            refs = dict(sorted(listed.items()))
        else:
            missing = [name for name in entry["refs"] if name not in listed]
            if missing:
                raise PlanRefused(f"{entry['url']} does not list {', '.join(missing)}")
            refs = {name: listed[name] for name in entry["refs"]}
        if not refs:
            raise PlanRefused(f"{entry['url']} lists no refs")
        repositories.append({"url": entry["url"], "exact": bool(entry.get("all_refs")), "refs": refs})
    archives = []
    for entry in spec["archives"]:
        try:
            actual = hash_archive(entry["url"])
        except OSError as err:
            raise PlanRefused(f"could not hash archive {entry['url']}: {err}") from err
        if actual != entry["sha256"]:
            raise PlanRefused(f"archive {entry['url']} has SHA-256 {actual}, expected {entry['sha256']}: protected history has changed")
        archives.append({"url": entry["url"], "sha256": entry["sha256"]})
    return {"repositories": repositories, "archives": archives}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True, help="the review records directory review.py writes")
    parser.add_argument("--experiment", required=True, choices=READINESS_EXPERIMENTS)
    parser.add_argument("--plan-id", required=True)
    parser.add_argument("--max-replacements", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.exists():
        print(f"error: {args.out} exists; a plan is never overwritten", file=sys.stderr)
        return 2
    try:
        store = EvidenceStore.open(args.store)
        raw = make_plan(store, args.reviews, args.experiment, args.plan_id, args.max_replacements)
    except (PlanRefused, EvidenceStoreError) as err:
        print(f"refused: {err}", file=sys.stderr)
        return 1
    with args.out.open("xb") as handle:
        handle.write(raw)
    print(f"wrote {args.out}")
    print(f"sha256 {hashlib.sha256(raw).hexdigest()}")
    print(usage(store, args.reviews).describe())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
