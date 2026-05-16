"""Policy evaluation models."""

from __future__ import annotations

from pydantic import BaseModel


class PolicyDecision(BaseModel):
    allowed: bool
    reason: str
    matched_rule: str | None = None
