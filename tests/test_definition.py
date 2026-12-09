from pathlib import Path

import pytest

from thingamajig.definition import DefinitionError, Strategy, load_definition, parse_definition
from thingamajig.materials import verify_materials


def test_valid_definition_loads_with_its_exact_bytes(definition_files) -> None:
    path = definition_files.write()
    loaded = load_definition(path)

    assert loaded.raw == path.read_bytes()
    assert loaded.definition.arm(Strategy.RULE_BASED).id == "C"
    assert len(verify_materials(loaded)) == 11


@pytest.mark.parametrize(
    ("field", "named"),
    [
        ("baseline", "missing required baseline: baseline"),
        ("treatments", "missing required treatment: treatments"),
        ("assignment", "missing required assignment: assignment"),
        ("quality_criteria", "missing required quality criterion: quality_criteria"),
    ],
)
def test_missing_required_condition_is_rejected_by_name(definition_files, field, named) -> None:
    data = definition_files.data()
    del data[field]

    with pytest.raises(DefinitionError) as caught:
        load_definition(definition_files.write(data))

    assert named in caught.value.problems


def test_missing_treatment_arm_is_rejected_by_name(definition_files) -> None:
    data = definition_files.data()
    data["treatments"] = [arm for arm in data["treatments"] if arm["strategy"] != "rule_based"]

    with pytest.raises(DefinitionError, match="exactly one rule_based arm"):
        load_definition(definition_files.write(data))


def test_empty_quality_criterion_and_allocation_are_rejected(definition_files) -> None:
    data = definition_files.data()
    data["quality_criteria"]["critical_gates"] = []
    data["assignment"]["allocation"] = []

    with pytest.raises(DefinitionError) as caught:
        load_definition(definition_files.write(data))

    joined = "\n".join(caught.value.problems)
    assert "quality_criteria.critical_gates" in joined
    assert "assignment.allocation" in joined


def test_absent_optional_condition_must_be_written_explicitly(definition_files) -> None:
    data = definition_files.data()
    del data["tasks"][0]["clarifications"]

    with pytest.raises(DefinitionError, match="missing required field: tasks.0.clarifications"):
        load_definition(definition_files.write(data))


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("assignment", "seed"), "20261209"),
        (("quality_criteria", "margins", "failure_ratio"), "1.5"),
        (("conditions", "budget", "time_seconds"), 3600.0),
        (("conditions", "agent_runtime", "version"), 1.0),
        (("conditions", "settings", "effort"), True),
    ],
    ids=["string-for-int", "string-for-float", "float-for-int", "float-for-string", "bool-for-string"],
)
def test_wrong_types_are_rejected_not_coerced(definition_files, path, value) -> None:
    data = definition_files.data()
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value

    with pytest.raises(DefinitionError, match=".".join(path)):
        load_definition(definition_files.write(data))


def test_unknown_fields_are_rejected(definition_files) -> None:
    data = definition_files.data()
    data["notes"] = "extra"

    with pytest.raises(DefinitionError, match="notes"):
        load_definition(definition_files.write(data))


def test_unsafe_yaml_tag_is_rejected(tmp_path: Path) -> None:
    raw = b"schema_version: !!python/object/apply:os.system ['echo unsafe']\n"

    with pytest.raises(DefinitionError, match="not safe, valid YAML"):
        parse_definition(raw, tmp_path)


def test_non_mapping_yaml_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(DefinitionError, match="must be a YAML mapping"):
        parse_definition(b"- a list\n", tmp_path)


def test_phase_rule_must_group_every_module_once(definition_files) -> None:
    data = definition_files.data()
    data["treatments"][2]["phase_rule"]["phases"] = [{"name": "plan", "modules": ["plan", "ghost"]}]

    with pytest.raises(DefinitionError) as caught:
        load_definition(definition_files.write(data))

    joined = "\n".join(caught.value.problems)
    assert "unknown modules: ghost" in joined
    assert "in no phase: build" in joined


def test_progressive_arms_must_share_foundation_and_index(definition_files) -> None:
    data = definition_files.data()
    data["treatments"][2] = {**data["treatments"][2], "index": definition_files.material("other.md", b"other\n")}

    with pytest.raises(DefinitionError, match="share the same index"):
        load_definition(definition_files.write(data))


def test_allocation_must_name_known_tasks_and_arms_in_order(definition_files) -> None:
    data = definition_files.data()
    data["assignment"]["allocation"] = [
        {"order": 1, "task": "testbed-99", "arm": "A"},
        {"order": 3, "task": "testbed-14", "arm": "Z"},
    ]

    with pytest.raises(DefinitionError) as caught:
        load_definition(definition_files.write(data))

    joined = "\n".join(caught.value.problems)
    assert "unknown task 'testbed-99'" in joined
    assert "unknown arm 'Z'" in joined
    assert "without gaps or repeats" in joined


@pytest.mark.parametrize(
    ("yaml_fragment", "message"),
    [
        ("question: 2026-12-09", "question: date values are not allowed; quote the value as a string"),
        ("seed: .inf", "must be a finite number"),
        ("1: one", "mapping keys must be strings, found 1"),
    ],
    ids=["unquoted-date", "infinite-number", "integer-key"],
)
def test_yaml_values_json_cannot_carry_are_rejected(tmp_path: Path, yaml_fragment: str, message: str) -> None:
    with pytest.raises(DefinitionError, match=message):
        parse_definition(yaml_fragment.encode() + b"\n", tmp_path)


def test_duplicate_yaml_key_is_rejected_not_overwritten(tmp_path: Path) -> None:
    raw = b"assignment:\n  seed: 1\n  seed: 20261209\n"

    with pytest.raises(DefinitionError, match="found duplicate key 'seed'"):
        parse_definition(raw, tmp_path)


def test_yaml_anchors_and_aliases_still_load(definition_files) -> None:
    raw = definition_files.write().read_bytes()

    assert b"&id" in raw and b"*id" in raw
    load_definition(definition_files.directory / "definition.yaml")
