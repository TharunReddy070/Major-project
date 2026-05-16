from mcp_pro.catalog.package_parser import inject_smithery_key, parse_npx_command


def test_parse_npx_command_simple() -> None:
    parsed = parse_npx_command("npx", ["-y", "@modelcontextprotocol/server-fetch"])
    assert parsed.package_name == "@modelcontextprotocol/server-fetch"


def test_parse_npx_command_smithery_wrapper() -> None:
    parsed = parse_npx_command("npx", ["-y", "@smithery/cli", "run", "@org/server@1.0.0"])
    assert parsed.package_name == "@org/server"


def test_inject_smithery_key() -> None:
    args = ["-y", "@smithery/cli", "run", "@org/server"]
    updated = inject_smithery_key(args, "dummy_key")
    assert "--key" in updated
    assert "dummy_key" in updated
