"""Build the #32 readiness fixture: the baseline snapshot, the full-arm text and both experiment definitions.

Synthetic, non-research harness material (#32 R32-5). Every output is derived deterministically from the sources
under ``readiness/fixture``, so a reviewer can rebuild it and compare:

    python3 readiness/tools/build_fixture.py           write the outputs
    python3 readiness/tools/build_fixture.py --check   rebuild in memory and report any difference; writes nothing

Outputs, relative to ``readiness/fixture``:

- ``baseline.tar``: the baseline project as a plain tar archive with fixed metadata. It holds no ``.git``, so it
  carries no remote.
- ``full.md``: the full arm's text, the foundation followed by the modules in their declared order, so the
  progressive arms reconstruct it byte for byte (#29 D3).
- ``readiness-adapter-demo.yaml`` and ``readiness-end-to-end.yaml``: the two experiment definitions.

The baseline commit and the skill revision are Git commit IDs computed from the sources with a fixed author,
date and message. They are reproducible with Git itself (``git commit-tree``), but no repository holding them is
published: the definitions say so. Building needs ``git`` and PyYAML.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import random
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

import yaml

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"
TASK_ID = "readiness-top-words"
AUTHORIZATION = "https://github.com/bdonaldharris/ThingAmaJig/issues/32#issuecomment-7708897889"
MODULES = ("plan", "build")
_GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "ThingAmaJig readiness fixture",
    "GIT_AUTHOR_EMAIL": "readiness@thingamajig.invalid",
    "GIT_AUTHOR_DATE": "2026-12-14T00:00:00+00:00",
    "GIT_COMMITTER_NAME": "ThingAmaJig readiness fixture",
    "GIT_COMMITTER_EMAIL": "readiness@thingamajig.invalid",
    "GIT_COMMITTER_DATE": "2026-12-14T00:00:00+00:00",
}


def source_files(root: Path) -> list[Path]:
    """The files under ``root``, sorted, without caches."""
    found = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            found.append(path)
    return found


def tar_bytes(root: Path) -> bytes:
    """A plain tar of ``root``'s files and directories with fixed metadata, in sorted order."""
    files = source_files(root)
    directories = sorted({p.relative_to(root).parent for p in files} - {Path(".")})
    for directory in list(directories):
        directories += [parent for parent in directory.parents if parent != Path(".") and parent not in directories]
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for directory in sorted(set(directories)):
            info = tarfile.TarInfo(directory.as_posix())
            info.type, info.mode = tarfile.DIRTYPE, 0o755
            tar.addfile(_fixed(info))
        for path in files:
            content = path.read_bytes()
            info = tarfile.TarInfo(path.relative_to(root).as_posix())
            info.size, info.mode = len(content), 0o644
            tar.addfile(_fixed(info), io.BytesIO(content))
    return out.getvalue()


def _fixed(info: tarfile.TarInfo) -> tarfile.TarInfo:
    info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
    return info


