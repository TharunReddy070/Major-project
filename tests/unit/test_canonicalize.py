from mcp_pro.bom.canonicalize import build_snapshot, canonicalize_snapshot
from mcp_pro.models.bom_models import BomServerResult, BomTool


def test_canonical_hash_deterministic() -> None:
    snapshot_a = build_snapshot(
        servers=[BomServerResult(server_id="a", status="ok", endpoint="x")],
        tools=[
            BomTool(
                server_id="a",
                namespaced_name="a__tool",
                original_name="tool",
                input_schema={"type": "object"},
            )
        ],
        resources=[],
        resource_templates=[],
        prompts=[],
    )

    snapshot_b = canonicalize_snapshot(snapshot_a)
    assert snapshot_a.meta.canonical_hash == snapshot_b.meta.canonical_hash
