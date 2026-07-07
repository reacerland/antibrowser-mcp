import time

import pytest

from antibrowser import browser_state


def _future_expires(seconds: int = 3600) -> float:
    return time.time() + seconds


@pytest.mark.asyncio
async def test_cookie_persists_across_close(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await page.context.add_cookies([{
        "name": "abtest", "value": "persisted",
        "domain": "127.0.0.1", "path": "/",
        "expires": _future_expires(),
    }])
    await browser_state.close()

    page2 = await browser_state.get_page()
    await page2.goto(f"{local_site}/article.html")
    names = [c["name"] for c in await page2.context.cookies()]
    assert "abtest" in names


@pytest.mark.asyncio
async def test_local_storage_persists(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await page.evaluate("localStorage.setItem('antibrowser_test', 'hello')")
    await browser_state.close()

    page2 = await browser_state.get_page()
    await page2.goto(f"{local_site}/form.html")
    val = await page2.evaluate("localStorage.getItem('antibrowser_test')")
    assert val == "hello"


@pytest.mark.asyncio
async def test_set_headed_restarts_preserving_profile(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await page.context.add_cookies([{
        "name": "headed_test", "value": "yes",
        "domain": "127.0.0.1", "path": "/",
        "expires": _future_expires(),
    }])

    state = await browser_state.restart(headless=False)
    assert state.headless is False

    page2 = state.page
    await page2.goto(f"{local_site}/article.html")
    names = [c["name"] for c in await page2.context.cookies()]
    assert "headed_test" in names

    await browser_state.restart(headless=True)


@pytest.mark.asyncio
async def test_data_dir_uses_env(fresh_browser, tmp_profile):
    await browser_state.get_page()
    assert tmp_profile.exists()
