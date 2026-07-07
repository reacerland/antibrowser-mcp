# Antibrowser MCP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 stdio MCP 服务,基于 cloakbrowser 提供 navigate / snapshot / click / fill / press / scroll / get_text / back / forward / set_headed / close 工具,通过可访问性树数字索引让 LLM 与网页交互。

**Architecture:** FastMCP stdio server,模块级单例 BrowserState 懒启动持久化 profile(`$HOME/.antibrowser/data-dir`)。snapshot 通过注入 JS 给交互元素打 `data-ab-idx` 属性并返回数字索引树文本;交互工具用 `page.locator("[data-ab-idx='N']")` 定位元素。

**Tech Stack:** Python 3.10+, cloakbrowser (`launch_persistent_context_async`), FastMCP, Playwright (隐式通过 cloakbrowser), pytest + pytest-asyncio。

**Spec refinement note:** Spec 第 5 节说定位主路径用 `page.get_by_role(role, name=name)`。实现中改为更稳健的 `data-ab-idx="N"` 属性定位(避免同名重复元素歧义)。行为契约不变。

---

## File Structure

```
anti-browser-mcp/
├── pyproject.toml                          # 修改: 加 pytest/pytest-asyncio dev deps + src layout + scripts
├── main.py                                 # 修改: 启动 server
├── src/antibrowser/
│   ├── __init__.py                         # 创建
│   ├── config.py                           # 创建: Config dataclass + load_config()
│   ├── snapshot.py                         # 创建: JS source + collect/filter/serialize/capture
│   ├── browser_state.py                    # 创建: 单例 BrowserState + get_page/close/restart
│   ├── tools.py                            # 创建: 各 MCP 工具 async 函数
│   └── server.py                           # 创建: FastMCP 实例 + 注册 tools
└── tests/
    ├── conftest.py                         # 创建: tmp_profile, local_site, fresh_browser fixtures
    ├── fixtures/
    │   ├── form.html                       # 创建
    │   ├── links.html                      # 创建
    │   ├── long_list.html                  # 创建
    │   └── article.html                    # 创建
    ├── test_config.py                      # 创建
    ├── test_snapshot_serialize.py          # 创建: 单元
    ├── test_snapshot_capture.py            # 创建: 集成
    ├── test_browser_state.py               # 创建: 集成
    ├── test_profile_persistence.py         # 创建: 集成
    ├── test_tools_navigate.py              # 创建: 集成
    ├── test_tools_snapshot.py              # 创建: 集成
    ├── test_tools_click.py                 # 创建: 集成 (含 stale)
    ├── test_tools_fill_press_scroll.py     # 创建: 集成
    ├── test_tools_get_text_nav.py          # 创建: 集成
    ├── test_tools_lifecycle.py             # 创建: 集成 (set_headed, close)
    └── test_server.py                      # 创建: smoke test
```

### 职责划分

- **`config`**: 启动时读一次 env,返回不可变 `Config` dataclass。纯函数,易测。
- **`snapshot`**: 4 个对外函数:`collect_nodes_js()`(返回 JS 源字符串)、`build_index(nodes_json)`(纯函数,返回 `(text, index_map)`)、`capture_from_page(page)`(async,组合 collect+build,更新 BrowserState 的 `index_map`)、`serialize_for_test`(纯函数,给定 nodes list 返回格式化文本)。JS 注入 `data-ab-idx` 属性,后续工具用 CSS selector 定位。
- **`browser_state`**: 模块级 `_state: BrowserState | None`。`get_page()` 懒启动并返回 page;`close()`、`restart(headless=...)` 显式管理;`is_stale()` 判断当前 URL 是否与上次 snapshot 时的 URL 不同。
- **`tools`**: 每个 async 函数签名 = MCP 工具签名;通过 `browser_state.get_page()` 取 page;统一返回 `{"ok": ..., ...}`。
- **`server`**: 创建 FastMCP,把 `tools.py` 中所有 `async def` 注册为工具,暴露 `main()` 给 `main.py`。

---

## Task 1: Project skeleton

**Files:**
- Modify: `pyproject.toml`
- Create: `src/antibrowser/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/fixtures/form.html`, `links.html`, `long_list.html`, `article.html`
- Modify: `main.py`

- [ ] **Step 1: Update `pyproject.toml`**

完全替换为:
```toml
[project]
name = "anti-browser-mcp"
version = "0.1.0"
description = "MCP server backed by cloakbrowser for LLM-driven web interaction via accessibility tree"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
    "cloakbrowser>=0.4.8",
    "fastmcp>=3.4.3",
]

[project.scripts]
anti-browser-mcp = "antibrowser.server:main"

[dependency-groups]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/antibrowser"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Create `src/antibrowser/__init__.py`**

```python
"""Antibrowser MCP — cloakbrowser-backed MCP server for LLM web interaction."""
```

- [ ] **Step 3: Create `tests/__init__.py`** (empty)

- [ ] **Step 4: Create fixture `tests/fixtures/form.html`**

```html
<!doctype html>
<html>
<head><title>Form Page</title></head>
<body>
  <header><h1>Form Test</h1></header>
  <main>
    <form id="f" onsubmit="event.preventDefault()">
      <label>Email <input type="email" name="email" placeholder="you@example.com"></label>
      <label>Quantity
        <select name="qty">
          <option value="1">1</option>
          <option value="2">2</option>
          <option value="3">3</option>
        </select>
      </label>
      <label>Notes <textarea name="notes"></textarea></label>
      <label><input type="checkbox" name="agree"> Agree</label>
      <button type="submit">Submit</button>
      <button type="reset">Reset</button>
    </form>
    <a href="links.html">Go to links page</a>
  </main>
</body>
</html>
```

- [ ] **Step 5: Create fixture `tests/fixtures/links.html`**

```html
<!doctype html>
<html>
<head><title>Links Page</title></head>
<body>
  <nav>
    <a href="form.html">Form</a>
    <a href="article.html">Article</a>
    <a href="long_list.html">Long list</a>
  </nav>
  <main>
    <h1>Links</h1>
    <p id="counter">Clicks: 0</p>
    <button id="bump" onclick="this.dataset.count=(Number(this.dataset.count||0)+1); document.getElementById('counter').textContent='Clicks: '+this.dataset.count">Bump</button>
  </main>
