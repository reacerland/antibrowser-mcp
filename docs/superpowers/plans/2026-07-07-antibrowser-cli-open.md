# Antibrowser CLI `open` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增 `antibrowser open [URL...]` CLI 子命令,以 headed 模式启动 cloakbrowser,共享 MCP 的 profile 目录,用户手动登录后按 Enter 关闭并落盘 cookie/localStorage。

**Architecture:** argparse 子命令框架(只实现 `open`),独立 `cli.py` 模块,直接调 `cloakbrowser.launch_persistent_context_async` 和 `config.load_config()`。不复用 `browser_state` 单例(CLI 是独立进程)。stdin `input()` 等 Enter 关闭,用 `loop.run_in_executor` 包避免阻塞事件循环。

**Tech Stack:** Python 3.10+ stdlib `argparse`,cloakbrowser,Playwright(隐式),pytest + pytest-asyncio(已有)。

---

## File Structure

```
anti-browser-mcp/
├── pyproject.toml                              # 修改:新增 [project.scripts] antibrowser 入口
├── src/antibrowser/
│   └── cli.py                                  # 创建:argparse + open_command
└── tests/
    ├── test_cli.py                             # 创建:单元 — argparse 路由 + mock 启动
    └── test_cli_open.py                        # 创建:集成 — 真实启动 + stdin mock
```

### 职责划分

- **`cli.py`**:
  - `main(argv=None)`:argparse 路由,dispatch 到 `open_command`;返回退出码。
  - `open_command(urls: list[str]) -> int`:async 函数。load_config → 启动 context → 开 URL → 等 Enter → 关闭。返回退出码。
  - `_launch_context(cfg)`:async,封装 `cloakbrowser.launch_persistent_context_async` 调用,便于 monkeypatch。
  - 用 stderr 打印 warning/error,stdout 打印正常提示。

---

## Task 1: pyproject.toml 新增 script 入口

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: 在 `[project.scripts]` 下新增 `antibrowser` 入口**

打开 `pyproject.toml`,把 `[project.scripts]` 段改为:

```toml
[project.scripts]
anti-browser-mcp = "antibrowser.server:main"
antibrowser = "antibrowser.cli:main"
```

- [ ] **Step 2: 同步依赖**

Run: `uv sync`
Expected: 看到 `antibrowser` script 已注册(无报错;`Built anti-browser-mcp` 出现)。

- [ ] **Step 3: 暂时验证 entry 失败是预期的(模块还没写)**

Run: `uv run antibrowser --help`
Expected: `ModuleNotFoundError: No module named 'antibrowser.cli'`(因为还没写)。

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "chore(cli): register 'antibrowser' script entry"
```

---

## Task 2: cli.py — argparse 路由骨架(单元先)

**Files:**
- Create: `src/antibrowser/cli.py`
- Create: `tests/test_cli.py`

先做最小骨架:能解析 `antibrowser --help`、`antibrowser open`,但 `open_command` 还是 stub 返回 0。聚焦验证 argparse 正确。

- [ ] **Step 1: 写失败测试 `tests/test_cli.py`**

```python
import asyncio

import pytest

from antibrowser import cli


def test_no_subcommand_returns_zero_and_does_not_launch(capsys, monkeypatch):
    """`antibrowser` with no subcommand prints help and exits 0."""
    called = {"launch": False}

    async def fake_launch(*a, **kw):
        called["launch"] = True
        return None

    monkeypatch.setattr(cli, "_launch_context", fake_launch)

    code = cli.main([])
    out = capsys.readouterr().out
    assert code == 0
    assert "usage:" in out.lower() or "antibrowser" in out.lower()
    assert called["launch"] is False


