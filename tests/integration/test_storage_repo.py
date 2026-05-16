from pathlib import Path

from mcp_pro.models.bom_models import BomMeta, BomSnapshot
from mcp_pro.storage.engine import open_connection
from mcp_pro.storage.repositories import SqliteRepository


def test_repository_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / "test.db"
    repo = SqliteRepository(open_connection(db))

    snapshot = BomSnapshot(meta=BomMeta(protocol_version="2025-11-25", canonical_hash="abc"))
    repo.insert_bom_snapshot(snapshot)

    loaded = repo.get_latest_bom_snapshot()
    assert loaded is not None
    assert loaded["meta"]["canonical_hash"] == "abc"

    repo.set_server_runtime_state("srv", "ok", {"x": 1})
    rows = repo.list_server_runtime_state()
    assert rows[0]["server_id"] == "srv"

    repo.add_audit_event(
        event_type="tools/call",
        server_id="srv",
        tool_name="srv__tool",
        decision="allow",
        reason="ok",
        latency_ms=1,
        details={"a": 1},
    )
    assert len(repo.list_audit_events(limit=10, offset=0)) == 1
