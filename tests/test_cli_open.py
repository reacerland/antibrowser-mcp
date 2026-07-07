import pytest

from antibrowser import cli, config as config_mod


@pytest.mark.asyncio
async def test_open_command_launches_headed_and_closes_cleanly(
    fresh_browser, local_site, monkeypatch
):
    """open_command launches a real browser, waits for Enter, closes."""
    monkeypatch.setattr("builtins.input", lambda: "")

    code = await cli.open_command([f"{local_site}/form.html"])
    assert code == 0


@pytest.mark.asyncio
async def test_open_command_writes_profile_state(
    tmp_profile, local_site, monkeypatch
):
    """After close, the profile dir contains a Default/ subdir."""
    monkeypatch.setattr("builtins.input", lambda: "")
    config_mod._config = None

    code = await cli.open_command([f"{local_site}/form.html"])
    assert code == 0
    assert (tmp_profile / "Default").exists()


@pytest.mark.asyncio
async def test_open_command_no_urls_uses_about_blank(
    tmp_profile, monkeypatch
):
    """No URLs → still launches and closes cleanly."""
    monkeypatch.setattr("builtins.input", lambda: "")
    config_mod._config = None

    code = await cli.open_command([])
    assert code == 0


@pytest.mark.asyncio
async def test_open_command_profile_locked_returns_2(
    fresh_browser, local_site, monkeypatch
):
    """If the profile is already in use, exit code is 2."""
    from antibrowser import browser_state
    # Hold a context open against the same profile dir.
    await browser_state.get_page()
    monkeypatch.setattr("builtins.input", lambda: "")

    code = await cli.open_command([f"{local_site}/form.html"])
    assert code == 2
