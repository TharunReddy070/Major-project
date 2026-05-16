"""BOM verification logic."""

from __future__ import annotations

import json
from pathlib import Path

from mcp_pro.bom.canonicalize import canonicalize_snapshot
from mcp_pro.models.bom_models import BomSnapshot


class BomVerificationError(RuntimeError):
    """Raised when BOM verification fails."""


def load_bom_snapshot(path: Path) -> BomSnapshot:
    """Load snapshot from disk."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return canonicalize_snapshot(BomSnapshot.model_validate(data))


def verify_bom(expected_path: Path, actual_snapshot: BomSnapshot) -> None:
    """Compare expected BOM to actual and raise on mismatch."""
    expected = load_bom_snapshot(expected_path)
    actual = canonicalize_snapshot(actual_snapshot)

    if expected.meta.canonical_hash != actual.meta.canonical_hash:
        raise BomVerificationError(
            "BOM verification failed: hash mismatch "
            f"expected={expected.meta.canonical_hash} actual={actual.meta.canonical_hash}"
        )
