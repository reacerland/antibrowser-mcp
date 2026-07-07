import pytest

from antibrowser import tools, browser_state


async def _snap_find(predicate):
    await tools.snapshot()
    state = browser_state.get_state()
    return next(i for i, n in state.index_map.items() if predicate(n))


@pytest.mark.asyncio
async def test_get_text_full_page(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/article.html")
    result = await tools.get_text()
    assert result["ok"] is True
    assert "Tiny Article" in result["text"]
    assert "first paragraph" in result["text"]


@pytest.mark.asyncio
async def test_get_text_by_index(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/article.html")
    idx = await _snap_find(lambda n: n["role"] == "heading" and "Tiny Article" in n["name"])
    result = await tools.get_text(idx)
    assert result["ok"] is True
    assert "Tiny Article" in result["text"]
    assert "first paragraph" not in result["text"]


@pytest.mark.asyncio
async def test_get_text_stale(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/article.html")
    idx = await _snap_find(lambda n: n["role"] == "heading")
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.get_text(idx)
    assert result["ok"] is False
    assert result["error"] == "stale_snapshot"


@pytest.mark.asyncio
async def test_back_and_forward(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    await tools.navigate(f"{local_site}/article.html")
    r1 = await tools.back()
    assert r1["ok"] is True
    assert r1["current_url"].endswith("/form.html")
    r2 = await tools.forward()
    assert r2["ok"] is True
    assert r2["current_url"].endswith("/article.html")
