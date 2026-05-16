"""Policy and schema enforcement."""

from __future__ import annotations

import jsonschema

from mcp_pro.models.config_models import PolicyConfig
from mcp_pro.models.policy_models import PolicyDecision


class PolicyEngine:
    """Evaluate tool allow/deny against policy and drift state."""

    def __init__(
        self,
        *,
        policy: PolicyConfig,
        drifted_servers: set[str],
        fail_closed_on_drift: bool,
    ) -> None:
        self.policy = policy
        self.drifted_servers = drifted_servers
        self.fail_closed_on_drift = fail_closed_on_drift

    def decide(self, *, server_id: str, tool_name: str) -> PolicyDecision:
        """Return policy decision for one tool."""
        if self.fail_closed_on_drift and server_id in self.drifted_servers:
            return PolicyDecision(
                allowed=False,
                reason=f"Server {server_id} is drifted and fail-closed policy is enabled",
                matched_rule="drift-fail-closed",
            )

        for index, rule in enumerate(self.policy.rules):
            target = rule.target
            if target.server_id and target.server_id != server_id:
                continue
            if target.tool_name and target.tool_name != tool_name:
                continue
            allowed = rule.action == "allow"
            return PolicyDecision(
                allowed=allowed,
                reason=rule.reason,
                matched_rule=f"rule[{index}]",
            )

        default_allowed = self.policy.default_action == "allow"
        default_reason = "Default policy action"
        return PolicyDecision(allowed=default_allowed, reason=default_reason)

    @staticmethod
    def validate_arguments(input_schema: dict[str, object], arguments: dict[str, object]) -> None:
        """Validate tool args against JSON schema."""
        if not input_schema:
            return
        jsonschema.validate(arguments, input_schema)
