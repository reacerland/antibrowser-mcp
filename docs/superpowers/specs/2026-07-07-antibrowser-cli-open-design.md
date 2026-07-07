# Antibrowser CLI `open` 子命令 — 设计文档

- 日期: 2026-07-07
- 状态: Draft (待实现)
- 范围: 在已有 `antibrowser` 包基础上新增 CLI 入口 `antibrowser`,首版只实现 `open` 子命令。用户用 headed 浏览器手动登录网站,cookie/localStorage 落盘到 MCP 共享的 profile 目录,后续 LLM 通过 MCP 直接复用登录态。

## 1. 目标与非目标

### 目标

- 提供 `antibrowser open [URL...]` 命令,以 headed 模式打开 cloakbrowser,共享 MCP 的默认 profile 目录(`$HOME/.antibrowser/data-dir`,受 `ANTIBROWSER_DATA_DIR` 覆盖)。
- 用户在浏览器中手动登录后,回到终端按 Enter,CLI 优雅关闭 context,确保 cookie/localStorage 落盘。
- Profile 被占用时给出清晰错误提示。
- 用 argparse 子命令框架,方便未来扩展(本次不实现其他子命令)。
- 单元测试 + 集成测试全部通过。

### 非目标

- 多 profile 切换(`--profile NAME`)。沿用 `ANTIBROWSER_DATA_DIR` env 覆盖。
- 其他子命令(`list` / `clear` / `close` 等)。本版只做 `open`。
- 任何 LLM / MCP 协议交互。这是给人用的 CLI,不是 MCP server。
- 自动登录 / 凭据保存 / 加密。

## 2. 命令规格

```
antibrowser open [URL...]              # 打开 URL(无参数则 about:blank),等 Enter 关闭
antibrowser --help
antibrowser open --help
```

**默认行为:**
- 无 URL → 启动后停留在 cloakbrowser 自动打开的初始 `about:blank` page。
- 多 URL → 主 page 之外的每个 URL 都开新 tab(`context.new_page()` → `goto(url)`)。
- `ANTIBROWSER_DATA_DIR`、`ANTIBROWSER_LICENSE_KEY`、`ANTIBROWSER_PROXY` env 一律走 `config.load_config()`,和 MCP 完全一致。

## 3. 模块结构

```
src/antibrowser/
├── cli.py          # 新增:argparse 路由 + open_command async 实现
├── config.py       # 不变
├── browser_state.py  # 不变(CLI 不复用,避免与 MCP 单例混淆)
├── snapshot.py     # 不变
├── tools.py        # 不变
└── server.py       # 不变
```

`pyproject.toml` 新增第二个 script 入口:
```toml
[project.scripts]
anti-browser-mcp = "antibrowser.server:main"
antibrowser = "antibrowser.cli:main"
```

## 4. 数据流(正常路径)

```
1. main() → argparse 解析
2. dispatch → asyncio.run(open_command(urls=[...]))
3. cfg = config.load_config()
4. 打印 (stdout):
     Opening antibrowser profile at <data_dir>
     URLs:
       - https://github.com
5. context = await cloakbrowser.launch_persistent_context_async(
                user_data_dir=str(cfg.data_dir),
                headless=False,
                license_key=cfg.license_key,
                proxy=cfg.proxy)
6. 初始 page = context.pages[0] if context.pages else await context.new_page()
7. 对第 i 个 URL:
     page_i = (初始 page if i==0 else await context.new_page())
     try: await page_i.goto(url_i, wait_until="domcontentloaded")
     except Playwright Error: 打印 Warning to stderr,继续
8. 打印 (stdout):
     Log in to your sites, then press Enter here to save and close.
9. 在 executor 里阻塞等 input:
     loop = asyncio.get_running_loop()
     await loop.run_in_executor(None, input)
10. 打印 (stdout): Closing and saving session...
11. await context.close()  (cloakbrowser 已 patch 会同时 pw.stop())
12. 打印 (stdout): Done. Session saved to <data_dir>.
13. 退出码 0
```

**Step 9 的并发:** `input()` 是阻塞 sync 调用,用 `loop.run_in_executor(None, input)` 包一层,避免阻塞事件循环,并让 KeyboardInterrupt 能被主循环捕获。

## 5. 错误处理

