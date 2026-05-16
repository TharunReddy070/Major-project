import pytest
from fastapi import HTTPException
from starlette.requests import Request

from mcp_pro.gateway.auth import validate_bearer_header


def make_request(header_value: str | None) -> Request:
    headers = []
    if header_value is not None:
        headers = [(b"authorization", header_value.encode("utf-8"))]
    scope = {"type": "http", "headers": headers}
    return Request(scope)


def test_bearer_ok() -> None:
    request = make_request("Bearer token")
    validate_bearer_header(request, "token")


def test_bearer_invalid() -> None:
    request = make_request("Bearer wrong")
    with pytest.raises(HTTPException):
        validate_bearer_header(request, "token")
