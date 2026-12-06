from importlib.metadata import version

from thingamajig.core import project_info


def test_project_info_exposes_installed_version_and_scaffold_status() -> None:
    info = project_info()

    assert info.version == version("thingamajig")
    assert "not implemented" in info.status
    assert info.domains
