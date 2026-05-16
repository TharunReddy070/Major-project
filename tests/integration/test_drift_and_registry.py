from mcp_pro.bom.canonicalize import build_snapshot
from mcp_pro.gateway.drift import detect_drift
from mcp_pro.gateway.upstream_registry import UpstreamRegistry
from mcp_pro.models.bom_models import BomServerResult, BomTool


def test_drift_detection() -> None:
    committed = build_snapshot(
        servers=[BomServerResult(server_id="s", status="ok", endpoint="x")],
        tools=[
            BomTool(
                server_id="s",
                namespaced_name="s__a",
                original_name="a",
                input_schema={},
            )
        ],
        resources=[],
        resource_templates=[],
        prompts=[],
    )

    live = build_snapshot(
        servers=[BomServerResult(server_id="s", status="ok", endpoint="x")],
        tools=[
            BomTool(
                server_id="s",
                namespaced_name="s__b",
                original_name="b",
                input_schema={},
            )
        ],
        resources=[],
        resource_templates=[],
        prompts=[],
    )

    drifted, diff = detect_drift(committed, live)
    assert "s" in drifted
    assert "s" in diff


def test_registry_lookup() -> None:
    snapshot = build_snapshot(
        servers=[BomServerResult(server_id="s", status="ok", endpoint="x")],
        tools=[
            BomTool(
                server_id="s",
                namespaced_name="s__a",
                original_name="a",
                input_schema={"type": "object"},
            )
        ],
        resources=[],
        resource_templates=[],
        prompts=[],
    )
    registry = UpstreamRegistry(snapshot)
    binding = registry.get_tool("s__a")
    assert binding is not None
    assert binding.original_name == "a"
