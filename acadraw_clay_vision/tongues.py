"""Read-only bridge to Clay's canonical Six Sacred Tongues implementation.

This module deliberately imports the executable implementation from ``C:\\dev\\loom``.
It does not carry a second word table. The receipt is an integrity/transport view of a
semantic label; it is not evidence that an image's label is scientifically correct.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
from pathlib import Path
from typing import Any


ORDER = ("KO", "AV", "RU", "CA", "UM", "DR")
PHASE_ANGLE_DEG = {code: index * 60 for index, code in enumerate(ORDER)}


class TongueBridgeError(RuntimeError):
    """The canonical local Tongues runtime could not be loaded or did not round-trip."""


def _load_runtime(loom_root: Path) -> tuple[Any, Any]:
    root = loom_root.resolve()
    tongues = root / "tongues"
    if not (root / "conlang_gateway.py").is_file() or not tongues.is_dir():
        raise TongueBridgeError(f"Clay Tongues runtime not found under {root}")

    for path in (str(root), str(tongues)):
        if path not in sys.path:
            sys.path.insert(0, path)
    try:
        gateway = importlib.import_module("conlang_gateway")
        canon = importlib.import_module("tongues_canon")
    except Exception as exc:  # fail closed with the original type in the message
        raise TongueBridgeError(f"could not load canonical Tongues runtime: {type(exc).__name__}: {exc}") from exc
    return gateway, canon


def make_receipt(value: Any, loom_root: str | Path = r"C:\dev\loom") -> dict[str, Any]:
    """Encode compact JSON through all six reversible skins and attach phase/phi metadata."""

    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    gateway, canon = _load_runtime(Path(loom_root))
    rows = gateway.gate(text)
    if not rows or not all(row.get("roundtrip_ok") for row in rows):
        raise TongueBridgeError("one or more canonical Tongues rows failed round-trip")

    axes = {
        code: {
            "name": canon.CANON[code].name,
            "phase_angle_deg": PHASE_ANGLE_DEG[code],
            "phi_weight": canon.CANON[code].phi,
            "role": canon.CANON[code].role,
        }
        for code in ORDER
    }
    grains = []
    for row in rows:
        grains.append(
            {
                "surface": row["surface"],
                "nature": row["nature"],
                "byte": row["byte"],
                "opcode": row["opcode"],
                "binary": row["binary"],
                "trits": row["trits"],
                "node": row["node"],
                "words": {code: row["tongues"][code] for code in ORDER},
            }
        )

    return {
        "schema": "clay.six_tongues.receipt.v1",
        "purpose": "label_integrity_and_transport_not_visual_ground_truth",
        "input_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "input_utf8_bytes": len(text.encode("utf-8")),
        "axes": axes,
        "grain_count": len(grains),
        "all_six_roundtrip": True,
        "grains": grains,
    }