def test_open_with_no_urls_calls_open_command(monkeypatch):
    """`antibrowser open` dispatches to open_command with empty URL list."""
    captured = {"urls": None, "called": False}

    async def fake_open(urls):
        captured["urls"] = urls
        captured["called"] = True
        return 0

    monkeypatch.setattr(cli, "open_command", fake_open)
    code = cli.main(["open"])
    assert code == 0
    assert captured["called"] is True
    assert captured["urls"] == []


def test_open_with_urls_passes_them(monkeypatch):
    """`antibrowser open https://a https://b` dispatches with the URL list."""
    captured = {"urls": None}

    async def fake_open(urls):
        captured["urls"] = urls
        return 0

    monkeypatch.setattr(cli, "open_command", fake_open)
    code = cli.main(["open", "https://a.com", "https://b.com"])
    assert code == 0
    assert captured["urls"] == ["https://a.com", "https://b.com"]


def test_unknown_subcommand_returns_nonzero(capsys):
    """`antibrowser bogus` should error via argparse."""
    with pytest.raises(SystemExit) as exc:
        cli.main(["bogus"])
    assert exc.value.code != 0
```

- [ ] **Step 2: 跑测试看失败**

Run: `uv run pytest tests/test_cli.py -v`
Expected: `ImportError: No module named 'antibrowser.cli'` or `ModuleNotFoundError`.

- [ ] **Step 3: 创建 `src/antibrowser/cli.py` 骨架**

```python
"""antibrowser CLI — currently only the `open` subcommand is implemented."""
from __future__ import annotations

import argparse
import asyncio
from typing import Awaitable, Callable


async def _launch_context(cfg):
    """Placeholder. Real impl lands in Task 3."""
    raise NotImplementedError


