"""NPX package parsing helpers for V1."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedNpxCommand:
    command: str
    args: list[str]
    package_name: str


def _strip_version(package_name: str) -> str:
    if package_name.startswith("@"):
        if package_name.count("@") >= 2:
            scope, name, *_ = package_name.split("@")
            return f"{scope}@{name}"
        return package_name
    if "@" in package_name:
        return package_name.split("@", 1)[0]
    return package_name


def parse_npx_command(command: str, args: list[str]) -> ParsedNpxCommand:
    """Extract package identity from NPX-style command arguments."""
    if command != "npx":
        raise ValueError("Only npx command is supported in V1")

    skip_next = False
    package_name: str | None = None

    boolean_flags = {
        "-y",
        "--yes",
        "--quiet",
        "--silent",
        "--no-install",
        "--no-cache",
        "--offline",
        "--prefer-offline",
        "--prefer-online",
        "--no-progress",
        "--help",
        "-h",
        "--version",
        "-v",
    }

    for index, arg in enumerate(args):
        if skip_next:
            skip_next = False
            continue

        if arg.startswith(("--package=", "-p=")):
            package_name = _strip_version(arg.split("=", 1)[1])
            break

        if arg in {"--package", "-p"} and index + 1 < len(args):
            package_name = _strip_version(args[index + 1])
            break

        if arg.startswith("-"):
            if arg in boolean_flags or arg.startswith("--no-"):
                continue
            if index + 1 < len(args):
                skip_next = True
            continue

        package_name = _strip_version(arg)
        break

    if package_name is None:
        raise ValueError("Unable to infer package name from npx args")

    if package_name == "@smithery/cli" and "run" in args:
        run_idx = args.index("run")
        if run_idx + 1 < len(args):
            package_name = _strip_version(args[run_idx + 1])

    return ParsedNpxCommand(command=command, args=args, package_name=package_name)


def inject_smithery_key(args: list[str], api_key: str | None) -> list[str]:
    """Inject smithery key for @smithery/cli run invocations."""
    if not api_key:
        return args
    if "@smithery/cli" not in args:
        return args
    if "--key" in args:
        return args

    if "run" in args:
        run_index = args.index("run")
        return args[: run_index + 1] + ["--key", api_key] + args[run_index + 1 :]

    return args
