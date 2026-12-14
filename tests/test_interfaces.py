"""Both interfaces over the same engine and store (#31 AC1, AC3, AC5 to AC7, AC10).

The CLI runs as a real process here, with its real defaults; ``test_cli`` covers each command in-process. The
Streamlit app runs under AppTest against a store a fake-agent run wrote through the real engine, and against
stand-in views. A real browser check is recorded separately (see docs/interfaces.md).
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from conftest import DefinitionFiles
from streamlit.testing.v1 import AppTest
from test_runner import Harness as RunHarness

from thingamajig import views
from thingamajig.cli import Console, cli
from thingamajig.core import project_info

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def run_cli(*args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-m", "thingamajig.cli", *args], input=stdin, capture_output=True, text=True, check=False)


def cli_json(*args: str) -> Any:
    out, err = io.StringIO(), io.StringIO()
    assert cli([*args, "--json"], Console(stdout=out, stderr=err)) == 0, err.getvalue()
    return json.loads(out.getvalue())


def app(store: Path | None = None) -> AppTest:
    test = AppTest.from_file(APP, default_timeout=30).run()
    if store is not None:
        test.text_input(key="store").input(str(store)).run()
    assert not test.exception, test.exception
    return test


def texts(test: AppTest) -> str:
    """Everything the page shows as text, tables included."""
    parts = [m.value for m in test.markdown] + [e.value for e in test.error] + [s.value for s in test.success]
    parts += [t.value.to_csv() for t in test.table]
    parts += [str(j.value) for j in test.json]
    return "\n".join(str(p) for p in parts)


@pytest.fixture
def short_dir() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="tj-", dir="/tmp"))
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def recorded(tmp_path: Path, short_dir: Path, definition_files: DefinitionFiles, monkeypatch: pytest.MonkeyPatch) -> RunHarness:
    """A store holding one completed run of all three slots, written by the real engine with the fake agent."""
    harness = RunHarness(tmp_path, short_dir, definition_files, monkeypatch)
    summary = harness.run()
    assert summary.status == "completed"
    return harness


# The CLI as a process


def test_cli_help_version_and_info_use_shared_metadata() -> None:
    info = project_info()
    assert run_cli("--version").stdout.strip() == f"{info.name} {info.version}"
    result = run_cli("info")
    assert result.returncode == 0 and info.status in result.stdout
    assert run_cli("unknown").returncode == 2


def test_cli_run_refuses_without_a_terminal(recorded: RunHarness, tmp_path: Path) -> None:
    plan, digest = recorded.plan((1,))
    host = tmp_path / "host.yaml"
    host.write_text(
        "schema_version: 1\ni2_user: tj-agent\ni2_uid: 4242\nrun_group: 20\nworkspaces_root: /w\nruntime_root: /r\n"
        "launcher_path: /l\nrelay_python: /p\nrelay_path: /m\nagent_executable: /a\n"
    )
    runs = recorded.store.runs()
    result = run_cli("run", "--store", str(recorded.store.root), "--host", str(host), "--plan", str(plan), "--sha256", digest, "--yes", stdin="start\n")
    assert result.returncode == 1
    assert "needs an interactive terminal" in result.stderr
    assert recorded.store.runs() == runs


# The workbench


def test_the_workbench_states_its_ownership_and_has_no_controls_that_act() -> None:
    test = app()
    info = project_info()
    assert test.title[0].value == info.name
    assert "Runs are started, and stopped, only from the CLI" in test.info[0].value
    assert not test.button
    assert "Enter an evidence store directory" in texts(test)


def test_an_invalid_definition_is_rejected_with_the_engines_error(definition_files: DefinitionFiles) -> None:
    data = definition_files.data()
    del data["baseline"]
    test = app()
    test.text_input(key="definition").input(str(definition_files.write(data))).run()
    assert "Invalid experiment definition" in test.error[0].value
    assert "missing required baseline" in texts(test)
    test.text_input(key="definition").input(str(definition_files.write())).run()
    assert "Valid: experiment reference-stage-a" in test.success[0].value
    assert "Nothing was recorded" in test.success[0].value


def test_a_path_that_is_not_a_store_is_shown_as_an_error(tmp_path: Path) -> None:
    test = app(tmp_path / "nowhere")
    assert "could not be read" in test.error[0].value


def test_both_interfaces_report_the_same_run_trials_events_and_assessment(recorded: RunHarness) -> None:
    store = recorded.store.root
    run_id = str(recorded.store.runs()[0].run_id)
    experiment = recorded.manifest.experiment_id
    run = cli_json("status", "--store", str(store), run_id)
    compare = cli_json("compare", "--store", str(store), experiment)

    test = app(store)
    assert test.selectbox(key="run").value == run_id
    shown = texts(test)
    assert f"Run {run_id}" in [h.value for h in test.subheader]
    assert f"Status: **{run['run']['status']}**" in shown
    for trial in run["trials"]:
        assert trial["trial_id"] in shown and trial["state"] in shown
    events = test.table[3].value  # stop requests, trials, then events
    assert list(events["kind"]) == [e["kind"] for e in run["events"]]
    assert list(events["seq"].astype(int)) == [e["seq"] for e in run["events"]]
    for comparison in compare["comparisons"]:
        for reason in comparison["reasons"]:
            assert reason in shown
    assert f"Pooled full pass: {compare['pooled_full_pass']}" in shown
    assert not test.button


def test_the_workbench_shows_a_trials_evidence_with_its_classes_and_withholds_the_label(recorded: RunHarness) -> None:
    experiment = recorded.manifest.experiment_id
    trial = recorded.store.trials(experiment)[0]
    view = cli_json("trial", "--store", str(recorded.store.root), experiment, str(trial.trial_id))
    test = app(recorded.store.root)
    test.selectbox(key="trial").select(str(trial.trial_id)).run()
    shown = texts(test)
    assert f"Trial `{trial.trial_id}`: state **{view['trial']['state']}**" in shown
    assert f"label: {views.WITHHELD}" in shown
    for measurement in view["measurements"]:
        assert measurement["name"] in shown and measurement["evidence_class"] in shown
    for gap in view["gaps"]:
        assert gap in shown


def test_a_reload_shows_the_same_recorded_state(recorded: RunHarness) -> None:
    first = texts(app(recorded.store.root))
    second = texts(app(recorded.store.root))
    assert first == second


# Stand-in views: what the workbench does with states the fake run does not produce


def _row(status: str, reason: str | None, stop: bool) -> views.RunRow:
    now = datetime(2026, 12, 14, tzinfo=UTC)
    return views.RunRow(uuid.UUID(int=1), "reference-stage-a", "plan", now, status, reason, stop, now)


@pytest.mark.parametrize(
    ("status", "reason"),
    [("halted", "a trial's stop could not be confirmed"), ("unknown", views.UNKNOWN_STATUS), ("cancelled", "cancelled")],
)
def test_a_run_that_did_not_complete_is_shown_as_it_was_recorded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, status: str, reason: str) -> None:
    now = datetime(2026, 12, 14, tzinfo=UTC)
    row = _row(status, reason, stop=status == "cancelled")
    stops = [views.StopRequest(now, uuid.UUID(int=2), "trial: cancelled")] if status == "cancelled" else []
    trial = views.TrialRow(uuid.UUID(int=2), 1, "testbed-14", "B", "interrupted" if status == "halted" else "cancelled", None, [])
    run = views.RunView(row, "f" * 64, "auth", "operator-assertion", {}, {}, [], stops, [trial])
    monkeypatch.setattr(views, "open_store", lambda path: _EmptyStore())
    monkeypatch.setattr(views, "store_view", lambda store: views.StoreView(str(tmp_path), [], [row]))
    monkeypatch.setattr(views, "run_view", lambda store, run_id: run)
    test = app(tmp_path)
    shown = texts(test)
    assert f"Status: **{status}**" in shown and reason in shown
    assert "completed" not in shown
    assert trial.state in shown
    if stops:
        assert "trial: cancelled" in shown


class _EmptyStore:
    def experiments(self) -> list[Any]:
        return []
