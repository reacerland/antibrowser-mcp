"""antibrowser CLI — currently only the `open` subcommand is implemented.

Usage:
    antibrowser open [URL...]   # headed browser, manual login, Enter to save
    antibrowser --help
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

import cloakbrowser
from playwright.async_api import Error as PWError
from playwright.async_api import TimeoutError as PWTimeoutError

from .config import Config, load_config


async def _launch_context(cfg: Config, humanize: bool = False):
    """Launch headed persistent context against cfg.data_dir.

    Separated as a function so tests can monkeypatch if needed.
    """
    return await cloakbrowser.launch_persistent_context_async(
        user_data_dir=str(cfg.data_dir),
        headless=False,
        humanize=humanize,
        license_key=cfg.license_key,
        proxy=cfg.proxy,
    )


def _print_stderr(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _looks_like_profile_locked(err: Exception) -> bool:
    """Best-effort detection of 'profile is locked' / 'process gone' errors.

    Chromium's behavior when another process owns the profile: the second
    process exits and Playwright surfaces a generic TargetClosedError /
    connection-closed error. We treat any target-connection failure at
    launch time as a likely profile-lock conflict, since launch otherwise
    rarely fails once cloakbrowser has its binary downloaded.
    """
    name = type(err).__name__.lower()
    text = str(err).lower()
    if "targetclosed" in name or "targetclosederror" in name:
        return True
    return any(s in text for s in (
        "target page, context or browser has been closed",
        "connection closed",
        "process has been closed",
        "navigation failed because",
        "singletonlock",
        "profile is locked",
    ))


def _looks_like_license_or_binary(err: Exception) -> bool:
    """Detect license-missing or binary-not-downloaded errors."""
    text = str(err).lower()
    return any(s in text for s in (
        "license",
        "binary",
        "executable",
        "chromium",
        "ensure_binary",
        "not found",
    ))


async def open_command(urls: list[str], humanize: bool = False) -> int:
    """Launch headed browser, open URLs, wait for Enter, close. Return exit code."""
    cfg = load_config()
    print(f"Opening antibrowser profile at {cfg.data_dir}")
    print(f"Humanize: {'on' if humanize else 'off'}")
    if urls:
        print("URLs:")
        for u in urls:
            print(f"  - {u}")
    else:
        print("No URLs given; opening about:blank.")

    try:
        context = await _launch_context(cfg, humanize=humanize)
    except PWError as e:
        if _looks_like_profile_locked(e):
            _print_stderr(
                f"Error: profile at {cfg.data_dir} is locked. "
                "Is the antibrowser MCP server or another "
                "'antibrowser open' running? Close it first."
            )
            return 2
        hint = (
            ' Try: uv run python -c "import cloakbrowser; '
            'cloakbrowser.ensure_binary()"' if _looks_like_license_or_binary(e)
            else ""
        )
        _print_stderr(f"Error: cloakbrowser failed to launch: {e}.{hint}")
        return 3
    except Exception as e:
        _print_stderr(f"Error: cloakbrowser failed to launch: {e}")
        return 3

    pages = list(context.pages)
    initial_page = pages[0] if pages else await context.new_page()
    extra_pages = [await context.new_page() for _ in range(max(0, len(urls) - 1))]
    page_iter = [initial_page] + extra_pages

    for url, page in zip(urls, page_iter):
        try:
            await page.goto(url, wait_until="domcontentloaded")
        except (PWError, PWTimeoutError) as e:
            _print_stderr(f"Warning: could not load {url}: {e}")

    print(
        "Log in to your sites, then press Enter here to save and close."
    )
    sys.stdout.flush()

    loop = asyncio.get_running_loop()
    try:
        await loop.run_in_executor(None, input)
    except KeyboardInterrupt:
        _print_stderr("Aborting, closing browser...")
        try:
            await context.close()
        except Exception as e:
            _print_stderr(f"Warning: close failed: {e}")
        return 130

    print("Closing and saving session...")
    try:
        await context.close()
    except Exception as e:
        _print_stderr(f"Warning: close failed: {e}")
        return 0
    print(f"Done. Session saved to {cfg.data_dir}.")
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
    p_open.add_argument(
        "--humanize",
        action="store_true",
        help="Enable cloakbrowser's human-like mouse/keyboard/scroll layer.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "open":
        return asyncio.run(open_command(args.urls, args.humanize))

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
