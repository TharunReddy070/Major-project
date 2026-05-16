"""mcp-proxy health checks."""

from __future__ import annotations

import json
from urllib.error import URLError
from urllib.request import urlopen


def fetch_status(host: str, port: int, timeout_seconds: int = 2) -> dict[str, object] | None:
    """Fetch `/status` from mcp-proxy."""
    url = f"http://{host}:{port}/status"
    try:
        with urlopen(url, timeout=timeout_seconds) as response:  # noqa: S310
            payload = response.read().decode("utf-8")
        return json.loads(payload)
    except (URLError, json.JSONDecodeError, TimeoutError):
        return None
