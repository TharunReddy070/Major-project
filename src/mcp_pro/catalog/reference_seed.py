"""Utilities for selecting NPX server samples from the reference catalog CSV."""

from __future__ import annotations

import csv
import shlex
from pathlib import Path

from mcp_pro.catalog.package_parser import parse_npx_command
from mcp_pro.models.config_models import ServerSpec, ServerTimeouts

REFERENCE_CSV_PATH = (
    Path(__file__).resolve().parents[3] / "configs" / "reference_npx_servers.csv"
)


def _slugify(value: str) -> str:
    lowered = value.lower().replace(" ", "-").replace("_", "-")
    return "".join(ch for ch in lowered if ch.isalnum() or ch == "-").strip("-")


def load_reference_servers(
    *,
    csv_path: Path = REFERENCE_CSV_PATH,
    package_allowlist: list[str] | None = None,
    limit: int = 3,
) -> list[ServerSpec]:
    """Load NPX servers from reference catalog filtered by package names."""
    allow = set(package_allowlist or [])
    selected: list[ServerSpec] = []

    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            package_field = (row.get("package") or "").strip()
            if not package_field.startswith("npx"):
                continue

            if allow and not any(pkg in package_field for pkg in allow):
                continue

            split = shlex.split(package_field)
            command = split[0]
            args = split[1:]
            try:
                parsed = parse_npx_command(command, args)
            except ValueError:
                continue

            if allow and parsed.package_name not in allow:
                continue

            server_id = _slugify(row.get("name") or parsed.package_name)
            if not server_id:
                server_id = _slugify(parsed.package_name.replace("@", "").replace("/", "-"))

            selected.append(
                ServerSpec(
                    server_id=server_id,
                    name=row.get("name") or parsed.package_name,
                    description=row.get("description") or "",
                    command="npx",
                    args=args,
                    env={},
                    enabled=True,
                    owner="reference-catalog",
                    officiality=row.get("officiality") or "unknown",
                    transport="stdio",
                    timeouts=ServerTimeouts(),
                )
            )

            if len(selected) >= limit:
                break

    if allow and len(selected) < min(limit, len(allow)):
        missing = sorted(allow - {parse_npx_command(s.command or "", s.args).package_name for s in selected})
        raise RuntimeError(f"Could not find requested packages in reference CSV: {missing}")

    if not selected:
        raise RuntimeError("No reference NPX servers matched selection criteria")

    return selected
