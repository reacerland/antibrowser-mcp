"""antibrowser CLI — currently only the `open` subcommand is implemented."""
from __future__ import annotations

import argparse
import asyncio


async def _launch_context(cfg):
    """Placeholder. Real impl lands in Task 3."""
    raise NotImplementedError


async def open_command(urls: list[str]) -> int:
    """Placeholder. Real impl lands in Task 3."""
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="antibrowser",
        description="Manage antibrowser profile and lifecycle.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_open = sub.add_parser(
        "open",
        help="Open cloakbrowser in headed mode, log in manually, "
             "press Enter to save and close.",
    )
    p_open.add_argument(
        "urls",
        nargs="*",
        help="URLs to open (each gets a new tab). Default: about:blank.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "open":
        return asyncio.run(open_command(args.urls))

    # argparse rejects unknown subcommands before reaching here.
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