def commit_id(root: Path, message: str) -> str:
    """The Git commit ID of ``root``'s files as one root commit, with the fixed identity, date and message."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        for path in source_files(root):
            target = repo / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
            target.chmod(0o644)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1", **_GIT_IDENTITY}

        def git(*args: str) -> str:
            return subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True).stdout.strip()

        git("init", "-q", "--object-format=sha1")
        git("-c", "core.autocrlf=false", "-c", "core.fileMode=true", "add", "-A")
        tree = git("write-tree")
        return git("commit-tree", tree, "-m", message)


def material(relative: str, content: bytes) -> dict[str, str]:
    return {"path": relative, "sha256": hashlib.sha256(content).hexdigest()}


def build() -> dict[str, bytes]:
    """Every output, keyed by its path relative to the fixture directory."""
    conditions = yaml.safe_load((FIXTURE / "conditions.yaml").read_bytes())
    skill = FIXTURE / "skill"
    foundation = (skill / "foundation.md").read_bytes()
    modules = {m: (skill / f"module-{m}.md").read_bytes() for m in MODULES}
    full = foundation + b"".join(modules[m] for m in MODULES)
    baseline = tar_bytes(FIXTURE / "baseline")
    outputs: dict[str, bytes] = {"baseline.tar": baseline, "full.md": full}
    contents = {**{f"skill/{p.name}": p.read_bytes() for p in source_files(skill)}, **{f"task/{p.name}": p.read_bytes() for p in source_files(FIXTURE / "task")}}
    contents.update(outputs)

    def ref(relative: str) -> dict[str, str]:
        return material(relative, contents[relative])

    common = _definition_common(conditions, ref, baseline_commit=commit_id(FIXTURE / "baseline", "tally baseline (synthetic, #32)"))
    common["source"] = {
        "repository": "synthetic: ThingAmaJig readiness/fixture/skill (not published; commit computed by readiness/tools/build_fixture.py)",
        "revision": commit_id(skill, "Tally Practice skill (synthetic, #32)"),
    }
    demo_allocation = [{"order": 1, "task": TASK_ID, "arm": "B"}, {"order": 2, "task": TASK_ID, "arm": "C"}]
    arms = ["A", "B", "C"]
    random.Random(conditions["end_to_end_seed"]).shuffle(arms)
    e2e_allocation = [{"order": i + 1, "task": TASK_ID, "arm": arm} for i, arm in enumerate(arms)]
    outputs["readiness-adapter-demo.yaml"] = _yaml(
        _definition(
            common,
            "readiness-adapter-demo",
            "Harness readiness verification, step 1 (#32 R32-1): does the Claude Code adapter work against a real runtime "
            "(#41 AC1)? Not a research question: no result is experimental evidence.",
            demo_allocation,
            seed=0,
        )
    )
    outputs["readiness-end-to-end.yaml"] = _yaml(
        _definition(
            common,
            "readiness-end-to-end",
            "Harness readiness verification, step 2 (#32 R32-1): does one reference flow run end to end, through checks, "
            "evaluation and both interfaces? Not a research question: no result is experimental evidence.",
            e2e_allocation,
            seed=conditions["end_to_end_seed"],
        )
    )
    return outputs


def _definition_common(conditions: dict[str, Any], ref: Any, *, baseline_commit: str) -> dict[str, Any]:
    progressive = {
        "full_text": None,
        "foundation": ref("skill/foundation.md"),
        "index": ref("skill/index.md"),
        "modules": [{"id": m, "material": ref(f"skill/module-{m}.md")} for m in MODULES],
    }
    return {
        "estimands": [
            {"id": "P1", "role": "primary", "description": "Not estimated: harness readiness verification only (#32 R32-1)."},
            {"id": "P2", "role": "primary", "description": "Not estimated: harness readiness verification only (#32 R32-1)."},
        ],
        "analysis_plan": {"reference": f"No analysis: readiness verification makes no comparison ({AUTHORIZATION})"},
        "baseline": {
            "repository": "synthetic: ThingAmaJig readiness/fixture/baseline (not published; commit computed by readiness/tools/build_fixture.py)",
            "commit": baseline_commit,
            "fixture": ref("baseline.tar"),
        },
        "treatments": [
            {"id": "A", "strategy": "full", "full_text": ref("full.md"), "foundation": None, "index": None, "modules": None, "phase_rule": None},
            {"id": "B", "strategy": "agent_selected", **progressive, "phase_rule": None},
            {
                "id": "C",
                "strategy": "rule_based",
                **progressive,
                "phase_rule": {"phases": [{"name": m, "modules": [m]} for m in MODULES], "trigger": ref("skill/trigger.md")},
            },
        ],
        "tasks": [
            {
                "id": TASK_ID,
                "source": "synthetic: ThingAmaJig readiness/fixture/task (#32 R32-5); not Testbed #14 and not a #29 task",
                "task_text": ref("task/task.md"),
                "acceptance_criteria": ref("task/acceptance-criteria.md"),
                "clarifications": None,
                "check_suite": ref("task/check-suite.sh"),
                "rubric": ref("task/rubric.md"),
            }
        ],
        "quality_criteria": {
            "dimensions": ["functional_correctness", "tests_and_documentation", "scope_and_isolation", "evidence_and_role_boundaries"],
            "critical_gates": ["functional_correctness", "scope_and_isolation"],
            "margins": {"failure_ratio": 1.5, "absolute_ceiling": 0.05},
            "multiplicity": {"method": "bonferroni", "alpha_one_sided": 0.025},
            "decision_rule": "Not applied: readiness verification makes no comparison and no non-inferiority decision (#32 R32-1).",
        },
        "conditions": {
            "agent_runtime": {"name": "claude-code", "version": conditions["claude_code_version"]},
            "model": {"identifier": conditions["model"], "revision": {"unavailable": "Claude Code reports the model name, not a revision"}},
            "settings": {"isolation_flags": "--bare", "permissions": "only the listed tools, through --allowedTools"},
            "budget": {"time_seconds": conditions["trial_time_seconds"], "turns": conditions["trial_turns"]},
            "tool_permissions": list(conditions["tool_permissions"]),
            "environment": {
                "operating_system": conditions["operating_system"],
                "dependencies": {"python": conditions["python"], "claude-code": conditions["claude_code_version"]},
            },
        },
        "evaluators": [
            {"role": "checks", "name": "thingamajig-check-runner", "version": "0.1.0"},
            {"role": "reviewer", "name": "readiness-reviewer", "version": "1"},
        ],
    }


def _definition(common: dict[str, Any], experiment_id: str, question: str, allocation: list[dict[str, Any]], *, seed: int) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "experiment_id": experiment_id,
        # The contract allows only "A" or "B", and the one infrastructure retry (#32 R32-2) is defined only for
        # Stage A. This is not Stage A of #29: the readiness- identifiers and the question say so (#32 readiness report).
        "stage": "A",
        "question": question,
        "estimands": common["estimands"],
        "analysis_plan": common["analysis_plan"],
        "source": common["source"],
        "baseline": common["baseline"],
        "treatments": common["treatments"],
        "tasks": common["tasks"],
        "quality_criteria": common["quality_criteria"],
        "assignment": {"method": "randomized_within_task_block", "seed": seed, "allocation": allocation},
        "conditions": common["conditions"],
        "evaluators": common["evaluators"],
    }


def _yaml(data: dict[str, Any]) -> bytes:
    header = b"# Generated by readiness/tools/build_fixture.py from readiness/fixture. Do not edit; rebuild.\n"
    return header + yaml.safe_dump(data, sort_keys=False, width=1000, allow_unicode=False).encode()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report differences from the committed outputs; write nothing")
    args = parser.parse_args(argv)
    if shutil.which("git") is None:
        print("error: git is required to compute the pinned commit IDs", file=sys.stderr)
        return 2
    outputs = build()
    differing = [name for name, content in outputs.items() if not (FIXTURE / name).is_file() or (FIXTURE / name).read_bytes() != content]
    if args.check:
        for name in differing:
            print(f"differs from a fresh build: readiness/fixture/{name}", file=sys.stderr)
        return 1 if differing else 0
    for name in differing:
        (FIXTURE / name).write_bytes(outputs[name])
        print(f"wrote readiness/fixture/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
