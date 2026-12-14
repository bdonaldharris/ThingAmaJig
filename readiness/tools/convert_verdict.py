"""Turn one #32 reviewer pass's raw output into the verdict file ``thingamajig eval verdict`` takes (R32-8).

    python3 readiness/tools/convert_verdict.py --reviews REVIEWS --label LABEL --pass blinded|evidence_role

It reads ``REVIEWS/LABEL/<pass>.json`` and the raw output that record names, and writes
``REVIEWS/LABEL/<pass>.verdict.yaml`` next to them, never over an existing file. Then:

    thingamajig eval verdict --store STORE EXPERIMENT LABEL --pass PASS --input REVIEWS/LABEL/<pass>.verdict.yaml

The conversion changes no judgment and invents nothing. The reviewer's reply must end with exactly one fenced
JSON block naming exactly the pass's dimensions, each ``pass``, ``fail`` or ``unknown``, with a rationale (and,
for the evidence/role pass, the leakage it saw). Anything else refuses the conversion: the raw output is kept and
the gap is reported, never filled. After writing, the file is parsed with the engine's own input contract and
compared once more with the raw output; a mismatch removes the file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from thingamajig.evaluation import PASS_DIMENSIONS, PassKind
from thingamajig.inputs import InputError, VerdictEntry, parse_yaml_contract

EVALUATOR = {"role": "reviewer", "name": "readiness-reviewer", "version": "1"}
FENCE = re.compile(r"```json[ \t]*\n(.*?)\n```", re.DOTALL)
VERDICTS = {"pass", "fail", "unknown"}
ACCESS = (
    "Only this packet's files, given in the prompt. Every Claude Code tool was disabled (--tools \"\"), with no MCP "
    "server, under --bare. The session ran as the dedicated reviewer OS user, in a directory holding only this "
    "label's packet and session state. Before the session, that user was verified unable to read the evidence store, "
    "the runtime and workspace roots, the host's protected paths, the run plans, the review records, every exported "
    "packet and the checkout's fixture with its treatment materials, and to hold no other label's packet or session; "
    "the pass record lists what was checked (#32 R32-9, R32-12). The OS user is a separation, not a sandbox: the "
    "session had network access."
)
DEPENDENCIES = (
    "Same Claude Code runtime version and API account as the trial agents; a different model where conditions.yaml "
    "names one. No shared session, workspace, file or memory with any trial (#32 R32-8, R32-9)."
)


class ConversionRefused(Exception):
    pass


def reply_text(raw: bytes) -> str:
    """The reviewer's final reply: the text of the result event."""
    results = []
    for line in raw.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            results.append(event)
    if len(results) != 1:
        raise ConversionRefused(f"the raw output has {len(results)} result events, not one")
    result = results[0]
    if result.get("subtype") != "success" or result.get("is_error"):
        raise ConversionRefused(f"the session did not succeed: {result.get('subtype')!r}")
    text = result.get("result")
    if not isinstance(text, str) or not text.strip():
        raise ConversionRefused("the result event has no reply text")
    return text


def judgment(text: str, pass_kind: PassKind) -> dict[str, Any]:
    """The reviewer's judgment, exactly as written. Refuses anything incomplete or extra."""
    blocks = FENCE.findall(text)
    if len(blocks) != 1:
        raise ConversionRefused(f"the reply has {len(blocks)} fenced JSON blocks, not exactly one")
    if text[text.rindex("```") + 3 :].strip():
        raise ConversionRefused("the reply continues after its JSON block")
    try:
        data = json.loads(blocks[0])
    except ValueError as err:
        raise ConversionRefused(f"the JSON block is not valid JSON: {err}") from err
    expected_keys = {"verdicts", "rationale"} | ({"leakage"} if pass_kind == "evidence_role" else set())
    if not isinstance(data, dict) or set(data) != expected_keys:
        raise ConversionRefused(f"the JSON block must have exactly {sorted(expected_keys)}")
    verdicts = data["verdicts"]
    dimensions = {d.value for d in PASS_DIMENSIONS[pass_kind]}
    if not isinstance(verdicts, dict) or set(verdicts) != dimensions:
        raise ConversionRefused(f"the verdicts must name exactly {sorted(dimensions)}")
    bad = {k: v for k, v in verdicts.items() if v not in VERDICTS}
    if bad:
        raise ConversionRefused(f"verdicts must be pass, fail or unknown: {bad}")
    for name in expected_keys - {"verdicts"}:
        if not isinstance(data[name], str) or not data[name].strip():
            raise ConversionRefused(f"{name} must be non-empty text")
    return data


def convert(reviews: Path, label: str, pass_kind: PassKind) -> Path:
    records = reviews / label
    session = json.loads((records / "session.json").read_text())
    record = json.loads((records / f"{pass_kind}.json").read_text())
    if record.get("pass") != pass_kind or record.get("label") != label:
        raise ConversionRefused("the pass record does not match the label and pass")
    if not record.get("succeeded") or record.get("problems"):
        raise ConversionRefused(f"the pass did not succeed: {record.get('problems')}")
    checked = record.get("containment") or {}
    if not (checked.get("before") or {}).get("denied_paths_verified") or not (checked.get("after") or {}).get("verified"):
        raise ConversionRefused("the pass record does not show the containment checks the access statement claims")
    raw_path = records / record["raw_output"]
    raw = raw_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["raw_output_sha256"]:
        raise ConversionRefused("the raw output changed since the pass recorded it")
    data = judgment(reply_text(raw), pass_kind)
    init = record["init"]
    limits = ["The reviewer is a Claude Code session on the same API account as the trial agents (#32 R32-8)."]
    if pass_kind == "evidence_role":
        limits.append("Scored in the same reviewer session as the blinded pass, after all three blinded verdicts were recorded (#32 R32-7).")
        limits.append(f"Leakage the reviewer reported: {data['leakage']}")
    entry = {
        "schema_version": 1,
        "reviewer": {
            "evaluator": EVALUATOR,
            "identity": f"Claude Code session {session['session_id']}, run as OS user {session['reviewer_user']}",
            "model": str(init["model"]),
            "model_version": f"model revision unavailable; Claude Code {init['claude_code_version']}",
            "instructions_sha256": record["instructions_sha256"],
            "access": ACCESS,
            "dependencies": DEPENDENCIES,
        },
        "verdicts": data["verdicts"],
        "rationale": data["rationale"],
        "raw_output": record["raw_output"],
        "blinding_limits": limits,
    }
    out = records / f"{pass_kind}.verdict.yaml"
    content = yaml.safe_dump(entry, sort_keys=False, width=1000).encode()
    with out.open("xb") as handle:
        handle.write(content)
    try:
        written = parse_yaml_contract(out.read_bytes(), VerdictEntry)
        again = judgment(reply_text(raw_path.read_bytes()), pass_kind)
        same = {d.value: v for d, v in written.verdicts.items()} == again["verdicts"] and written.rationale == again["rationale"]
        if not same:
            raise ConversionRefused("the written verdict differs from the raw output")
    except (InputError, ConversionRefused) as err:
        out.unlink()
        raise ConversionRefused(f"the written verdict failed validation and was removed: {err}") from err
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--pass", dest="pass_kind", choices=("blinded", "evidence_role"), required=True)
    args = parser.parse_args(argv)
    try:
        out = convert(args.reviews, args.label, args.pass_kind)
    except (ConversionRefused, OSError, KeyError) as err:
        print(f"refused: {err}", file=sys.stderr)
        return 1
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
