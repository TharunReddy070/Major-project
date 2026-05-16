from __future__ import annotations

import os
import socket

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip real tests unless explicitly enabled."""
    if os.getenv("MCP_PRO_RUN_REAL_TESTS") == "1":
        return

    skip_real = pytest.mark.skip(reason="set MCP_PRO_RUN_REAL_TESTS=1 to run real NPX integration tests")
    for item in items:
        if "real" in item.keywords:
            item.add_marker(skip_real)


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def free_port() -> int:
    return find_free_port()
