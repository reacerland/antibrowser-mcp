import pytest

from antibrowser import tools


@pytest.mark.asyncio
async def test_navigate_success(fresh_browser, local_site):
    result = await tools.navigate(f"{local_site}/form.html")
    assert result["ok"] is True
    assert result["final_url"].endswith("/form.html")
    assert result["title"] == "Form Page"


@pytest.mark.asyncio
async def test_navigate_follows_redirect(fresh_browser, local_site):
    result = await tools.navigate(f"{local_site}/article.html")
    assert result["ok"] is True
    assert result["final_url"].endswith("/article.html")


@pytest.mark.asyncio
async def test_navigate_invalid_url_returns_error(fresh_browser):
    result = await tools.navigate("http://127.0.0.1:1/never-resolves")
    assert result["ok"] is False
    assert result["error"] in ("navigate_timeout", "navigation_failed")