| 场景 | 行为 | 退出码 |
|---|---|---|
| Profile 已被占用(MCP 或另一个 `antibrowser open` 在跑) | 捕获启动错误,stderr 打印 `Error: profile at <data_dir> is locked. Is the antibrowser MCP server or another 'antibrowser open' running? Close it first.` | 2 |
| 某个 URL `goto` 失败 | stderr 打印 `Warning: could not load <url>: <reason>`,继续处理其他 URL;即使全部失败也 exit 0(用户仍可在浏览器中手动导航) | 0 |
| 用户 Ctrl+C | 捕获 `KeyboardInterrupt`,打印 `Aborting, closing browser...`,`await context.close()` 后退出 | 130 |
| license 缺失 / cloakbrowser binary 未下载 | 捕获启动错误,stderr 打印 `Error: cloakbrowser failed to launch: <reason>. Try running: uv run python -c "import cloakbrowser; cloakbrowser.ensure_binary()"` | 3 |
| `context.close()` 自身失败 | stderr 打印警告但不影响退出码 | 0 |
| 未传子命令(`antibrowser` 裸跑) | 打印 top-level help,退出 | 0 |
| 未知子命令 | argparse 自动打印错误 | 2 |

**stdout/stderr 分离:** 正常提示 → stdout;Warning/Error → stderr。退出码反映类别。

## 6. 测试策略

### 单元测试 `tests/test_cli.py`

用 `monkeypatch` mock `cloakbrowser.launch_persistent_context_async`、`builtins.input`、`context.close`,验证:
- `antibrowser open`(无 URL)→ 调用 `open_command(urls=[])`,启动用 `headless=False`,context 关闭后退出码 0。
- `antibrowser open https://a.com https://b.com` → `open_command(urls=["https://a.com","https://b.com"])`。
- `antibrowser`(裸跑,无 subcommand)→ 打印 help,退出码 0,不调用 `launch_persistent_context_async`。
- `antibrowser bogus` → argparse 报错退出码 2,不调用启动。
- 启动抛 ProfileLockError(模拟 `playwright.async_api.Error` 从 `launch_persistent_context_async` 抛出)→ 退出码 2,stderr 含 `is locked`。

### 集成测试 `tests/test_cli_open.py`

真实启动 cloakbrowser:
- `monkeypatch.setattr("builtins.input", lambda: "")` 让 stdin 立即返回。
- 跑 `open_command([f"{local_site}/form.html"])` (用现有 `local_site` fixture),验证:
  - 全流程不抛异常,退出码 0。
  - profile 目录(`tmp_profile`)下存在 `Default/Cookies`(或 `Default` 子目录),证明 state 已写盘。
- 占用测试:启动一个 context 占住 profile → 跑 `open_command([])` → 断言抛出/返回退出码 2 + 错误信息含 `is locked`。

### 手动验证清单(写进 README)

- `antibrowser open https://github.com` → 登录 → Enter → 退出。
- 再跑 `antibrowser open https://github.com` → 应已是登录态。
- 启动 MCP server(`anti-browser-mcp`),让 LLM 调 `navigate https://github.com` → LLM 看到登录态。

## 7. 关键设计决策

| 决策 | 选择 | 理由 |
|---|---|---|
| 入口名 | `antibrowser` | 短,与包名一致,用户易记 |
| 子命令框架 | argparse | 标准库,无新依赖,够用 |
| 不复用 `browser_state` | 直接调 cloakbrowser | 避免和 MCP 进程内单例混淆;CLI 是独立进程 |
| Profile 共享 | 通过 `config.load_config()` 默认 `data_dir` | 与 MCP 完全一致,自然复用 |
| 多 URL 行为 | 每个 URL 开新 tab | 用户体验自然 |
| 关闭信号 | stdin `input()` 等 Enter | 用户已确认 |
| 多 profile 支持 | 不做 | YAGNI;env 覆盖够用 |
| 自动登录 | 不做 | 安全 + YAGNI |

## 8. 后续可扩展(不在本版范围)

- `antibrowser close` —— 关闭另一个正在跑的 `antibrowser open`(跨进程信号)。
- `antibrowser clear` —— 清空当前 profile 的 cookie/storage。
- `antibrowser list` —— 列出已知 profile(若引入多 profile)。
- `antibrowser snapshot` —— 直接 CLI 输出当前页 a11y 树(调试用)。