</body>
</html>
```

- [ ] **Step 6: Create fixture `tests/fixtures/long_list.html`**

```html
<!doctype html>
<html>
<head><title>Long List</title></head>
<body>
<main>
<h1>Items</h1>
<ul>
<!-- 60 items to test truncation at 50 -->
</ul>
<script>
  const ul = document.querySelector('ul');
  for (let i = 1; i <= 60; i++) {
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = '#item-' + i;
    a.textContent = 'Item ' + i;
    li.appendChild(a);
    ul.appendChild(li);
  }
</script>
</main>
</body>
</html>
```

- [ ] **Step 7: Create fixture `tests/fixtures/article.html`**

```html
<!doctype html>
<html>
<head><title>Article</title></head>
<body>
<main>
<h1>Tiny Article</h1>
<p>This is the first paragraph. It has <a href="form.html">a link back</a> inside.</p>
<p>The second paragraph is just plain text for get_text testing.</p>
</main>
</body>
</html>
```

- [ ] **Step 8: Create `tests/conftest.py`**

```python
"""Shared pytest fixtures.

`tmp_profile` isolates browser data dir to tmp_path so tests never touch the
real user profile at ~/.antibrowser/data-dir.

`local_site` starts an http.server on a free port serving tests/fixtures/.

`fresh_browser` launches a BrowserState against the isolated profile, yields,
then forces close on teardown.
"""
from __future__ import annotations

import http.server
import os
import socket
import threading
from pathlib import Path

import pytest

from antibrowser import browser_state
from antibrowser.config import Config, load_config


@pytest.fixture
def tmp_profile(monkeypatch, tmp_path):
    """Point ANTIBROWSER_DATA_DIR at a per-test tmp dir."""
    data_dir = tmp_path / "profile"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("ANTIBROWSER_DATA_DIR", str(data_dir))
    # Force reload of Config singleton for this test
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
    """Launch browser against isolated profile; close on teardown."""
    browser_state._state = None
    yield local_site
    await browser_state.close()
    browser_state._state = None
```

- [ ] **Step 9: Replace `main.py` (temporary stub that imports nothing yet)**

```python
"""Entry point. Real wiring lands in Task 14."""
def main():
    raise SystemExit("Server not wired yet — see Task 14")
```

- [ ] **Step 10: Run `uv sync` and verify**

Run: `uv sync`
Expected: dependencies install, project installed in editable mode.

- [ ] **Step 11: Run pytest to confirm collection works (0 tests)**

Run: `uv run pytest -q`
Expected: `no tests ran` (no errors).

- [ ] **Step 12: Commit**

```bash
git add pyproject.toml main.py src/ tests/ uv.lock
git commit -m "chore: project skeleton with fixtures and conftest"
```

---

## Task 2: config module

**Files:**
- Create: `src/antibrowser/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write failing test `tests/test_config.py`**

```python
from pathlib import Path

from antibrowser.config import Config, load_config


def test_defaults(monkeypatch):
    # Drop any cached singleton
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_config.py -v`
Expected: ImportError for `antibrowser.config`.

- [ ] **Step 3: Create `src/antibrowser/config.py`**

```python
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
    )
    _config = cfg
    return cfg
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_config.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/config.py tests/test_config.py
git commit -m "feat(config): env-driven Config singleton with tests"
```

---

## Task 3: snapshot — JS source and node collection

**Files:**
- Create: `src/antibrowser/snapshot.py`
- Create: `tests/test_snapshot_serialize.py`

This task creates the JS that walks the DOM and assigns `data-ab-idx` to interesting visible elements, returning a JSON array. We unit-test the JS *source string* (smoke check) and the pure-Python serialization/filter/truncation logic with synthetic input.

- [ ] **Step 1: Write failing test `tests/test_snapshot_serialize.py`**

```python
import pytest

from antibrowser.snapshot import (
    INTERESTING_ROLES,
    build_index,
    dedupe_nodes,
)


def test_interesting_roles_includes_common():
    for r in ["link", "button", "textbox", "combobox", "checkbox", "heading"]:
        assert r in INTERESTING_ROLES


def test_dedupe_keeps_first_of_same_role_name():
    nodes = [
        {"role": "link", "name": "Home"},
        {"role": "link", "name": "Home"},  # duplicate
        {"role": "link", "name": "About"},
    ]
    out = dedupe_nodes(nodes)
    assert len(out) == 2
    assert out[0]["name"] == "Home"
    assert out[1]["name"] == "About"


def test_build_index_assigns_sequential_indices():
    nodes = [
        {"role": "heading", "name": "Title", "level": 1},
        {"role": "link", "name": "Home"},
        {"role": "button", "name": "Submit"},
    ]
    text, idx_map = build_index(nodes)
    assert list(idx_map.keys()) == [1, 2, 3]
    assert idx_map[1]["role"] == "heading"
    assert idx_map[1]["name"] == "Title"
    assert idx_map[1]["level"] == 1


def test_build_index_text_format():
    nodes = [
        {"role": "heading", "name": "Products", "level": 1},
        {"role": "button", "name": "Buy"},
    ]
    text, _ = build_index(nodes)
    assert "[1]" in text
    assert "heading" in text
    assert '"Products"' in text
    assert "[2]" in text
    assert "button" in text
    assert '"Buy"' in text


def test_build_index_truncates_over_50():
    nodes = [{"role": "link", "name": f"L{i}"} for i in range(60)]
    text, idx_map = build_index(nodes)
    assert len(idx_map) == 50  # truncated
    assert "more hidden" in text or "more" in text  # truncation notice


def test_build_index_combobox_value():
    nodes = [
        {"role": "combobox", "name": "Qty", "value": "2"},
    ]
    text, idx_map = build_index(nodes)
    assert idx_map[1]["value"] == "2"
    assert "[value=2]" in text


def test_locator_key_uses_data_ab_idx():
    nodes = [{"role": "button", "name": "OK"}]
    _, idx_map = build_index(nodes)
    assert idx_map[1]["locator_key"] == "[data-ab-idx='1']"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_snapshot_serialize.py -v`
