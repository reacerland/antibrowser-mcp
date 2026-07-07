import pytest

from antibrowser import browser_state


@pytest.fixture
def mock_cloakbrowser(monkeypatch):
    """Replace launch_persistent_context_async with a recorder."""
    calls = {"kwargs": [], "contexts": []}

    class FakePage:
        url = "about:blank"

        async def title(self):
            return ""

    class FakeContext:
        pages = [FakePage()]

        async def new_page(self):
            return FakePage()

        async def close(self):
            pass

    async def fake_launch(**kwargs):
        calls["kwargs"].append(kwargs)
        ctx = FakeContext()
        calls["contexts"].append(ctx)
        return ctx

    monkeypatch.setattr(
        "cloakbrowser.launch_persistent_context_async", fake_launch
    )
    return calls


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


@pytest.mark.asyncio
async def test_launch_passes_humanize_to_cloakbrowser(
    tmp_profile, mock_cloakbrowser
):
    browser_state._state = None
    state = browser_state._new_state(headless=True, humanize=True)
    await browser_state._launch(state)
    last_kwargs = mock_cloakbrowser["kwargs"][-1]
    assert last_kwargs["humanize"] is True
    assert last_kwargs["headless"] is True


@pytest.mark.asyncio
async def test_restart_preserves_humanize_when_none(
    tmp_profile, mock_cloakbrowser
):
    browser_state._state = browser_state._new_state(headless=True, humanize=True)
    await browser_state._launch(browser_state._state)
    new_state = await browser_state.restart(headless=False)
    assert new_state.humanize is True
    assert mock_cloakbrowser["kwargs"][-1]["humanize"] is True


@pytest.mark.asyncio
async def test_restart_overrides_humanize(
    tmp_profile, mock_cloakbrowser
):
    browser_state._state = browser_state._new_state(headless=True, humanize=True)
    await browser_state._launch(browser_state._state)
    new_state = await browser_state.restart(headless=False, humanize=False)
    assert new_state.humanize is False
    assert mock_cloakbrowser["kwargs"][-1]["humanize"] is False
