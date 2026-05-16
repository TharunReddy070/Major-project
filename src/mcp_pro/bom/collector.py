"""Live BOM collection via MCP list endpoints."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.shared.exceptions import McpError
from mcp_proxy.httpx_client import custom_httpx_client

from mcp_pro.models.bom_models import (
    BomPrompt,
    BomResource,
    BomResourceTemplate,
    BomServerResult,
    BomSnapshot,
    BomTool,
)
from mcp_pro.models.config_models import ServerSpec

logger = logging.getLogger(__name__)


async def _collect_paginated(
    fetch_page: Callable[[str | None], Awaitable[Any]],
    *,
    items_attr: str,
) -> list[Any]:
    """Collect paginated MCP list responses using opaque cursors."""
    all_items: list[Any] = []
    cursor: str | None = None

    while True:
        page = await fetch_page(cursor)
        all_items.extend(getattr(page, items_attr, []))
        cursor = getattr(page, "nextCursor", None)
        if not cursor:
            break

    return all_items


async def _collect_optional_paginated(
    fetch_page: Callable[[str | None], Awaitable[Any]],
    *,
    items_attr: str,
) -> list[Any]:
    """Collect paginated items, returning empty list when method is unsupported."""
    try:
        return await _collect_paginated(fetch_page, items_attr=items_attr)
    except McpError as exc:
        message = str(exc).lower()
        if "method not found" in message:
            return []
        raise


async def _open_session(
    url: str,
    *,
    headers: dict[str, str] | None = None,
) -> tuple[ClientSession, Any]:
    context_manager = streamablehttp_client(
        url=url,
        headers=headers,
        httpx_client_factory=custom_httpx_client,
    )
    streams = await context_manager.__aenter__()
    session = ClientSession(streams[0], streams[1])
    await session.__aenter__()
    return session, context_manager


async def _close_session(session: ClientSession, context_manager: Any) -> None:
    await session.__aexit__(None, None, None)
    await context_manager.__aexit__(None, None, None)


async def collect_server_surface(
    server: ServerSpec,
    endpoint: str,
    *,
    headers: dict[str, str] | None = None,
) -> tuple[BomServerResult, dict[str, Any]]:
    """Collect tools/resources/prompts from one server endpoint."""
    session: ClientSession | None = None
    context_manager: Any = None
    try:
        session, context_manager = await _open_session(endpoint, headers=headers)
        await session.initialize()

        async def list_tools_page(cursor: str | None) -> Any:
            try:
                return await session.list_tools(cursor=cursor)
            except TypeError:
                return await session.list_tools()

        async def list_resources_page(cursor: str | None) -> Any:
            try:
                return await session.list_resources(cursor=cursor)
            except TypeError:
                return await session.list_resources()

        async def list_resource_templates_page(cursor: str | None) -> Any:
            try:
                return await session.list_resource_templates(cursor=cursor)
            except TypeError:
                return await session.list_resource_templates()

        async def list_prompts_page(cursor: str | None) -> Any:
            try:
                return await session.list_prompts(cursor=cursor)
            except TypeError:
                return await session.list_prompts()

        tools = await _collect_optional_paginated(list_tools_page, items_attr="tools")
        resources = await _collect_optional_paginated(
            list_resources_page,
            items_attr="resources",
        )
        templates = await _collect_optional_paginated(
            list_resource_templates_page,
            items_attr="resourceTemplates",
        )
        prompts = await _collect_optional_paginated(list_prompts_page, items_attr="prompts")

        payload: dict[str, Any] = {
            "tools": [
                BomTool(
                    server_id=server.server_id,
                    namespaced_name=f"{server.server_id}__{tool.name}",
                    original_name=tool.name,
                    title=getattr(tool, "title", None),
                    description=getattr(tool, "description", None),
                    input_schema=getattr(tool, "inputSchema", {}) or {},
                )
                for tool in tools
            ],
            "resources": [
                BomResource(
                    server_id=server.server_id,
                    uri=str(resource.uri),
                    name=resource.name,
                    description=getattr(resource, "description", None),
                )
                for resource in resources
            ],
            "resource_templates": [
                BomResourceTemplate(
                    server_id=server.server_id,
                    uri_template=template.uriTemplate,
                    name=template.name,
                    description=getattr(template, "description", None),
                )
                for template in templates
            ],
            "prompts": [
                BomPrompt(
                    server_id=server.server_id,
                    name=prompt.name,
                    description=getattr(prompt, "description", None),
                    arguments=[arg.model_dump() for arg in getattr(prompt, "arguments", []) or []],
                )
                for prompt in prompts
            ],
        }

        return (
            BomServerResult(
                server_id=server.server_id,
                status="ok",
                endpoint=endpoint,
                error=None,
            ),
            payload,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed collecting MCP surface for %s", server.server_id)
        return (
            BomServerResult(
                server_id=server.server_id,
                status="error",
                endpoint=endpoint,
                error=str(exc),
            ),
            {
                "tools": [],
                "resources": [],
                "resource_templates": [],
                "prompts": [],
            },
        )
    finally:
        if session is not None and context_manager is not None:
            await _close_session(session, context_manager)


async def collect_bom(
    servers: list[ServerSpec],
    endpoint_resolver: Callable[[str], str],
    headers_resolver: Callable[[str], dict[str, str] | None] | None = None,
) -> BomSnapshot:
    """Collect BOM surface for a set of servers."""
    from mcp_pro.bom.canonicalize import build_snapshot

    server_results: list[BomServerResult] = []
    tools: list[BomTool] = []
    resources: list[BomResource] = []
    resource_templates: list[BomResourceTemplate] = []
    prompts: list[BomPrompt] = []

    header_lookup = headers_resolver or (lambda _server_id: None)
    tasks = [
        collect_server_surface(
            server,
            endpoint_resolver(server.server_id),
            headers=header_lookup(server.server_id),
        )
        for server in servers
    ]
    for result, payload in await asyncio.gather(*tasks):
        server_results.append(result)
        tools.extend(payload["tools"])
        resources.extend(payload["resources"])
        resource_templates.extend(payload["resource_templates"])
        prompts.extend(payload["prompts"])

    return build_snapshot(
        servers=server_results,
        tools=tools,
        resources=resources,
        resource_templates=resource_templates,
        prompts=prompts,
    )
