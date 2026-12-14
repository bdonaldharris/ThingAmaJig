"""Files people author for the evaluation workflow, read for the CLI (#31 R31-4).

A reviewer's verdict, an audit finding, an adjudication and a packet's redactions are each written by a person
as a small YAML file. Each is parsed with the definition's strict safe loader and validated strictly (R30-2);
the engine's own models then validate the values again when they are recorded. A path inside a file is
relative to that file's directory. Nothing here records anything: the CLI passes the values to
``thingamajig.evaluation``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError

from thingamajig.definition import Dimension, _describe, _non_json_values, _StrictSafeLoader
from thingamajig.evaluation import RedactionInput, Reviewer, Verdict

__all__ = [
    "AdjudicationEntry",
    "AuditEntry",
    "InputError",
    "RedactionsEntry",
    "VerdictEntry",
    "load_entry",
    "parse_yaml_contract",
]

Text = Annotated[str, StringConstraints(min_length=1)]


class InputError(Exception):
    """An input file could not be read or is invalid. ``problems`` names each one."""

    def __init__(self, problems: list[str] | tuple[str, ...]) -> None:
        self.problems = tuple(problems)
        super().__init__("invalid input:\n" + "\n".join(f"- {p}" for p in self.problems))


class _Entry(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class VerdictEntry(_Entry):
    """A reviewer's initial verdict on one packet (#29 D9). ``raw_output`` names the file of the reviewer's output."""

    schema_version: Literal[1]
    reviewer: Reviewer
    verdicts: dict[Dimension, Verdict]
    rationale: Text
    raw_output: Text
    blinding_limits: list[Text] = []


class AuditEntry(_Entry):
    """A human auditor's verdicts on a label in the audit sample."""

    schema_version: Literal[1]
    auditor: Text
    verdicts: dict[Dimension, Verdict]
    rationale: Text


class AdjudicationEntry(_Entry):
    """A human adjudication of pending triggers (R42-5)."""

    schema_version: Literal[1]
    adjudicator: Text
    dispositions: dict[Dimension, Verdict]
    rationale: Text
    evidence: list[Text]
    leakage: list[Text] = []


class RedactionEntry(_Entry):
    file: Text
    replacement: Text
    redacted_by: Text
    note: Text


class RedactionsEntry(_Entry):
    """A person's redactions of a packet's files. ``replacement`` names the file holding the redacted content."""

    schema_version: Literal[1]
    redactions: list[RedactionEntry]


@dataclass(frozen=True)
class Loaded[M: BaseModel]:
    entry: M
    base_dir: Path

    def read(self, relative: str) -> bytes:
        path = self.base_dir / relative
        try:
            return path.read_bytes()
        except OSError as err:
            raise InputError([f"cannot read {path}: {err.strerror or err}"]) from err


def parse_yaml_contract[M: BaseModel](raw: bytes, model: type[M]) -> M:
    """Validate YAML bytes against a strict contract, naming every problem."""
    try:
        data = yaml.load(raw, Loader=_StrictSafeLoader)  # a SafeLoader subclass: plain data only
    except yaml.YAMLError as err:
        raise InputError([f"not safe, valid YAML: {err}"]) from err
    if not isinstance(data, dict):
        raise InputError(["the file must be a YAML mapping"])
    problems = _non_json_values(data, "")
    if problems:
        raise InputError(problems)
    try:
        return model.model_validate_json(json.dumps(data, allow_nan=False))
    except ValidationError as err:
        raise InputError(_describe(err)) from err


def load_entry[M: BaseModel](path: Path, model: type[M]) -> Loaded[M]:
    try:
        raw = path.read_bytes()
    except OSError as err:
        raise InputError([f"cannot read {path}: {err.strerror or err}"]) from err
    return Loaded(parse_yaml_contract(raw, model), path.parent)


def redactions(loaded: Loaded[RedactionsEntry]) -> dict[str, RedactionInput]:
    """The redactions as the engine takes them, one per packet file."""
    found: dict[str, RedactionInput] = {}
    for item in loaded.entry.redactions:
        if item.file in found:
            raise InputError([f"file {item.file} is redacted twice"])
        found[item.file] = RedactionInput(content=loaded.read(item.replacement), redacted_by=item.redacted_by, note=item.note)
    return found