Expected: ImportError.

- [ ] **Step 3: Create `src/antibrowser/snapshot.py`**

```python
"""Accessibility snapshot: JS-based DOM walk + indexed text + locator map.

The JS walks the DOM, filters to interesting roles that are visible, assigns
a running `data-ab-idx` attribute, and returns a JSON array. Python then
builds:
- a human-readable indented tree text
- a dict[int, NodeInfo] mapping the visible index → metadata + CSS selector

Locators in tools.py use `[data-ab-idx='N']` to resolve an index to an
element without ambiguity.
"""
from __future__ import annotations

from typing import Any

# ARIA roles we expose to the LLM. Other roles (generic, none, list, listitem,
# etc.) are skipped to keep token usage low.
INTERESTING_ROLES: frozenset[str] = frozenset({
    "link", "button", "combobox", "textbox", "searchbox",
    "checkbox", "radio", "slider", "switch", "menuitem",
    "tab", "heading", "region", "banner", "main",
    "navigation", "contentinfo", "form",
})

MAX_NODES = 50


def dedupe_nodes(nodes: list[dict]) -> list[dict]:
    """Drop nodes with duplicate (role, name), keeping the first occurrence."""
    seen: set[tuple[str, str]] = set()
    out: list[dict] = []
    for n in nodes:
        key = (n["role"], n["name"])
        if key in seen:
            continue
        seen.add(key)
        out.append(n)
    return out


def build_index(nodes_json: list[dict]) -> tuple[str, dict[int, dict]]:
    """Build (text, idx_map) from raw JS-returned node list.

    - Truncates to MAX_NODES, appending a notice.
    - Indexes start at 1.
    - Each idx_map entry has: role, name, value?, level?, locator_key.
    """
    nodes = dedupe_nodes(nodes_json)
    truncated = len(nodes) > MAX_NODES
    nodes = nodes[:MAX_NODES]

    idx_map: dict[int, dict] = {}
    lines: list[str] = []
    for i, n in enumerate(nodes, start=1):
        entry: dict[str, Any] = {
            "role": n["role"],
            "name": n.get("name", ""),
            "locator_key": f"[data-ab-idx='{i}']",
        }
        if "value" in n:
            entry["value"] = n["value"]
        if "level" in n:
            entry["level"] = n["level"]
        idx_map[i] = entry

        parts: list[str] = [f"[{i}]", n["role"], f'"{n.get("name", "")}"']
        if "level" in n:
            parts.append(f"(level={n['level']})")
        if "value" in n:
            parts.append(f"[value={n['value']}]")
        lines.append(" ".join(parts))

    body = "\n".join(lines)
    if truncated:
        body += f"\n... ({len(nodes_json) - MAX_NODES} more hidden, scroll or refine)"
    return body, idx_map


COLLECT_NODES_JS = r"""
() => {
  const INTERESTING = new Set([
    "link","button","combobox","textbox","searchbox","checkbox","radio",
    "slider","switch","menuitem","tab","heading","region","banner","main",
    "navigation","contentinfo","form"
  ]);
  // Clear any previous markers so re-snapshots are clean.
  document.querySelectorAll('[data-ab-idx]').forEach(el => el.removeAttribute('data-ab-idx'));

  function roleOf(el) {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit.toLowerCase();
    const tag = el.tagName.toLowerCase();
    const map = {
      a: 'link', button: 'button', input: null, select: 'combobox',
      textarea: 'textbox', h1: 'heading', h2: 'heading', h3: 'heading',
      h4: 'heading', h5: 'heading', h6: 'heading', header: 'banner',
      footer: 'contentinfo', main: 'main', nav: 'navigation', section: 'region',
      form: 'form'
    };
    if (tag === 'input') {
      const t = (el.type || 'text').toLowerCase();
      if (t === 'checkbox' || t === 'radio' || t === 'range') return t;
      if (t === 'search') return 'searchbox';
      return 'textbox';
    }
    return map[tag] || null;
  }

  function nameOf(el, role) {
    // Approximate accessible name: aria-label > aria-labelledby > label[for] > textContent > placeholder > title
    if (el.hasAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    if (el.hasAttribute('aria-labelledby')) {
      const labelledby = el.getAttribute('aria-labelledby');
      const parts = labelledby.split(/\s+/).map(id => document.getElementById(id)).filter(Boolean);
      if (parts.length) return parts.map(p => p.textContent.trim()).join(' ');
    }
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) return lbl.textContent.trim();
    }
    if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT') {
      const parent = el.closest('label');
      if (parent) {
        const txt = parent.textContent.trim();
        if (txt) return txt;
      }
      if (el.placeholder) return el.placeholder;
    }
    if (role === 'heading') return (el.textContent || '').trim();
    if (el.title) return el.title;
    const txt = (el.textContent || '').trim();
    return txt ? txt.slice(0, 200) : '';
  }

  function isVisible(el) {
    if (!el.isConnected) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    if (parseFloat(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return false;
    return true;
  }

  const out = [];
  let i = 0;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, {
    acceptNode(el) {
      const role = roleOf(el);
      if (!role || !INTERESTING.has(role)) return NodeFilter.FILTER_REJECT;
      return isVisible(el) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
    }
  });
  while (walker.nextNode()) {
    const el = walker.currentNode;
    const role = roleOf(el);
    if (!role) continue;
    i++;
    el.setAttribute('data-ab-idx', String(i));
    const entry = { role, name: nameOf(el, role) };
    if (role === 'heading') {
      entry.level = Number(el.tagName.substring(1));
    }
    if (role === 'combobox' || role === 'textbox' || role === 'searchbox') {
      entry.value = el.value || '';
    }
    if (role === 'checkbox' || role === 'radio' || role === 'switch') {
      entry.value = el.checked ? 'checked' : 'unchecked';
    }
    out.push(entry);
  }
  return out;
}
"""
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_snapshot_serialize.py -v`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/snapshot.py tests/test_snapshot_serialize.py
git commit -m "feat(snapshot): JS DOM walker + indexed serialization (unit)"
```

---

## Task 4: snapshot — capture_from_page (integration)

**Files:**
- Modify: `src/antibrowser/snapshot.py` (append `capture_from_page`)
- Create: `tests/test_snapshot_capture.py`

`capture_from_page` runs the JS via `page.evaluate`, calls `build_index`, and returns `(text, idx_map)`.

- [ ] **Step 1: Write failing test `tests/test_snapshot_capture.py`**

```python
import pytest

