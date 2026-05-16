from __future__ import annotations

import json
import subprocess
from pathlib import Path

from mcp_pro.bom.canonicalize import build_snapshot


def test_cli_bom_sign_and_publish(tmp_path: Path) -> None:
    bom = build_snapshot(servers=[], tools=[], resources=[], resource_templates=[], prompts=[])
    bom_path = tmp_path / "bom.json"
    sig_path = tmp_path / "bom.sig"
    publish_path = tmp_path / "published" / "bom.json"

    bom_path.write_text(bom.model_dump_json(indent=2), encoding="utf-8")

    base_cmd = ["uv", "run", "mcppro", "bom"]
    cwd = Path(__file__).resolve().parents[2]

    sign = subprocess.run(
        [*base_cmd, "sign", "--bom", str(bom_path), "--out", str(sig_path)],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    assert sign.returncode == 0, sign.stderr
    signature = json.loads(sig_path.read_text(encoding="utf-8"))
    assert signature["canonical_hash"] == bom.meta.canonical_hash

    publish = subprocess.run(
        [*base_cmd, "publish", "--bom", str(bom_path), "--destination", str(publish_path)],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    assert publish.returncode == 0, publish.stderr
    assert publish_path.exists()
