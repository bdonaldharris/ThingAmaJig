"""Treatment and task materials: hash verification and content equivalence.

Materials are files referenced by a definition, relative to the definition's
directory, and frozen by SHA-256 (#29 R1). The content-equivalence check
verifies by reconstruction that each progressive arm's foundation and modules,
in their declared order, reproduce the full arm's text byte for byte (#29 D3).
The module index and the phase-rule trigger are additional delivered material,
not part of the partition.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from thingamajig.definition import DefinitionError, LoadedDefinition, MaterialRef, Strategy

__all__ = ["check_content_equivalence", "read_material", "verify_materials"]


def read_material(base_dir: Path, ref: MaterialRef) -> bytes:
    """Read a material, refusing paths outside ``base_dir`` or a hash mismatch."""
    relative = Path(ref.path)
    if relative.is_absolute():
        raise DefinitionError([f"material path must be relative: {ref.path}"])
    root = base_dir.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise DefinitionError([f"material path leaves the definition's directory: {ref.path}"])
    try:
        content = path.read_bytes()
    except OSError as err:
        raise DefinitionError([f"material cannot be read: {ref.path} ({err.strerror})"]) from err
    actual = hashlib.sha256(content).hexdigest()
    if actual != ref.sha256:
        raise DefinitionError([f"material hash mismatch: {ref.path} is sha256 {actual}, definition says {ref.sha256}"])
    return content


def verify_materials(loaded: LoadedDefinition) -> dict[str, bytes]:
    """Read every referenced material, verify its hash, and check content equivalence.

    Returns the verified contents keyed by SHA-256. Raises ``DefinitionError``
    naming every problem found.
    """
    problems: list[str] = []
    contents: dict[str, bytes] = {}
    for where, ref in loaded.definition.material_refs().items():
        try:
            contents[ref.sha256] = read_material(loaded.base_dir, ref)
        except DefinitionError as err:
            problems += [f"{where}: {p}" for p in err.problems]
    if problems:
        raise DefinitionError(problems)
    check_content_equivalence(loaded, contents)
    return contents


def check_content_equivalence(loaded: LoadedDefinition, contents: dict[str, bytes]) -> None:
    """Check each progressive arm reconstructs the full arm's text exactly.

    ``contents`` maps SHA-256 to verified material bytes.
    """
    definition = loaded.definition
    full_ref = definition.arm(Strategy.FULL).full_text
    assert full_ref is not None  # guaranteed by the Arm contract
    full = contents[full_ref.sha256]
    problems: list[str] = []
    for strategy in (Strategy.AGENT_SELECTED, Strategy.RULE_BASED):
        arm = definition.arm(strategy)
        assert arm.foundation is not None and arm.modules is not None
        parts = [contents[arm.foundation.sha256], *(contents[m.material.sha256] for m in arm.modules)]
        rebuilt = b"".join(parts)
        if rebuilt != full:
            problems.append(f"arm {arm.id}: foundation and modules do not reconstruct the full text ({_difference(rebuilt, full)})")
    if problems:
        raise DefinitionError(problems)


def _difference(rebuilt: bytes, full: bytes) -> str:
    offset = next((i for i, (a, b) in enumerate(zip(rebuilt, full)) if a != b), min(len(rebuilt), len(full)))
    return f"first difference at byte {offset}; reconstructed {len(rebuilt)} bytes, full text {len(full)} bytes"