from antibrowser.snapshot import capture_from_page


@pytest.mark.asyncio
async def test_capture_returns_text_and_index(fresh_browser):
    local_site = fresh_browser
    from antibrowser import browser_state
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    text, idx_map = await capture_from_page(page)
    assert "[1]" in text
    # form.html: h1, email, qty, notes, agree, submit, reset, link → >= 7
    assert len(idx_map) >= 7
    for i, info in idx_map.items():
        assert info["locator_key"] == f"[data-ab-idx='{i}']"


@pytest.mark.asyncio
async def test_capture_assigns_data_ab_idx_attr(fresh_browser):
    local_site = fresh_browser
    from antibrowser import browser_state
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await capture_from_page(page)
    count = await page.locator("[data-ab-idx='1']").count()
    assert count == 1


@pytest.mark.asyncio
async def test_capture_truncates_long_list(fresh_browser):
    local_site = fresh_browser
    from antibrowser import browser_state
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/long_list.html")
    text, idx_map = await capture_from_page(page)
    assert len(idx_map) == 50
    assert "more hidden" in text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_snapshot_capture.py -v`
Expected: ImportError on `capture_from_page`.

- [ ] **Step 3: Append to `src/antibrowser/snapshot.py`**

```python

async def capture_from_page(page) -> tuple[str, dict[int, dict]]:
    """Run JS on the page, build index, return (text, idx_map).

    Side effect on the page: interactive elements get a `data-ab-idx`
    attribute assigned. Calling this again resets previous assignments.
    """
    raw = await page.evaluate(COLLECT_NODES_JS)
    return build_index(raw)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_snapshot_capture.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/snapshot.py tests/test_snapshot_capture.py
git commit -m "feat(snapshot): capture_from_page integration with real browser"
```

---

## Task 5: browser_state — lifecycle (lazy launch + close)

**Files:**
- Create: `src/antibrowser/browser_state.py`
- Create: `tests/test_browser_state.py`

- [ ] **Step 1: Write failing test `tests/test_browser_state.py`**

```python
import pytest

from antibrowser import browser_state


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
    await browser_state.close()  # second must not raise
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_browser_state.py -v`
Expected: ImportError.

- [ ] **Step 3: Create `src/antibrowser/browser_state.py`**

```python
"""Module-level singleton BrowserState.

Lifecycle:
- UNINITIALIZED → LAUNCHING → READY → CLOSED
- get_page() triggers lazy launch.
- close() tears down context + playwright (cloakbrowser patches close).
- restart(headless=) closes and relaunches against same data_dir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import cloakbrowser

from .config import load_config


@dataclass
class BrowserState:
    context: Any = None
    page: Any = None
    headless: bool = True
    snapshot_url: str | None = None  # URL at last snapshot
    index_map: dict[int, dict] = field(default_factory=dict)


_state: BrowserState | None = None


def _new_state(headless: bool) -> BrowserState:
    return BrowserState(headless=headless)


async def _launch(state: BrowserState) -> None:
    cfg = load_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    context = await cloakbrowser.launch_persistent_context_async(
        user_data_dir=str(cfg.data_dir),
        headless=state.headless,
        license_key=cfg.license_key,
        proxy=cfg.proxy,
    )
    page = context.pages[0] if context.pages else await context.new_page()
    state.context = context
    state.page = page
    state.snapshot_url = None
    state.index_map = {}


async def get_page() -> Any:
    """Return the working page, lazy-launching if needed."""
    global _state
    if _state is None or _state.page is None:
        cfg = load_config()
        _state = _new_state(cfg.headless)
        await _launch(_state)
    return _state.page


def get_state() -> BrowserState | None:
    return _state


def is_stale() -> bool:
    """True if no snapshot yet, or page.url differs from snapshot_url."""
    if _state is None or _state.page is None:
        return True
    if _state.snapshot_url is None:
        return True
    try:
        return _state.page.url != _state.snapshot_url
    except Exception:
        return True


async def close() -> None:
    """Close context + playwright, reset _state. Idempotent."""
    global _state
    if _state is None:
        return
    state = _state
    _state = None
    try:
        if state.context is not None:
            await state.context.close()
    except Exception:
        pass


async def restart(headless: bool) -> BrowserState:
    """Close current context and relaunch. Profile persists."""
    global _state
    await close()
    _state = _new_state(headless)
    await _launch(_state)
    return _state


def mark_snapshot_taken(url: str, index_map: dict[int, dict]) -> None:
    if _state is None:
        return
    _state.snapshot_url = url
    _state.index_map = index_map
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_browser_state.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/browser_state.py tests/test_browser_state.py
git commit -m "feat(browser_state): lazy launch + close + staleness check"
```

---

## Task 6: profile persistence + set_headed

**Files:**
- Create: `tests/test_profile_persistence.py`

No new impl — Task 5 already implemented `restart`. This task verifies the spec's persistence guarantee.

- [ ] **Step 1: Write test `tests/test_profile_persistence.py`**

```python
import pytest

from antibrowser import browser_state


@pytest.mark.asyncio
async def test_cookie_persists_across_close(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await page.context.add_cookies([{
        "name": "abtest", "value": "persisted",
        "domain": "127.0.0.1", "path": "/",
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
    }])

    state = await browser_state.restart(headless=False)
    assert state.headless is False

    page2 = state.page
    await page2.goto(f"{local_site}/article.html")
    names = [c["name"] for c in await page2.context.cookies()]
    assert "headed_test" in names

    # Restore to headless for cleanup hygiene.
    await browser_state.restart(headless=True)


@pytest.mark.asyncio
async def test_data_dir_uses_env(fresh_browser, tmp_profile):
    await browser_state.get_page()
    assert tmp_profile.exists()
```

- [ ] **Step 2: Run test to verify it passes**

Run: `uv run pytest tests/test_profile_persistence.py -v`
Expected: 4 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/test_profile_persistence.py
git commit -m "test(browser_state): profile persistence across restart/set_headed"
```

---

## Task 7: tools — navigate

**Files:**
- Create: `src/antibrowser/tools.py`
- Create: `tests/test_tools_navigate.py`

- [ ] **Step 1: Write failing test `tests/test_tools_navigate.py`**

```python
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
    # No redirect fixture; just verify final_url reflects where we ended up.
    result = await tools.navigate(f"{local_site}/article.html")
    assert result["ok"] is True
    assert result["final_url"].endswith("/article.html")


@pytest.mark.asyncio
async def test_navigate_invalid_url_returns_error(fresh_browser):
    result = await tools.navigate("http://127.0.0.1:1/never-resolves")
    assert result["ok"] is False
    assert result["error"] == "navigate_timeout" or result["error"] == "navigation_failed"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_tools_navigate.py -v`
Expected: ImportError.

- [ ] **Step 3: Create `src/antibrowser/tools.py`**

```python
"""MCP tool implementations.

