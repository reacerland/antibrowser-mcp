import time

import pytest

from antibrowser import tools, browser_state


@pytest.mark.asyncio
async def test_set_headed_restarts_headless_flag(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.set_headed(True)
    assert result["ok"] is True
    assert result["restarted"] is True
    assert result["headless"] is False
    assert browser_state.is_stale() is True


@pytest.mark.asyncio
async def test_set_headed_preserves_cookies(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await page.context.add_cookies([{
        "name": "lc", "value": "v",
        "domain": "127.0.0.1", "path": "/",
        "expires": time.time() + 3600,
    }])
    await tools.set_headed(True)
    page2 = await browser_state.get_page()
    await page2.goto(f"{local_site}/article.html")
    names = [c["name"] for c in await page2.context.cookies()]
    assert "lc" in names
    await tools.set_headed(False)


@pytest.mark.asyncio
async def test_close_via_tool(fresh_browser):
    await tools.navigate("about:blank")
    result = await tools.close()
    assert result["ok"] is True
    assert browser_state._state is None
