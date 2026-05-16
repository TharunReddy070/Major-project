"""Mappings between namespaced and upstream entities."""

from __future__ import annotations

from dataclasses import dataclass

from mcp_pro.models.bom_models import BomSnapshot


@dataclass(frozen=True)
class ToolBinding:
    server_id: str
    namespaced_name: str
    original_name: str
    input_schema: dict[str, object]


class UpstreamRegistry:
    """Lookups for namespaced tool bindings."""

    def __init__(self, snapshot: BomSnapshot) -> None:
        self._tool_map: dict[str, ToolBinding] = {}
        for tool in snapshot.tools:
            self._tool_map[tool.namespaced_name] = ToolBinding(
                server_id=tool.server_id,
                namespaced_name=tool.namespaced_name,
                original_name=tool.original_name,
                input_schema=tool.input_schema,
            )

    def get_tool(self, namespaced_name: str) -> ToolBinding | None:
        """Return tool binding if known."""
        return self._tool_map.get(namespaced_name)

    def has_tool(self, namespaced_name: str) -> bool:
        return namespaced_name in self._tool_map