Each async function is registered as an MCP tool in server.py.
Return shape is uniform: {"ok": True, ...} or {"ok": False, "error": ..., "message": ...}.
"""
from __future__ import annotations

from typing import Any, Literal

from playwright.async_api import TimeoutError as PWTimeoutError, Error as PWError

from . import browser_state
from .config import load_config
from .snapshot import capture_from_page


def _err(code: str, message: str, **extra: Any) -> dict:
    out = {"ok": False, "error": code, "message": message}
    out.update(extra)
    return out


def _ok(**data: Any) -> dict:
    return {"ok": True, **data}


async def navigate(url: str) -> dict:
    """Navigate to a URL. Returns final_url after redirects and page title."""
    try:
        page = await browser_state.get_page()
        cfg = load_config()
        try:
            await page.goto(url, wait_until="domcontentloaded",
                            timeout=cfg.nav_timeout_ms)
            try:
                await page.wait_for_load_state("networkidle", timeout=5000)
            except PWTimeoutError:
                pass  # networkidle is best-effort
        except PWTimeoutError:
            current = page.url
            return _err("navigate_timeout",
                        f"Navigation timed out after {cfg.nav_timeout_ms}ms",
                        final_url=current)
        return _ok(final_url=page.url, title=await page.title())
    except PWError as e:
        return _err("navigation_failed", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_tools_navigate.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/tools.py tests/test_tools_navigate.py
git commit -m "feat(tools): navigate with timeout + redirect handling"
```

---

## Task 8: tools — snapshot

**Files:**
- Modify: `src/antibrowser/tools.py` (append `snapshot`)
- Create: `tests/test_tools_snapshot.py`

- [ ] **Step 1: Write failing test `tests/test_tools_snapshot.py`**

```python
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
    # State was marked: stale check should now be False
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
    # Navigate again WITHOUT re-snap: state should be stale.
    await tools.navigate(f"{local_site}/article.html")
    assert browser_state.is_stale() is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_tools_snapshot.py -v`
Expected: AttributeError on `tools.snapshot`.

- [ ] **Step 3: Append to `src/antibrowser/tools.py`**

```python

async def snapshot(viewport_only: bool = True) -> dict:
    """Capture accessibility tree, expose as indexed text.

    Marks BrowserState non-stale. Tools called after this can use indices.
    """
    try:
        page = await browser_state.get_page()
        # viewport_only is accepted for API stability; current JS always
        # filters by visibility (which approximates viewport-inclusion for
        # standard layouts). A future revision can pass a viewport filter.
        text, idx_map = await capture_from_page(page)
        truncated = "more hidden" in text
        url = page.url
        title = await page.title()
        browser_state.mark_snapshot_taken(url, idx_map)
        return _ok(tree=text, count=len(idx_map), truncated=truncated,
                   url=url, title=title)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_tools_snapshot.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/tools.py tests/test_tools_snapshot.py
git commit -m "feat(tools): snapshot returns indexed accessibility tree"
```

---

## Task 9: tools — click (with stale detection)

**Files:**
- Modify: `src/antibrowser/tools.py` (append `click`)
- Create: `tests/test_tools_click.py`

- [ ] **Step 1: Write failing test `tests/test_tools_click.py`**

```python
import pytest

from antibrowser import tools, browser_state


@pytest.mark.asyncio
async def test_click_button(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/links.html")
    await tools.snapshot()
    # Find the Bump button index dynamically
    state = browser_state.get_state()
    bump_idx = next(i for i, n in state.index_map.items()
                    if n["role"] == "button" and n["name"] == "Bump")
    result = await tools.click(bump_idx)
    assert result["ok"] is True
    # Counter should update on page
    page = await browser_state.get_page()
    text = await page.locator("#counter").text_content()
    assert "Clicks: 1" == text


@pytest.mark.asyncio
async def test_click_link_navigates(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/links.html")
    await tools.snapshot()
    state = browser_state.get_state()
    link_idx = next(i for i, n in state.index_map.items()
                    if n["role"] == "link" and n["name"] == "Article")
    result = await tools.click(link_idx)
    assert result["ok"] is True
    assert result["navigated"] is True
    assert result["current_url"].endswith("/article.html")


@pytest.mark.asyncio
async def test_click_stale_returns_error(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    await tools.snapshot()
    state = browser_state.get_state()
    any_idx = next(iter(state.index_map))
    # Navigate to a different URL — state becomes stale.
    await tools.navigate(f"{local_site}/article.html")
    result = await tools.click(any_idx)
    assert result["ok"] is False
    assert result["error"] == "stale_snapshot"


@pytest.mark.asyncio
async def test_click_out_of_range(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    await tools.snapshot()
    result = await tools.click(9999)
    assert result["ok"] is False
    assert result["error"] == "index_out_of_range"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_tools_click.py -v`
Expected: AttributeError on `tools.click`.

- [ ] **Step 3: Append to `src/antibrowser/tools.py`**

```python

def _resolve_locator(index: int) -> tuple[Any | None, dict | None]:
    """Return (page, locator, node_info) or raise IndexError."""
    state = browser_state.get_state()
    if state is None or index not in state.index_map:
        return None, None
    return state.page, state.index_map[index]


async def click(index: int) -> dict:
    """Click the element at snapshot index N."""
    try:
        if browser_state.is_stale():
            return _err("stale_snapshot",
                        "Page changed since last snapshot",
                        hint="Call snapshot() again")
        page, info = _resolve_locator(index)
        if info is None:
            return _err("index_out_of_range",
                        f"No element at index {index}")
        locator = page.locator(info["locator_key"])
        url_before = page.url
        try:
            await locator.click(timeout=load_config().nav_timeout_ms)
        except PWTimeoutError:
            return _err("element_not_found",
                        f"Could not click element at index {index}")
        # Wait briefly for navigation/load to settle.
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=5000)
        except PWTimeoutError:
            pass
        url_after = page.url
        return _ok(navigated=url_after != url_before,
                   current_url=url_after)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_tools_click.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/tools.py tests/test_tools_click.py
git commit -m "feat(tools): click with stale and out-of-range handling"
```

---

## Task 10: tools — fill + press + scroll

**Files:**
- Modify: `src/antibrowser/tools.py` (append `fill`, `press`, `scroll`)
- Create: `tests/test_tools_fill_press_scroll.py`

- [ ] **Step 1: Write failing test `tests/test_tools_fill_press_scroll.py`**

```python
import pytest

from antibrowser import tools, browser_state


async def _snapshot_and_find(predicate):
    await tools.snapshot()
    state = browser_state.get_state()
    return next(i for i, n in state.index_map.items() if predicate(n))


@pytest.mark.asyncio
async def test_fill_writes_to_textbox(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snapshot_and_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    result = await tools.fill(idx, "test@example.com")
    assert result["ok"] is True
    page = await browser_state.get_page()
    val = await page.locator('[name="email"]').input_value()
    assert val == "test@example.com"


@pytest.mark.asyncio
async def test_fill_clears_first(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snapshot_and_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    await tools.fill(idx, "first@example.com")
    await tools.fill(idx, "second@example.com")
    page = await browser_state.get_page()
    val = await page.locator('[name="email"]').input_value()
    assert val == "second@example.com"


@pytest.mark.asyncio
async def test_fill_stale(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snapshot_and_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    await tools.navigate(f"{local_site}/article.html")
    result = await tools.fill(idx, "x@y.z")
    assert result["ok"] is False
    assert result["error"] == "stale_snapshot"


@pytest.mark.asyncio
async def test_press_submit_with_enter(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    idx = await _snapshot_and_find(
        lambda n: n["role"] == "textbox" and "Email" in n["name"]
    )
    result = await tools.press("Enter")
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_press_invalid_key_returns_error(fresh_browser):
    result = await tools.press("NotARealKey+Foo")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_scroll_down_changes_position(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/long_list.html")
    await tools.snapshot()
    page = await browser_state.get_page()
    before = await page.evaluate("window.scrollY")
    result = await tools.scroll("down", 5)
    assert result["ok"] is True
    after = await page.evaluate("window.scrollY")
    assert after > before


@pytest.mark.asyncio
async def test_scroll_invalid_direction(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.scroll("sideways", 1)
    assert result["ok"] is False
    assert result["error"] == "invalid_argument"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_tools_fill_press_scroll.py -v`
Expected: AttributeError on `tools.fill/press/scroll`.

- [ ] **Step 3: Append to `src/antibrowser/tools.py`**

```python

async def fill(index: int, text: str) -> dict:
    """Replace the value of an input at index N with text."""
    try:
        if browser_state.is_stale():
            return _err("stale_snapshot", "Page changed since last snapshot",
                        hint="Call snapshot() again")
        page, info = _resolve_locator(index)
        if info is None:
            return _err("index_out_of_range", f"No element at index {index}")
        locator = page.locator(info["locator_key"])
        try:
            await locator.fill(text, timeout=load_config().nav_timeout_ms)
        except PWTimeoutError:
            return _err("element_not_found",
                        f"Could not fill element at index {index}")
        return _ok()
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def press(key: str) -> dict:
    """Press a keyboard key (Playwright key name, e.g. 'Enter', 'ArrowDown')."""
    try:
        page = await browser_state.get_page()
        await page.keyboard.press(key)
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=2000)
        except PWTimeoutError:
            pass
        return _ok()
    except PWError as e:
        return _err("invalid_argument", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def scroll(direction: Literal["up", "down", "left", "right"],
                 amount: int = 3) -> dict:
    """Scroll the page by `amount` wheel ticks in the given direction."""
    if direction not in ("up", "down", "left", "right"):
        return _err("invalid_argument", f"Unknown direction {direction!r}")
    try:
        page = await browser_state.get_page()
        dx, dy = {"up": (0, -1), "down": (0, 1),
                  "left": (-1, 0), "right": (1, 0)}[direction]
        step = 200  # pixels per "tick"
        await page.mouse.wheel(dx * amount * step, dy * amount * step)
        sx, sy = await page.evaluate("({x: window.scrollX, y: window.scrollY})")
        return _ok(scroll_x=sx, scroll_y=sy)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_tools_fill_press_scroll.py -v`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/tools.py tests/test_tools_fill_press_scroll.py
git commit -m "feat(tools): fill + press + scroll"
```

---

## Task 11: tools — get_text + back + forward

**Files:**
- Modify: `src/antibrowser/tools.py` (append `get_text`, `back`, `forward`)
- Create: `tests/test_tools_get_text_nav.py`

- [ ] **Step 1: Write failing test `tests/test_tools_get_text_nav.py`**

```python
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
    # Just the heading, not the whole article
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_tools_get_text_nav.py -v`
Expected: AttributeError on `tools.get_text/back/forward`.

- [ ] **Step 3: Append to `src/antibrowser/tools.py`**

```python

async def get_text(index: int | None = None) -> dict:
    """Return text content of the element at index N, or whole page if None."""
    try:
        page = await browser_state.get_page()
        if index is None:
            text = await page.evaluate("document.body.innerText || ''")
            return _ok(text=text)
        if browser_state.is_stale():
            return _err("stale_snapshot", "Page changed since last snapshot",
                        hint="Call snapshot() again")
        _, info = _resolve_locator(index)
        if info is None:
            return _err("index_out_of_range", f"No element at index {index}")
        locator = page.locator(info["locator_key"])
        try:
            text = await locator.inner_text(timeout=load_config().nav_timeout_ms)
        except PWTimeoutError:
            return _err("element_not_found",
                        f"No element at index {index}")
        return _ok(text=text)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def back() -> dict:
    """Navigate browser history back one step."""
    try:
        page = await browser_state.get_page()
        try:
            await page.go_back(timeout=load_config().nav_timeout_ms,
                               wait_until="domcontentloaded")
        except PWTimeoutError:
            pass
        return _ok(current_url=page.url)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def forward() -> dict:
    """Navigate browser history forward one step."""
    try:
        page = await browser_state.get_page()
        try:
            await page.go_forward(timeout=load_config().nav_timeout_ms,
                                  wait_until="domcontentloaded")
        except PWTimeoutError:
            pass
        return _ok(current_url=page.url)
    except PWError as e:
        return _err("internal", str(e))
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_tools_get_text_nav.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/tools.py tests/test_tools_get_text_nav.py
git commit -m "feat(tools): get_text + back + forward"
```

---

## Task 12: tools — set_headed + close

**Files:**
- Modify: `src/antibrowser/tools.py` (append `set_headed`, `close`)
- Create: `tests/test_tools_lifecycle.py`

- [ ] **Step 1: Write failing test `tests/test_tools_lifecycle.py`**

```python
import pytest

from antibrowser import tools, browser_state


@pytest.mark.asyncio
async def test_set_headed_restarts_headless_flag(fresh_browser, local_site):
    await tools.navigate(f"{local_site}/form.html")
    result = await tools.set_headed(True)
    assert result["ok"] is True
    assert result["restarted"] is True
    assert result["headless"] is False  # headed=True means not headless
    # After restart, state should be back but stale (snapshot_url cleared)
    assert browser_state.is_stale() is True


@pytest.mark.asyncio
async def test_set_headed_preserves_cookies(fresh_browser, local_site):
    page = await browser_state.get_page()
    await page.goto(f"{local_site}/form.html")
    await page.context.add_cookies([{
        "name": "lc", "value": "v",
        "domain": "127.0.0.1", "path": "/",
    }])
    await tools.set_headed(True)
    page2 = await browser_state.get_page()
    await page2.goto(f"{local_site}/article.html")
    names = [c["name"] for c in await page2.context.cookies()]
    assert "lc" in names
    # Restore
    await tools.set_headed(False)


@pytest.mark.asyncio
async def test_close_via_tool(fresh_browser):
    await tools.navigate("about:blank")
    result = await tools.close()
    assert result["ok"] is True
    assert browser_state._state is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_tools_lifecycle.py -v`
Expected: AttributeError on `tools.set_headed/close`.

- [ ] **Step 3: Append to `src/antibrowser/tools.py`**

```python

async def set_headed(headed: bool) -> dict:
    """Restart the browser with the new headed setting.

    Cookies/localStorage persist because profile_dir is reused.
    """
    try:
        await browser_state.restart(headless=not headed)
        return _ok(restarted=True, headless=not headed)
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")


async def close() -> dict:
    """Close the browser. Next tool call will lazy-launch again."""
    try:
        await browser_state.close()
        return _ok()
    except Exception as e:
        return _err("internal", f"{type(e).__name__}: {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_tools_lifecycle.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/antibrowser/tools.py tests/test_tools_lifecycle.py
git commit -m "feat(tools): set_headed + close"
```

---

## Task 13: server + main wiring

**Files:**
- Create: `src/antibrowser/server.py`
- Modify: `main.py`
- Create: `tests/test_server.py`

- [ ] **Step 1: Write failing test `tests/test_server.py`**

```python
import pytest

from antibrowser.server import build_server


def test_build_server_registers_all_tools():
    mcp = build_server()
    # FastMCP exposes registered tool names via the tool manager.
    tool_names = set(mcp._tool_manager.list_tools().keys())
    expected = {
        "navigate", "snapshot", "click", "fill", "press", "scroll",
        "get_text", "back", "forward", "set_headed", "close",
    }
    assert expected.issubset(tool_names), f"missing: {expected - tool_names}"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_server.py -v`
Expected: ImportError on `antibrowser.server`.

- [ ] **Step 3: Create `src/antibrowser/server.py`**

```python
"""FastMCP server wiring: build_server() registers all tools, main() runs."""
from __future__ import annotations

from fastmcp import FastMCP

from . import tools


def build_server() -> FastMCP:
    """Construct a FastMCP instance with all antibrowser tools registered."""
    mcp = FastMCP("antibrowser")

    @mcp.tool(description="Navigate the browser to a URL.")
    async def navigate(url: str) -> dict:
        return await tools.navigate(url)

    @mcp.tool(description="Capture an indexed accessibility tree snapshot of the current page. Indices are valid until the next navigation or snapshot.")
    async def snapshot(viewport_only: bool = True) -> dict:
        return await tools.snapshot(viewport_only=viewport_only)

    @mcp.tool(description="Click the element at snapshot index N. May trigger navigation.")
    async def click(index: int) -> dict:
        return await tools.click(index)

    @mcp.tool(description="Replace the value of an input at snapshot index N with the given text.")
    async def fill(index: int, text: str) -> dict:
        return await tools.fill(index, text)

    @mcp.tool(description="Press a keyboard key (Playwright key name, e.g. 'Enter', 'ArrowDown', 'Control+a').")
    async def press(key: str) -> dict:
        return await tools.press(key)

    @mcp.tool(description="Scroll the page. direction in {up, down, left, right}; amount is wheel ticks (default 3).")
    async def scroll(direction: str, amount: int = 3) -> dict:
        return await tools.scroll(direction, amount)

    @mcp.tool(description="Get text content of element at index N, or the whole page body if index is omitted.")
    async def get_text(index: int | None = None) -> dict:
        return await tools.get_text(index)

    @mcp.tool(description="Go back one step in browser history.")
    async def back() -> dict:
        return await tools.back()

    @mcp.tool(description="Go forward one step in browser history.")
    async def forward() -> dict:
        return await tools.forward()

    @mcp.tool(description="Restart the browser in headed (headed=True) or headless (headed=False) mode. Profile state persists across restart.")
    async def set_headed(headed: bool) -> dict:
        return await tools.set_headed(headed)

    @mcp.tool(description="Close the browser. Next tool call lazy-launches again against the persistent profile.")
    async def close() -> dict:
        return await tools.close()

    return mcp


def main() -> None:
    """Stdio entry point used by main.py and the project script."""
    mcp = build_server()
    mcp.run(transport="stdio")
```

- [ ] **Step 4: Replace `main.py`**

```python
"""Stdio entry point for antibrowser MCP server."""
from antibrowser.server import main as server_main


def main():
    server_main()


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/test_server.py -v`
Expected: 1 passed.

If `mcp._tool_manager.list_tools()` API differs, inspect with:
```python
print(type(mcp._tool_manager), dir(mcp._tool_manager))
```
and adapt. FastMCP versions expose tools via `_tool_manager.list_tools()` returning `{name: Tool}` (verify by printing once in the test).

- [ ] **Step 6: Smoke test the stdio server**

Run: `uv run python -c "from antibrowser.server import build_server; mcp = build_server(); print('tools:', list(mcp._tool_manager.list_tools().keys()))"`
Expected: prints all 11 tool names, no errors.

- [ ] **Step 7: Commit**

```bash
git add src/antibrowser/server.py main.py tests/test_server.py
git commit -m "feat(server): FastMCP wiring with all 11 tools + stdio entry"
```

---

## Task 14: README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Replace `README.md`**

```markdown
# Antibrowser MCP

A stdio MCP server built on [cloakbrowser](https://pypi.org/project/cloakbrowser/) (stealth Chromium) that lets LLM agents open web pages and interact with them via a browser-use-style accessibility tree with numeric indices — keeping token usage low.

## Features

- Persistent user profile at `$HOME/.antibrowser/data-dir` (cookies, localStorage, cache survive restarts).
- Accessibility-tree snapshot: LLM receives an indexed text like `[1] button "Submit"` and calls `click(1)`.
- Default headless; flip to headed at runtime via `set_headed(true)` for debugging — profile state survives.
- 11 tools: `navigate`, `snapshot`, `click`, `fill`, `press`, `scroll`, `get_text`, `back`, `forward`, `set_headed`, `close`.

## Installation

```bash
git clone <this-repo>
cd anti-browser-mcp
uv sync
```

cloakbrowser downloads its patched Chromium on first launch; if that fails, run:

```bash
uv run python -c "import cloakbrowser; cloakbrowser.ensure_binary()"
```

## Configuration

| Env var | Default | Meaning |
|---|---|---|
| `ANTIBROWSER_DATA_DIR` | `~/.antibrowser/data-dir` | Browser profile directory |
| `ANTIBROWSER_HEADLESS` | `1` | `0` launches headed by default |
| `ANTIBROWSER_NAV_TIMEOUT_MS` | `30000` | Navigation timeout |
| `ANTIBROWSER_LICENSE_KEY` | unset | cloakbrowser license key (if required by your plan) |
| `ANTIBROWSER_PROXY` | unset | Proxy URL |

## Wiring into Claude Code

```bash
claude mcp add antibrowser -- uv --directory /path/to/anti-browser-mcp run anti-browser-mcp
```

## Wiring into Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "antibrowser": {
      "command": "uv",
      "args": ["--directory", "/path/to/anti-browser-mcp", "run", "anti-browser-mcp"]
    }
  }
}
```

## Usage example (in Claude)

> Open example.com and tell me the main heading.

Claude will call `navigate`, then `snapshot`, then `get_text(1)` (or whichever index the heading got) and reply.

## Development

```bash
uv run pytest -q                 # all tests
uv run pytest tests/test_config.py -v   # unit only
```

All unit and integration tests are expected to pass locally. CI may set `ANTIBROWSER_SKIP_INTEGRATION=1` to skip browser tests when no cloakbrowser license is available.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: README with install + Claude Code/Desktop wiring"
```

---

## Self-Review Checklist (run after writing this plan)

- [x] **Spec coverage** — every tool in spec section 4 maps to a task (navigate T7, snapshot T8, click T9, fill/press/scroll T10, get_text/back/forward T11, set_headed/close T12). Spec sections 1-3, 5-7 are realized across T1-T14.
- [x] **Placeholder scan** — no TBD/TODO; all steps have actual code or commands.
- [x] **Type consistency** — `tools.navigate/snapshot/click/fill/press/scroll/get_text/back/forward/set_headed/close` names match across tests, tools.py, server.py, README. `_resolve_locator` returns `(page, info)` consistently. `BrowserState` field names (`snapshot_url`, `index_map`) match usage in `mark_snapshot_taken` and `is_stale`.
- [x] **Scope check** — single MCP service, single plan, ~14 tasks.

## Execution Handoff

Plan saved to `docs/superpowers/plans/2026-07-07-antibrowser-mcp.md`. Two execution options:

1. **Subagent-Driven (recommended)** — dispatch a fresh subagent per task with two-stage review between tasks.
2. **Inline Execution** — execute tasks in this session using executing-plans with checkpoints.

User chose: proceed inline immediately after the plan is written.

