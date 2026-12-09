import pytest

from thingamajig.definition import DefinitionError, load_definition
from thingamajig.materials import verify_materials


def test_partitioning_materials_pass_the_equivalence_check(definition_files) -> None:
    verify_materials(load_definition(definition_files.write()))


def test_non_partitioning_materials_fail_naming_the_difference(definition_files) -> None:
    data = definition_files.data()
    data["treatments"][1]["modules"] = list(reversed(data["treatments"][1]["modules"]))

    with pytest.raises(DefinitionError) as caught:
        verify_materials(load_definition(definition_files.write(data)))

    (problem,) = caught.value.problems
    assert problem.startswith("arm B: foundation and modules do not reconstruct the full text")
    assert "first difference at byte 23" in problem


def test_missing_module_content_fails_the_equivalence_check(definition_files) -> None:
    data = definition_files.data()
    for arm in data["treatments"][1:]:
        arm["modules"] = arm["modules"][:1]
    data["treatments"][2]["phase_rule"]["phases"] = [{"name": "plan", "modules": ["plan"]}]

    with pytest.raises(DefinitionError) as caught:
        verify_materials(load_definition(definition_files.write(data)))

    assert [p.split(":")[0] for p in caught.value.problems] == ["arm B", "arm C"]
    assert "reconstructed 41 bytes, full text 64 bytes" in caught.value.problems[0]


def test_material_hash_mismatch_is_rejected(definition_files) -> None:
    path = definition_files.write()
    (definition_files.directory / "rubric.md").write_bytes(b"Changed rubric.\n")

    with pytest.raises(DefinitionError, match="tasks.testbed-14.rubric: material hash mismatch: rubric.md"):
        verify_materials(load_definition(path))


@pytest.mark.parametrize("bad_path", ["/etc/hosts", "../outside.md"])
def test_material_paths_cannot_leave_the_definition_directory(definition_files, bad_path) -> None:
    (definition_files.directory.parent / "outside.md").write_bytes(b"x")
    data = definition_files.data()
    data["tasks"][0]["rubric"]["path"] = bad_path

    with pytest.raises(DefinitionError, match="tasks.testbed-14.rubric: material path"):
        verify_materials(load_definition(definition_files.write(data)))


def test_missing_material_file_is_reported(definition_files) -> None:
    path = definition_files.write()
    (definition_files.directory / "checks.sh").unlink()

    with pytest.raises(DefinitionError, match="tasks.testbed-14.check_suite: material cannot be read: checks.sh"):
        verify_materials(load_definition(path))
