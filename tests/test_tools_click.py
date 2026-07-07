import pytest

from antibrowser import tools, browser_state


async def _snap_find(predicate):
    await tools.snapshot()
    state = browser_state.get_state()
    return next(i for i, n in state.index_map.items() if predicate(n))


@pytest.mark.asyncio
async def test_click_button(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/links.html")
    idx = await _snap_find(lambda n: n["role"] == "button" and n["name"] == "Bump")
    result = await tools.click(idx)
    assert result["ok"] is True
    page = await browser_state.get_page()
    text = await page.locator("#counter").text_content()
    assert text == "Clicks: 1"


@pytest.mark.asyncio
async def test_click_link_navigates(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/links.html")
    idx = await _snap_find(lambda n: n["role"] == "link" and n["name"] == "Article")
    result = await tools.click(idx)
    assert result["ok"] is True
    assert result["navigated"] is True
    assert result["current_url"].endswith("/article.html")


@pytest.mark.asyncio
async def test_click_stale_returns_error(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    await tools.snapshot()
    state = browser_state.get_state()
    any_idx = next(iter(state.index_map))
    await tools.navigate(f"{local_site}/article.html")
    result = await tools.click(any_idx)
    assert result["ok"] is False
    assert result["error"] == "stale_snapshot"


@pytest.mark.asyncio
async def test_click_out_of_range(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    await tools.snapshot()
    result = await tools.click(9999)
    assert result["ok"] is False
    assert result["error"] == "index_out_of_range"
