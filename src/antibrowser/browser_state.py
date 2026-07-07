"""Module-level singleton BrowserState.

Lifecycle:
- UNINITIALIZED → LAUNCHING → READY → CLOSED
- get_page() triggers lazy launch.
- close() tears down context + playwright (cloakbrowser patches close).
- restart(headless=, humanize=) closes and relaunches against same data_dir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import cloakbrowser

from .config import load_config


@dataclass
class BrowserState:
    context: Any = None
    page: Any = None
    headless: bool = True
    humanize: bool = False
    snapshot_url: str | None = None
    index_map: dict[int, dict] = field(default_factory=dict)


_state: BrowserState | None = None


def _new_state(headless: bool, humanize: bool = False) -> BrowserState:
    return BrowserState(headless=headless, humanize=humanize)


async def _launch(state: BrowserState) -> None:
    cfg = load_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    context = await cloakbrowser.launch_persistent_context_async(
        user_data_dir=str(cfg.data_dir),
        headless=state.headless,
        humanize=state.humanize,
        license_key=cfg.license_key,
        proxy=cfg.proxy,
    )
    page = context.pages[0] if context.pages else await context.new_page()
    state.context = context
    state.page = page
    state.snapshot_url = None
    state.index_map = {}


async def get_page() -> Any:
    """Return the working page, lazy-launching if needed."""
    global _state
    if _state is None or _state.page is None:
        cfg = load_config()
        _state = _new_state(cfg.headless, cfg.humanize)
        await _launch(_state)
    return _state.page


def get_state() -> BrowserState | None:
    return _state


def is_stale() -> bool:
    """True if no snapshot yet, or page.url differs from snapshot_url."""
    if _state is None or _state.page is None:
        return True
    if _state.snapshot_url is None:
        return True
    try:
        return _state.page.url != _state.snapshot_url
    except Exception:
        return True


async def close() -> None:
    """Close context + playwright, reset _state. Idempotent."""
    global _state
    if _state is None:
        return
    state = _state
    _state = None
    try:
        if state.context is not None:
            await state.context.close()
    except Exception:
        pass


async def restart(
    headless: bool,
    humanize: bool | None = None,
) -> BrowserState:
    """Close current context and relaunch. Profile persists.

    If `humanize is None`, preserve the current state's humanize value
    (so callers like set_headed don't accidentally reset humanize).
    """
    global _state
    prev_humanize = _state.humanize if _state is not None else False
    await close()
    new_humanize = prev_humanize if humanize is None else humanize
    _state = _new_state(headless, new_humanize)
    await _launch(_state)
    return _state


def mark_snapshot_taken(url: str, index_map: dict[int, dict]) -> None:
    if _state is None:
        return
    _state.snapshot_url = url
    _state.index_map = index_map
