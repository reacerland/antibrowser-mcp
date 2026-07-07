import pytest

from antibrowser import browser_state


@pytest.mark.asyncio
async def test_get_page_lazy_launches(fresh_browser):
    assert browser_state._state is None
    page = await browser_state.get_page()
    assert page is not None
    assert browser_state._state is not None
    assert browser_state._state.context is not None


@pytest.mark.asyncio
async def test_get_page_returns_same_page(fresh_browser):
    p1 = await browser_state.get_page()
    p2 = await browser_state.get_page()
    assert p1 is p2


@pytest.mark.asyncio
async def test_is_stale_true_before_snapshot(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    assert browser_state.is_stale() is True


@pytest.mark.asyncio
async def test_close_resets_state(fresh_browser):
    await browser_state.get_page()
    await browser_state.close()
    assert browser_state._state is None


@pytest.mark.asyncio
async def test_close_is_idempotent(fresh_browser):
    await browser_state.get_page()
    await browser_state.close()
    await browser_state.close()
