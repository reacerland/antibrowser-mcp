from pathlib import Path

from antibrowser.config import Config, load_config


def test_defaults(monkeypatch):
    import antibrowser.config as c
    c._config = None
    for k in [
        "ANTIBROWSER_DATA_DIR", "ANTIBROWSER_HEADLESS",
        "ANTIBROWSER_NAV_TIMEOUT_MS", "ANTIBROWSER_LICENSE_KEY",
        "ANTIBROWSER_PROXY",
    ]:
        monkeypatch.delenv(k, raising=False)
    cfg = load_config()
    assert cfg.headless is True
    assert cfg.nav_timeout_ms == 30000
    assert cfg.license_key is None
    assert cfg.proxy is None
    assert cfg.data_dir == Path.home() / ".antibrowser" / "data-dir"


def test_env_overrides(monkeypatch, tmp_path):
    import antibrowser.config as c
    c._config = None
    d = tmp_path / "alt"
    monkeypatch.setenv("ANTIBROWSER_DATA_DIR", str(d))
    monkeypatch.setenv("ANTIBROWSER_HEADLESS", "0")
    monkeypatch.setenv("ANTIBROWSER_NAV_TIMEOUT_MS", "15000")
    monkeypatch.setenv("ANTIBROWSER_LICENSE_KEY", "LIC123")
    monkeypatch.setenv("ANTIBROWSER_PROXY", "http://127.0.0.1:8888")
    cfg = load_config()
    assert cfg.data_dir == d
    assert cfg.headless is False
    assert cfg.nav_timeout_ms == 15000
    assert cfg.license_key == "LIC123"
    assert cfg.proxy == "http://127.0.0.1:8888"


def test_user_expansion(monkeypatch):
    import antibrowser.config as c
    c._config = None
    monkeypatch.setenv("ANTIBROWSER_DATA_DIR", "~/custom-profile")
    cfg = load_config()
    assert str(cfg.data_dir).startswith(str(Path.home()))


def test_singleton_after_first_load(monkeypatch):
    import antibrowser.config as c
    c._config = None
    monkeypatch.delenv("ANTIBROWSER_HEADLESS", raising=False)
    first = load_config()
    second = load_config()
    assert first is second
