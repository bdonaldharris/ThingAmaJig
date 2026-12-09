import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

FULL_TEXT = b"# Skill\nFoundation.\n## Plan\nPlan module.\n## Build\nBuild module.\n"
FOUNDATION = b"# Skill\nFoundation.\n"
MODULES = {"plan": b"## Plan\nPlan module.\n", "build": b"## Build\nBuild module.\n"}


class DefinitionFiles:
    """Writes a valid reference definition and its materials into a directory."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def material(self, name: str, content: bytes) -> dict[str, str]:
        (self.directory / name).write_bytes(content)
        return {"path": name, "sha256": hashlib.sha256(content).hexdigest()}

    def data(self) -> dict[str, Any]:
        m = self.material
        modules = [{"id": key, "material": m(f"module-{key}.md", content)} for key, content in MODULES.items()]
        progressive = {
            "full_text": None,
            "foundation": m("foundation.md", FOUNDATION),
            "index": m("index.md", b"Modules: plan, build\n"),
            "modules": modules,
        }
        return {
            "schema_version": 1,
            "experiment_id": "reference-stage-a",
            "stage": "A",
            "question": "Is progressive loading non-inferior to full loading?",
            "estimands": [
                {"id": "P1", "role": "primary", "description": "agent-selected minus full"},
                {"id": "P2", "role": "primary", "description": "rule-based minus full"},
            ],
            "analysis_plan": {"reference": "https://example.invalid/analysis-plan"},
            "source": {"repository": "builder-garage", "revision": "a" * 40},
            "baseline": {
                "repository": "builder-garage-testbed",
                "commit": "b" * 40,
                "fixture": m("fixture.tar", b"fixture bytes"),
            },
            "treatments": [
                {
                    "id": "A",
                    "strategy": "full",
                    "full_text": m("full.md", FULL_TEXT),
                    "foundation": None,
                    "index": None,
                    "modules": None,
                    "phase_rule": None,
                },
                {"id": "B", "strategy": "agent_selected", **progressive, "phase_rule": None},
                {
                    "id": "C",
                    "strategy": "rule_based",
                    **progressive,
                    "phase_rule": {
                        "phases": [{"name": "plan", "modules": ["plan"]}, {"name": "build", "modules": ["build"]}],
                        "trigger": m("trigger.md", b"Call enter_phase(name).\n"),
                    },
                },
            ],
            "tasks": [
                {
                    "id": "testbed-14",
                    "source": "https://example.invalid/testbed/issues/14",
                    "task_text": m("task.md", b"Task text.\n"),
                    "acceptance_criteria": m("criteria.md", b"Criteria.\n"),
                    "clarifications": None,
                    "check_suite": m("checks.sh", b"exit 0\n"),
                    "rubric": m("rubric.md", b"Rubric.\n"),
                }
            ],
            "quality_criteria": {
                "dimensions": [
                    "functional_correctness",
                    "tests_and_documentation",
                    "scope_and_isolation",
                    "evidence_and_role_boundaries",
                ],
                "critical_gates": ["functional_correctness", "scope_and_isolation"],
                "margins": {"failure_ratio": 1.5, "absolute_ceiling": 0.05},
                "multiplicity": {"method": "bonferroni", "alpha_one_sided": 0.025},
                "decision_rule": "UCB of failure ratio < 1.5 and LCB of difference > -0.05",
            },
            "assignment": {
                "method": "randomized_within_task_block",
                "seed": 20261209,
                "allocation": [
                    {"order": 1, "task": "testbed-14", "arm": "B"},
                    {"order": 2, "task": "testbed-14", "arm": "A"},
                    {"order": 3, "task": "testbed-14", "arm": "C"},
                ],
            },
            "conditions": {
                "agent_runtime": {"name": "agent-cli", "version": "1.0.0"},
                "model": {"identifier": "model-x", "revision": {"unavailable": "not exposed by the runtime"}},
                "settings": {"effort": "high"},
                "budget": {"time_seconds": 3600, "turns": None},
                "tool_permissions": ["read", "edit"],
                "environment": {"operating_system": "macOS 26", "dependencies": {"python": "3.12"}},
            },
            "evaluators": [{"role": "checks", "name": "check-runner", "version": "1"}],
        }

    def write(self, data: dict[str, Any] | None = None, name: str = "definition.yaml") -> Path:
        path = self.directory / name
        path.write_text(yaml.safe_dump(data if data is not None else self.data(), sort_keys=False))
        return path


@pytest.fixture
def definition_files(tmp_path: Path) -> DefinitionFiles:
    return DefinitionFiles(tmp_path / "definition")


@pytest.fixture
def write_definition(definition_files: DefinitionFiles) -> Callable[..., Path]:
    return definition_files.write
