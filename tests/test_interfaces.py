import subprocess
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

from thingamajig.core import project_info


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "thingamajig.cli", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_help_and_invalid_command() -> None:
    help_result = run_cli("--help")
    assert help_result.returncode == 0
    assert "info" in help_result.stdout
    assert "--version" in help_result.stdout

    invalid_result = run_cli("unknown")
    assert invalid_result.returncode != 0
    assert "invalid choice" in invalid_result.stderr


def test_cli_version_and_info_use_shared_metadata() -> None:
    info = project_info()
    version_result = run_cli("--version")
    info_result = run_cli("info")

    assert version_result.returncode == 0
    assert version_result.stdout.strip() == f"{info.name} {info.version}"
    assert info_result.returncode == 0
    assert f"{info.name} {info.version}" in info_result.stdout
    assert info.status in info_result.stdout
    assert all(domain in info_result.stdout for domain in info.domains)


def test_streamlit_landing_page_uses_shared_metadata() -> None:
    info = project_info()
    app_path = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    app = AppTest.from_file(str(app_path)).run()

    assert not app.exception
    assert app.title[0].value == info.name
    markdown = [element.value for element in app.markdown]
    assert f"Version: {info.version}" in markdown
    assert info.status in markdown
    assert all(f"- {domain}" in markdown for domain in info.domains)
    assert not app.button
