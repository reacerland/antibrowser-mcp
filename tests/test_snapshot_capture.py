import pytest

from antibrowser.snapshot import capture_from_page


@pytest.mark.asyncio
async def test_capture_returns_text_and_index(fresh_browser):
    local_site = fresh_browser
    from antibrowser import browser_state
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    text, idx_map = await capture_from_page(page)
    assert "[1]" in text
    assert len(idx_map) >= 7
    for i, info in idx_map.items():
        assert info["locator_key"] == f"[data-ab-idx='{i}']"


@pytest.mark.asyncio
async def test_capture_assigns_data_ab_idx_attr(fresh_browser):
    local_site = fresh_browser
    from antibrowser import browser_state
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await capture_from_page(page)
    count = await page.locator("[data-ab-idx='1']").count()
    assert count == 1


@pytest.mark.asyncio
async def test_capture_truncates_long_list(fresh_browser):
    local_site = fresh_browser
    from antibrowser import browser_state
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/long_list.html")
    text, idx_map = await capture_from_page(page)
    assert len(idx_map) == 50
    assert "more hidden" in text
