"""The research workbench: read-only views of an evidence store (#31 R31-1).

The workbench validates definitions and shows runs, trials, evidence, evaluations and comparison eligibility.
It never starts or stops a run, takes the run lock or writes to the store: runs are started and stopped only
from the CLI (``thingamajig run``), so a refresh or a closed browser cannot affect one. Every value comes from
``thingamajig.views``, which the CLI shows too, and the store is read again on every rerun.

Launch with ``streamlit run streamlit_app.py -- --store PATH``, or enter the store's path on the page.
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

import streamlit as st

from thingamajig.core import project_info
from thingamajig.definition import DefinitionError
from thingamajig.evaluation import EvaluationError
from thingamajig.evidence import EvidenceStore, EvidenceStoreError
from thingamajig.views import (
    check_definition,
    evaluation_view,
    experiment_view,
    open_store,
    run_view,
    store_view,
    to_data,
    trial_view,
)

OWNERSHIP = (
    "This workbench only reads the evidence store. Runs are started, and stopped, only from the CLI"
    " (`thingamajig run`); refreshing or closing this page never affects a run."
)


def _store_argument() -> str:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--store", default="")
    known, _ = parser.parse_known_args(sys.argv[1:])
    return str(known.store)


def _text(value: Any) -> str:
    """A cell's text: nested values as compact JSON, absent values stated."""
    if value is None:
        return "—"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _table(rows: list[Any], columns: list[str] | None = None) -> None:
    data = [to_data(r) for r in rows]
    if not data:
        st.write("None recorded.")
        return
    keys = columns or list(data[0])
    st.table([{k: _text(row.get(k)) for k in keys} for row in data])


def _validate_section() -> None:
    st.header("Validate a definition")
    path = st.text_input("Definition file", key="definition")
    if not path:
        return
    result = check_definition(Path(path))
    if result.valid:
        st.success(f"Valid: experiment {result.experiment_id}, definition sha256 {result.sha256}. Nothing was recorded.")
    else:
        st.error("Invalid experiment definition. The engine names these problems:")
        for problem in result.problems:
            st.markdown(f"- {problem}")


def _runs_section(store: EvidenceStore) -> None:
    view = store_view(store)
    st.header("Experiments")
    _table(view.experiments)
    st.header("Runs")
    _table(view.runs, ["run_id", "experiment_id", "status", "stop_requested", "created_at", "last_event_at", "reason"])
    if not view.runs:
        return
    choice = st.selectbox("Run", [str(r.run_id) for r in view.runs], key="run")
    if choice is None:
        return
    run = run_view(store, uuid.UUID(choice))
    st.subheader(f"Run {run.run.run_id}")
    st.markdown(f"Status: **{run.run.status}**")
    if run.run.reason:
        st.markdown(f"Reason: {run.run.reason}")
    st.markdown("Stop requests (each trial's outcome is its state, below):")
    _table(run.stop_requests)
    st.markdown("Trials:")
    _table(run.trials, ["allocation_order", "trial_id", "task", "arm", "state", "replaces"])
    st.markdown("Events:")
    _table(run.events, ["seq", "at", "kind", "trial_id", "detail"])
    st.markdown("Run record:")
    st.json(to_data({k: getattr(run, k) for k in ("plan_sha256", "authorization", "authorization_basis", "isolation", "adapter")}))


def _experiment_section(store: EvidenceStore) -> None:
    experiments = [m.experiment_id for m in store.experiments()]
    if not experiments:
        return
    st.header("Evidence and comparisons")
    experiment_id = st.selectbox("Experiment", experiments, key="experiment")
    if experiment_id is None:
        return
    view = experiment_view(store, experiment_id)
    st.markdown(f"Stage {view.stage} ({view.label}); unblinding recorded: **{'yes' if view.unblinded else 'no'}**")
    st.subheader("Trials")
    _table(view.outcomes, ["allocation_order", "trial_id", "task", "arm", "state", "counted", "full_pass"])
    trial_ids = [str(t.trial_id) for t in view.trials]
    if trial_ids:
        trial_id = st.selectbox("Trial", trial_ids, key="trial")
        if trial_id is not None:
            _trial_section(store, experiment_id, uuid.UUID(trial_id))
    st.subheader("Comparison eligibility")
    st.caption("Contrasts are predeclared (#29 D7). A comparison is shown as withheld, with every reason, until its preconditions hold.")
    _table(view.comparisons)
    st.subheader("Per-arm summary")
    _table(view.arms)
    st.markdown(f"Pooled full pass: {_text(view.pooled_full_pass)}")
    st.subheader("Evaluation")
    evaluation = evaluation_view(store, experiment_id)
    if not evaluation.planned:
        st.write("No evaluation plan is recorded.")
    else:
        st.markdown(f"Plan by {evaluation.created_by}; audit size {evaluation.audit_size}; unblinding: {evaluation.unblinding or 'not recorded'}")
        _table(evaluation.labels)
        if evaluation.excluded:
            st.markdown("Excluded trials:")
            for item in evaluation.excluded:
                st.markdown(f"- {item}")


def _trial_section(store: EvidenceStore, experiment_id: str, trial_id: uuid.UUID) -> None:
    view = trial_view(store, experiment_id, trial_id)
    st.markdown(f"Trial `{view.trial.trial_id}`: state **{view.trial.state}**; full pass: {view.full_pass}; label: {view.label}")
    st.markdown("State history:")
    _table(view.trial.history)
    st.markdown("Measurements (each with its evidence class; unavailable values are never filled in):")
    _table(view.measurements)
    st.markdown(f"Guidance: {view.deliveries} delivery event(s); {view.initial_bytes} initial bytes; {view.delivered_bytes} delivered bytes")
    st.markdown("Deterministic checks:")
    _table(view.checks)
    st.markdown(f"Interventions: {_text(view.interventions)}")
    st.markdown(f"Verdicts: {_text(view.verdicts)}")
    st.markdown("Gaps:")
    for gap in view.gaps or ["none stated"]:
        st.markdown(f"- {gap}")
    st.markdown("Output:")
    st.json(to_data(view.output) if view.output is not None else {"output": "none captured"})


def main() -> None:
    info = project_info()
    st.set_page_config(page_title=info.name)
    st.title(info.name)
    st.write(f"Version: {info.version}")
    st.info(OWNERSHIP)
    _validate_section()
    st.header("Evidence store")
    path = st.text_input("Evidence store directory", value=_store_argument(), key="store")
    if not path:
        st.write("Enter an evidence store directory to inspect its runs and evidence.")
        return
    try:
        store = open_store(Path(path))
        _runs_section(store)
        _experiment_section(store)
    except (EvidenceStoreError, EvaluationError, DefinitionError) as err:
        st.error(f"The store could not be read: {err}")


main()
