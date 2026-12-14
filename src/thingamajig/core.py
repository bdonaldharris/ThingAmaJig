"""Shared project information for the application interfaces."""

from dataclasses import dataclass
from importlib.metadata import version


@dataclass(frozen=True)
class ProjectInfo:
    name: str
    version: str
    status: str
    domains: tuple[str, ...]


def project_info() -> ProjectInfo:
    return ProjectInfo(
        name="ThingAmaJig",
        version=version("thingamajig"),
        status="Research harness: the CLI records and runs experiments; the Streamlit workbench inspects them.",
        domains=("Skill loading", "Orchestration", "Automation"),
    )
