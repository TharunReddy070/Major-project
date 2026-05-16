from mcp_pro.gateway.enforcement import PolicyEngine
from mcp_pro.models.config_models import PolicyConfig, PolicyRule, RuleTarget


def test_policy_rule_match() -> None:
    policy = PolicyConfig(
        default_action="allow",
        rules=[
            PolicyRule(
                action="deny",
                reason="blocked",
                target=RuleTarget(server_id="a", tool_name="a__tool"),
            )
        ],
    )
    engine = PolicyEngine(policy=policy, drifted_servers=set(), fail_closed_on_drift=True)
    decision = engine.decide(server_id="a", tool_name="a__tool")
    assert not decision.allowed


def test_drift_fail_closed() -> None:
    policy = PolicyConfig(default_action="allow", rules=[])
    engine = PolicyEngine(policy=policy, drifted_servers={"a"}, fail_closed_on_drift=True)
    decision = engine.decide(server_id="a", tool_name="a__tool")
    assert not decision.allowed
