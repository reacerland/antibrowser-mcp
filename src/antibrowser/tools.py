"""MCP tool implementations.

Each async function is registered as an MCP tool in server.py.
Return shape is uniform: {"ok": True, ...} or {"ok": False, "error": ..., "message": ...}.
"""
from __future__ import annotations

from typing import Any, Literal

from playwright.async_api import TimeoutError as PWTimeoutError, Error as PWError

from . import browser_state
from .config import load_config
from .snapshot import capture_from_page


def _err(code: str, message: str, **extra: Any) -> dict:
    out = {"ok": False, "error": code, "message": message}
    out.update(extra)
    return out


def _ok(**data: Any) -> dict:
    return {"ok": True, **data}


async def navigate(url: str) -> dict:
    """Navigate the browser to a URL. Returns final_url after redirects and page title."""
    try:
        page = await browser_state.get_page()
        cfg = load_config()
        try:
            await page.goto(url, wait_until="domcontentloaded",
                            timeout=cfg.nav_timeout_ms)
            try:
                await page.wait_for_load_state("networkidle", timeout=5000)
            except PWTimeoutError:
                pass  # networkidle is best-effort
        except PWTimeoutError:
            current = page.url
            return _err("navigate_timeout",
                        f"Navigation timed out after {cfg.nav_timeout_ms}ms",
                        final_url=current)
        return _ok(final_url=page.url, title=await page.title())
    except PWError as e:
        return _err("navigation_failed", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def snapshot(viewport_only: bool = True) -> dict:
    """Capture accessibility tree, expose as indexed text.

    Marks BrowserState non-stale. Tools called after this can use indices.
    """
    try:
        page = await browser_state.get_page()
        # viewport_only is accepted for API stability; current JS always
        # filters by visibility (which approximates viewport-inclusion for
        # standard layouts). A future revision can pass a viewport filter.
        text, idx_map = await capture_from_page(page)
        truncated = "more hidden" in text
        url = page.url
        title = await page.title()
        browser_state.mark_snapshot_taken(url, idx_map)
        return _ok(tree=text, count=len(idx_map), truncated=truncated,
                   url=url, title=title)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


def _resolve_locator(index: int) -> tuple[Any | None, dict | None]:
    """Return (page, node_info) for the given snapshot index, or (None, None)."""
    state = browser_state.get_state()
    if state is None or index not in state.index_map:
        return None, None
    return state.page, state.index_map[index]


async def click(index: int) -> dict:
    """Click the element at snapshot index N."""
    try:
        if browser_state.is_stale():
            return _err("stale_snapshot",
                        "Page changed since last snapshot",
                        hint="Call snapshot() again")
        page, info = _resolve_locator(index)
        if info is None:
            return _err("index_out_of_range",
                        f"No element at index {index}")
        locator = page.locator(info["locator_key"])
        url_before = page.url
        try:
            await locator.click(timeout=load_config().nav_timeout_ms)
        except PWTimeoutError:
            return _err("element_not_found",
                        f"Could not click element at index {index}")
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=5000)
        except PWTimeoutError:
            pass
        url_after = page.url
        return _ok(navigated=url_after != url_before,
                   current_url=url_after)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def fill(index: int, text: str) -> dict:
    """Replace the value of an input at index N with text."""
    try:
        if browser_state.is_stale():
            return _err("stale_snapshot", "Page changed since last snapshot",
                        hint="Call snapshot() again")
        page, info = _resolve_locator(index)
        if info is None:
            return _err("index_out_of_range", f"No element at index {index}")
        locator = page.locator(info["locator_key"])
        try:
            await locator.fill(text, timeout=load_config().nav_timeout_ms)
        except PWTimeoutError:
            return _err("element_not_found",
                        f"Could not fill element at index {index}")
        return _ok()
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def press(key: str) -> dict:
    """Press a keyboard key (Playwright key name, e.g. 'Enter', 'ArrowDown')."""
    try:
        page = await browser_state.get_page()
        await page.keyboard.press(key)
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=2000)
        except PWTimeoutError:
            pass
        return _ok()
    except PWError as e:
        return _err("invalid_argument", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def scroll(direction: Literal["up", "down", "left", "right"],
                 amount: int = 3) -> dict:
    """Scroll the page by `amount` wheel ticks in the given direction."""
    if direction not in ("up", "down", "left", "right"):
        return _err("invalid_argument", f"Unknown direction {direction!r}")
    try:
        page = await browser_state.get_page()
        dx, dy = {"up": (0, -1), "down": (0, 1),
                  "left": (-1, 0), "right": (1, 0)}[direction]
        step = 200  # pixels per "tick"
        await page.mouse.wheel(dx * amount * step, dy * amount * step)
        pos = await page.evaluate("({x: window.scrollX, y: window.scrollY})")
        return _ok(scroll_x=pos["x"], scroll_y=pos["y"])
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def get_text(index: int | None = None) -> dict:
    """Return text content of the element at index N, or whole page if None."""
    try:
        page = await browser_state.get_page()
        if index is None:
            text = await page.evaluate("document.body.innerText || ''")
            return _ok(text=text)
        if browser_state.is_stale():
            return _err("stale_snapshot", "Page changed since last snapshot",
                        hint="Call snapshot() again")
        _, info = _resolve_locator(index)
        if info is None:
            return _err("index_out_of_range", f"No element at index {index}")
        locator = page.locator(info["locator_key"])
        try:
            text = await locator.inner_text(timeout=load_config().nav_timeout_ms)
        except PWTimeoutError:
            return _err("element_not_found",
                        f"No element at index {index}")
        return _ok(text=text)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def back() -> dict:
    """Navigate browser history back one step."""
    try:
        page = await browser_state.get_page()
        try:
            await page.go_back(timeout=load_config().nav_timeout_ms,
                               wait_until="domcontentloaded")
        except PWTimeoutError:
            pass
        return _ok(current_url=page.url)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def forward() -> dict:
    """Navigate browser history forward one step."""
    try:
        page = await browser_state.get_page()
        try:
            await page.go_forward(timeout=load_config().nav_timeout_ms,
                                  wait_until="domcontentloaded")
        except PWTimeoutError:
            pass
        return _ok(current_url=page.url)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def set_headed(headed: bool) -> dict:
    """Restart the browser with the new headed setting.

    Cookies/localStorage persist because profile_dir is reused.
    """
    try:
        state = browser_state.get_state()
        current_humanize = state.humanize if state is not None else False
        new_state = await browser_state.restart(
            headless=not headed,
            humanize=current_humanize,
        )
        return _ok(restarted=True, headless=new_state.headless,
                   humanize=new_state.humanize)
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def set_humanize(humanize: bool) -> dict:
    """Restart the browser with the new humanize setting.

    Cookies/localStorage persist because profile_dir is reused.
    Useful when a site's bot detection needs more human-like input.
    """
    try:
        state = browser_state.get_state()
        current_headless = state.headless if state is not None else True
        new_state = await browser_state.restart(
            headless=current_headless,
            humanize=humanize,
        )
        return _ok(restarted=True, humanize=new_state.humanize,
                   headless=new_state.headless)
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def close() -> dict:
    """Close the browser. Next tool call lazy-launches again."""
    try:
        await browser_state.close()
        return _ok()
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
