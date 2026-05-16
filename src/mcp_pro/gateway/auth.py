"""Bearer-token authentication helpers."""

from __future__ import annotations

from fastapi import HTTPException, Request, status


def validate_bearer_header(request: Request, expected_token: str) -> None:
    """Validate bearer header and raise HTTPException on mismatch."""
    header = request.headers.get("Authorization")
    if not header:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing authorization")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid authorization scheme")

    token = header.removeprefix("Bearer ").strip()
    if token != expected_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid bearer token")