async def open_command(urls: list[str]) -> int:
    """Placeholder. Real impl lands in Task 3."""
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="antibrowser",
        description="Manage antibrowser profile and lifecycle.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_open = sub.add_parser(
        "open",
        help="Open cloakbrowser in headed mode, log in manually, "
             "press Enter to save and close.",
    )
    p_open.add_argument(
        "urls",
        nargs="*",
        help="URLs to open (each gets a new tab). Default: about:blank.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "open":
        return asyncio.run(open_command(args.urls))

    # argparse rejects unknown subcommands before reaching here.
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: 跑测试看通过**

Run: `uv run pytest tests/test_cli.py -v`
Expected: 4 passed.

- [ ] **Step 5: 验证 `--help` 工作**

Run: `uv run antibrowser --help`
Expected: 印出 help,列出 `open` 子命令。

Run: `uv run antibrowser open --help`
Expected: 印出 open 的 help,显示 `urls` 是 positional nargs="*"。

- [ ] **Step 6: Commit**

```bash
git add src/antibrowser/cli.py tests/test_cli.py
git commit -m "feat(cli): argparse skeleton with 'open' subcommand routing"
```

---

## Task 3: `open_command` 真实实现(集成)

**Files:**
- Modify: `src/antibrowser/cli.py` (替换 stub)
- Create: `tests/test_cli_open.py`

- [ ] **Step 1: 写失败测试 `tests/test_cli_open.py`**

```python
import pytest

from antibrowser import cli, config as config_mod


@pytest.mark.asyncio
async def test_open_command_launches_headed_and_closes_cleanly(
    fresh_browser, local_site, monkeypatch
):
    """open_command launches a real browser, waits for Enter, closes."""
    # Make stdin return immediately so the test doesn't hang.
    monkeypatch.setattr("builtins.input", lambda: "")

    code = await cli.open_command([f"{local_site}/form.html"])
    assert code == 0


@pytest.mark.asyncio
async def test_open_command_writes_profile_state(
    tmp_profile, local_site, monkeypatch
):
    """After close, the profile dir contains a Default/ subdir."""
    monkeypatch.setattr("builtins.input", lambda: "")
    # Reset config singleton so tmp_profile env is honored by cli too.
    config_mod._config = None

    code = await cli.open_command([f"{local_site}/form.html"])
    assert code == 0
    # Persistent context writes to <data_dir>/Default/.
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
    # fresh_browser fixture already holds a context open against tmp_profile.
    monkeypatch.setattr("builtins.input", lambda: "")

    code = await cli.open_command([f"{local_site}/form.html"])
    assert code == 2
```

- [ ] **Step 2: 跑测试看失败**

Run: `uv run pytest tests/test_cli_open.py -v`
Expected: 失败,因为 `open_command` 还是 stub 返回 0,不启动浏览器 → `Default/` 不存在 / profile 锁测试不通过。

- [ ] **Step 3: 替换 `src/antibrowser/cli.py` 中的 stub**

把整个 `cli.py` 替换为:

```python
"""antibrowser CLI — currently only the `open` subcommand is implemented.

Usage:
    antibrowser open [URL...]   # headed browser, manual login, Enter to save
    antibrowser --help
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

import cloakbrowser
from playwright.async_api import Error as PWError

from .config import Config, load_config


async def _launch_context(cfg: Config):
    """Launch headed persistent context against cfg.data_dir.

    Separated as a function so tests can monkeypatch if needed.
    """
    return await cloakbrowser.launch_persistent_context_async(
        user_data_dir=str(cfg.data_dir),
        headless=False,
        license_key=cfg.license_key,
        proxy=cfg.proxy,
    )


def _print_stderr(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _looks_like_profile_locked(err: Exception) -> bool:
    """Best-effort detection of 'profile is locked' errors.

    Playwright's error message for locked persistent profiles mentions
    "ProcessSingleton" or "SingletonLock" or "locked".
    """
    text = str(err).lower()
    return any(s in text for s in (
        "singletonlock", "processsingleton", "profile is locked",
        "lock", "failed to connect",
    ))


async def open_command(urls: list[str]) -> int:
    """Launch headed browser, open URLs, wait for Enter, close. Return exit code."""
    cfg = load_config()
    print(f"Opening antibrowser profile at {cfg.data_dir}")
    if urls:
        print("URLs:")
        for u in urls:
            print(f"  - {u}")
    else:
        print("No URLs given; opening about:blank.")

    try:
        context = await _launch_context(cfg)
    except PWError as e:
        if _looks_like_profile_locked(e):
            _print_stderr(
                f"Error: profile at {cfg.data_dir} is locked. "
                "Is the antibrowser MCP server or another "
                "'antibrowser open' running? Close it first."
            )
            return 2
        _print_stderr(
            f"Error: cloakbrowser failed to launch: {e}. "
            'Try: uv run python -c "import cloakbrowser; '
            'cloakbrowser.ensure_binary()"'
        )
        return 3
    except Exception as e:
        _print_stderr(f"Error: cloakbrowser failed to launch: {e}")
        return 3

    pages = list(context.pages)
    initial_page = pages[0] if pages else await context.new_page()
    page_iter = [initial_page] + [
        await context.new_page() for _ in range(max(0, len(urls) - 1))
    ]

    for url, page in zip(urls, page_iter):
        try:
            await page.goto(url, wait_until="domcontentloaded")
        except PWError as e:
            _print_stderr(f"Warning: could not load {url}: {e}")

    print(
        "Log in to your sites, then press Enter here to save and close."
    )
    sys.stdout.flush()

    loop = asyncio.get_running_loop()
    try:
        await loop.run_in_executor(None, input)
    except KeyboardInterrupt:
        _print_stderr("Aborting, closing browser...")
        try:
            await context.close()
        except Exception as e:
            _print_stderr(f"Warning: close failed: {e}")
        return 130

    print("Closing and saving session...")
    try:
        await context.close()
    except Exception as e:
        _print_stderr(f"Warning: close failed: {e}")
        return 0
    print(f"Done. Session saved to {cfg.data_dir}.")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="antibrowser",
        description="Manage antibrowser profile and lifecycle.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_open = sub.add_parser(
        "open",
        help="Open cloakbrowser in headed mode, log in manually, "
             "press Enter to save and close.",
    )
    p_open.add_argument(
        "urls",
        nargs="*",
        help="URLs to open (each gets a new tab). Default: about:blank.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "open":
        return asyncio.run(open_command(args.urls))

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: 跑测试看通过**

Run: `uv run pytest tests/test_cli_open.py -v`
Expected: 4 passed.

如果 `test_open_command_profile_locked_returns_2` 因错误关键字不匹配而失败,先用以下命令查 Playwright 实际抛的错误文本,然后更新 `_looks_like_profile_locked` 的关键字列表:

```bash
uv run python -c "
import asyncio, cloakbrowser, tempfile
async def main():
    d = tempfile.mkdtemp()
    c1 = await cloakbrowser.launch_persistent_context_async(d, headless=True)
    try:
        c2 = await cloakbrowser.launch_persistent_context_async(d, headless=True)
    except Exception as e:
        print('ERR:', type(e).__name__, str(e)[:300])
    await c1.close()
asyncio.run(main())
"
```

- [ ] **Step 5: 跑全部测试确认无回归**

Run: `uv run pytest -v`
Expected: 全部 pass(原有 48 + 本任务新增的 4 集成 + 4 单元 = 56 个)。

- [ ] **Step 6: Commit**

```bash
git add src/antibrowser/cli.py tests/test_cli_open.py
git commit -m "feat(cli): 'antibrowser open' — headed launch, Enter to save, profile lock handling"
```

---

## Task 4: 手动验证文档 + README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 在 README.md 中新增 "Manual login CLI" 一节**

在 "Usage example (in Claude)" 之后插入:

```markdown
## Manual login CLI

Before letting the LLM drive the browser, you often need to log in to sites once. The `antibrowser open` command launches cloakbrowser in headed mode against the same profile the MCP server uses.

```bash
uv run antibrowser open https://github.com https://mail.google.com
```

A browser window opens. Log in to each site. When done, return to the terminal and press Enter — the browser closes and cookies/localStorage are persisted to your profile at `~/.antibrowser/data-dir` (or `$ANTIBROWSER_DATA_DIR`).

Now when the LLM (via the MCP server) calls `navigate https://github.com`, the session is already authenticated.

### Profile is locked

If you see:

```
Error: profile at ... is locked. Is the antibrowser MCP server or another 'antibrowser open' running? Close it first.
```

it means another process is using the profile. Chromium only allows one process per profile directory. Stop the MCP server (or close the other `antibrowser open` session) and retry.

### Installed script

After `uv sync`, the entry `antibrowser` is installed into the venv. On Windows call it directly:

```powershell
D:\path\to\anti-browser-mcp\.venv\Scripts\antibrowser.exe open https://github.com
```
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: README section for 'antibrowser open' manual login CLI"
```

---

## Self-Review Checklist (run after writing this plan)

- [x] **Spec coverage** — spec §2 (command spec) → Task 1 (script entry) + Task 2 (argparse). §3 (module structure) → Task 2/3. §4 (data flow) → Task 3 step 3. §5 (error matrix) → Task 3 (`_looks_like_profile_locked`, Ctrl+C handler, license error → exit 3, goto warning). §6 (testing) → Task 2 (unit) + Task 3 (integration). §7 (decisions) reflected throughout. §8 (future) deliberately out of scope.
- [x] **Placeholder scan** — no TBD/TODO; all steps have actual code or commands.
- [x] **Type consistency** — `open_command(urls: list[str]) -> int` matches across Task 2 test, Task 3 impl, and README. `_launch_context(cfg)` consistent. Exit codes 0/2/3/130 consistent with spec §5.

## Execution Handoff

Plan saved to `docs/superpowers/plans/2026-07-07-antibrowser-cli-open.md`. Will proceed inline immediately per user's standing preference.
