"""Configuration loaded once from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    data_dir: Path
    headless: bool
    nav_timeout_ms: int
    license_key: str | None
    proxy: str | None
    humanize: bool = False


_config: Config | None = None


def load_config() -> Config:
    """Read env once and cache. Tests reset via `_config = None`."""
    global _config
    if _config is not None:
        return _config
    data_dir_str = os.environ.get(
        "ANTIBROWSER_DATA_DIR",
        str(Path.home() / ".antibrowser" / "data-dir"),
    )
    cfg = Config(
        data_dir=Path(os.path.expanduser(data_dir_str)),
        headless=os.environ.get("ANTIBROWSER_HEADLESS", "1") != "0",
        nav_timeout_ms=int(os.environ.get("ANTIBROWSER_NAV_TIMEOUT_MS", "30000")),
        license_key=os.environ.get("ANTIBROWSER_LICENSE_KEY"),
        proxy=os.environ.get("ANTIBROWSER_PROXY"),
        humanize=os.environ.get("ANTIBROWSER_HUMANIZE", "0") == "1",
    )
    _config = cfg
    return cfg
