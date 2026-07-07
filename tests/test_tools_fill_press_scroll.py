import pytest

from antibrowser import tools, browser_state


async def _snap_find(predicate):
    await tools.snapshot()
    state = browser_state.get_state()
    return next(i for i, n in state.index_map.items() if predicate(n))


@pytest.mark.asyncio
async def test_fill_writes_to_textbox(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snap_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    result = await tools.fill(idx, "test@example.com")
    assert result["ok"] is True
    page = await browser_state.get_page()
    val = await page.locator('[name="email"]').input_value()
    assert val == "test@example.com"


@pytest.mark.asyncio
async def test_fill_clears_first(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snap_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    await tools.fill(idx, "first@example.com")
    await tools.fill(idx, "second@example.com")
    page = await browser_state.get_page()
    val = await page.locator('[name="email"]').input_value()
    assert val == "second@example.com"


@pytest.mark.asyncio
async def test_fill_stale(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snap_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    await tools.navigate(f"{local_site}/article.html")
    result = await tools.fill(idx, "x@y.z")
    assert result["ok"] is False
    assert result["error"] == "stale_snapshot"


@pytest.mark.asyncio
async def test_press_enter(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.press("Enter")
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_press_invalid_key_returns_error(fresh_browser):
    result = await tools.press("NotARealKey+Foo")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_scroll_down_changes_position(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/long_list.html")
    await tools.snapshot()
    page = await browser_state.get_page()
    before = await page.evaluate("window.scrollY")
    result = await tools.scroll("down", 5)
    assert result["ok"] is True
    after = await page.evaluate("window.scrollY")
    assert after > before


@pytest.mark.asyncio
async def test_scroll_invalid_direction(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.scroll("sideways", 1)
    assert result["ok"] is False
    assert result["error"] == "invalid_argument"
