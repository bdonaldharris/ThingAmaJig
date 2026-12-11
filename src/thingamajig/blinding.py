"""Arm-cue detection for blinded review packets (#29 D9; #42 R42-6).

The engine never redacts. It finds the cues the definition itself supplies, so a
person can decide what to redact, and so whatever leakage remains is recorded.
Detection is a word match on known strings: it cannot find a cue it was not given,
such as a paraphrase, and a common word used as a module id will match ordinary
prose. A finding is evidence for a person to judge, not a verdict.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from thingamajig.definition import ExperimentDefinition, Strategy
from thingamajig.delivery import ENTER_PHASE, GET_MODULE

__all__ = ["MIN_ARM_ID_LENGTH", "Cue", "CueFinding", "find_cues", "known_cues"]

# An arm id shorter than this (such as "A") would match almost any text, so it is not a cue.
MIN_ARM_ID_LENGTH = 3

CueKind = Literal["module", "phase", "material", "strategy", "tool", "arm"]


@dataclass(frozen=True)
class Cue:
    text: str
    kind: CueKind


@dataclass(frozen=True)
class CueFinding:
    """A cue found in one packet file, and how many times it occurs."""

    file: str
    cue: str
    kind: CueKind
    count: int


def known_cues(definition: ExperimentDefinition) -> list[Cue]:
    """The arm cues the definition supplies: module ids, phase names, treatment material names,
    the progressive strategies' names, the delivery tools, and arm ids long enough to search for.
    """
    found: dict[str, Cue] = {}

    def add(text: str, kind: CueKind) -> None:
        if text and text.lower() not in found:
            found[text.lower()] = Cue(text, kind)

    for arm in definition.treatments:
        for module in arm.modules or ():
            add(module.id, "module")
            add(PurePosixPath(module.material.path).name, "material")
        if arm.phase_rule is not None:
            for phase in arm.phase_rule.phases:
                add(phase.name, "phase")
            add(PurePosixPath(arm.phase_rule.trigger.path).name, "material")
        for ref in (arm.full_text, arm.foundation, arm.index):
            if ref is not None:
                add(PurePosixPath(ref.path).name, "material")
        if len(arm.id) >= MIN_ARM_ID_LENGTH:
            add(arm.id, "arm")
    for strategy in (Strategy.AGENT_SELECTED, Strategy.RULE_BASED):
        add(strategy.value, "strategy")
    add(GET_MODULE, "tool")
    add(ENTER_PHASE, "tool")
    return sorted(found.values(), key=lambda c: (c.kind, c.text.lower()))


def find_cues(file: str, content: bytes, cues: list[Cue]) -> list[CueFinding]:
    """Each cue that occurs in ``content`` as a whole word, ignoring case."""
    text = content.decode("utf-8", errors="replace")
    findings: list[CueFinding] = []
    for cue in cues:
        pattern = r"(?<![A-Za-z0-9_])" + re.escape(cue.text) + r"(?![A-Za-z0-9_])"
        count = len(re.findall(pattern, text, flags=re.IGNORECASE))
        if count:
            findings.append(CueFinding(file=file, cue=cue.text, kind=cue.kind, count=count))
    return findings
