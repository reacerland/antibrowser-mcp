import pytest

from antibrowser import tools, browser_state


@pytest.mark.asyncio
async def test_snapshot_returns_text_and_marks_state(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.snapshot()
    assert result["ok"] is True
    assert isinstance(result["tree"], str)
    assert "[1]" in result["tree"]
    assert result["count"] >= 7
    assert result["url"].endswith("/form.html")
    assert result["title"] == "Form Page"
    assert browser_state.is_stale() is False


@pytest.mark.asyncio
async def test_snapshot_truncates(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/long_list.html")
    result = await tools.snapshot()
    assert result["ok"] is True
    assert result["count"] == 50
    assert result["truncated"] is True


@pytest.mark.asyncio
async def test_snapshot_after_nav_invalidates_prior(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    await tools.snapshot()
    await tools.navigate(f"{local_site}/article.html")
    assert browser_state.is_stale() is True
