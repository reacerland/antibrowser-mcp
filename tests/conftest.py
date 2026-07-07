"""Shared pytest fixtures.

`tmp_profile` isolates browser data dir to tmp_path so tests never touch the
real user profile at ~/.antibrowser/data-dir.

`local_site` starts an http.server on a free port serving tests/fixtures/.

`fresh_browser` resets BrowserState against the isolated profile, yields,
then forces close on teardown.
"""
from __future__ import annotations

import http.server
import socket
import threading
from pathlib import Path

import pytest


@pytest.fixture
def tmp_profile(monkeypatch, tmp_path):
    """Point ANTIBROWSER_DATA_DIR at a per-test tmp dir."""
    data_dir = tmp_path / "profile"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("ANTIBROWSER_DATA_DIR", str(data_dir))
    from antibrowser import config as config_mod
    config_mod._config = None
    yield data_dir
    config_mod._config = None


@pytest.fixture
def local_site():
    """Serve tests/fixtures/ on a free localhost port; yield base URL."""
    fixtures_dir = Path(__file__).parent / "fixtures"
    handler = lambda *a, **kw: http.server.SimpleHTTPRequestHandler(
        *a, directory=str(fixtures_dir), **kw
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
async def fresh_browser(tmp_profile, local_site):
    """Reset BrowserState; yield local_site URL; close on teardown."""
    from antibrowser import browser_state
    browser_state._state = None
    yield local_site
    await browser_state.close()
    browser_state._state = None
