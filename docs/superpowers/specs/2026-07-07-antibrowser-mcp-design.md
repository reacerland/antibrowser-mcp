# Antibrowser MCP — 设计文档

- 日期: 2026-07-07
- 状态: Draft (待实现)
- 范围: 基于 `cloakbrowser` 指纹浏览器库构建一个 stdio MCP 服务,供 LLM agent 打开网页并通过可访问性树交互。

## 1. 目标与非目标

### 目标

- 通过 FastMCP 暴露一组最小可用的浏览器控制工具(stdio transport),供 Claude Code / Claude Desktop 单实例使用。
- 用可访问性树(Accessibility Tree)+ 数字索引的方式让 LLM 理解和操作页面,显著降低 token 消耗(对照 Playwright MCP 的 snapshot+ref 模式,browser-use 风格的数字索引更紧凑)。
- 默认持久化 user profile,Cookies / localStorage / 缓存跨会话保留;profile 目录默认 `$HOME/.antibrowser/data-dir`。
- 默认 headless 懒启动,可通过环境变量或运行时工具切换 headed。
- 单元测试 + 集成测试全部通过,且集成测试不依赖外部网站。

### 非目标

- 多 agent 并发 / HTTP/SSE transport(后续可扩展,本版不做)。
- 多 tab 管理、网络捕获、文件上传下载、cookie 管理、JS eval。
- 截图工具(本版不实现,后续可加)。
- 真实第三方网站的 e2e 测试(留给手动验证)。

## 2. 技术栈

| 组件 | 选择 |
|---|---|
| MCP 框架 | `fastmcp` (已在 `pyproject.toml`) |
| 浏览器 | `cloakbrowser` (`launch_persistent_context_async`) |
| 语言 | Python >= 3.10 |
| 测试 | `pytest` + `pytest-asyncio` |
| 包管理 | `uv` |

## 3. 模块结构

```
anti-browser-mcp/
├── main.py                       # 入口: 启动 FastMCP stdio server
├── src/antibrowser/
│   ├── __init__.py
│   ├── server.py                 # FastMCP 实例 + 工具注册
│   ├── browser_state.py          # 浏览器单例: lazy launch / get_page / close / restart
│   ├── snapshot.py               # a11y 树采集 + 过滤 + 序列化 + 索引构建
│   ├── tools.py                  # 各 MCP 工具实现
│   └── config.py                 # env / 路径解析
└── tests/
    ├── conftest.py               # profile tmp_path fixture, 本地 http server fixture
    ├── fixtures/*.html           # 集成测试用的静态页面
    ├── test_snapshot.py          # 单元: 过滤/序列化/截断/失效
    ├── test_config.py            # 单元: 路径解析 / env 优先级
    ├── test_tools.py             # 集成: navigate/click/fill/press/scroll/get_text 流程
    └── test_browser_state.py     # 集成: 生命周期 / set_headed / profile 持久化
```

### 模块职责

- **`browser_state`**: 持有模块级 `_state: BrowserState | None`,字段 `{context, page, headless, current_url, snapshot_version}`。`get_page()` 触发懒启动。`close()` / `restart(headless=...)` 显式管理。
- **`snapshot`**: `capture(page)` 调用 Playwright a11y API + 必要的 `page.evaluate` 取树,`filter` / `index` / `serialize` 三个纯函数。`Locator` 主路径用 `page.get_by_role(role, name=name)`。
- **`tools`**: 每个工具 async 函数,签名匹配 FastMCP `@mcp.tool()` 入口;通过 `browser_state.get_page()` 获取 page;返回 `{"ok": ..., ...}` 统一格式。
- **`config`**: 启动时读取一次 env,返回 `Config` dataclass。
- **`server`**: 创建 `FastMCP` 实例,导入 `tools` 中所有工具并注册,暴露 `main()` 给 `main.py` 调用。

## 4. 工具集规格

| 工具 | 入参 | 返回 |
|---|---|---|
| `navigate(url: str)` | URL | `{ok, final_url, title}` 或 `{ok:false, error:"timeout", ...}` |
| `back()` / `forward()` | — | `{ok, current_url}` |
| `snapshot(viewport_only: bool = True)` | 是否仅视口内 | `{ok, tree: str, count: int, truncated: bool, url, title}` |
| `click(index: int)` | snapshot 索引 | `{ok, navigated: bool, current_url?}` |
| `fill(index: int, text: str)` | — | `{ok}` |
| `press(key: str)` | Playwright key 名 | `{ok}` |
| `scroll(direction, amount: int = 3)` | up/down/left/right | `{ok, scroll_x, scroll_y}` |
| `get_text(index: int \| None = None)` | None = body | `{ok, text: str}` |
| `set_headed(headed: bool)` | — | `{ok, restarted: true, headless: !headed}` |
| `close()` | — | `{ok}` |

### 返回格式约定

```python
{"ok": True, "data": {...}}
# 或
{"ok": False, "error": "<code>", "message": "<human readable>", "hint": "<optional>"}
```

错误码枚举:`stale_snapshot` / `index_out_of_range` / `navigate_timeout` / `element_not_found` / `browser_unavailable` / `internal`。

### 索引一致性

- 索引仅在两次 `snapshot()` 之间有效。
- 任何 `click/fill/press/scroll` 触发导航或 DOM 重排使旧索引失效;`snapshot_version` 在 `_state` 内部自增。
- 工具签名不暴露版本号;工具内部在执行前对比当前 `page.url` 与 `_state.current_url`(以及 `_state.snapshot_version`),若发现页面已变化(导航后未重新 snapshot),返回 `stale_snapshot` 错误。
- 实现上每次 snapshot 都新建 `dict[int, NodeInfo]` 并替换 `_state.index_map`,同时 `_state.snapshot_version += 1`,`_state.current_url = page.url`。

## 5. 快照格式

### 输出示例

```
URL: https://example.com/shop
Title: Example Shop

[1] heading "Products"
[2] link "Home"
[3] link "Cart (2)"
[4] main:
  [5] heading "Coffee Mug" (level=2)
  [6] text "$12.99"
  [7] button "Add to cart"
  [8] combobox "Quantity" [value=1]
  [9] textbox "Search reviews"
[10] link "Next page"

Visible: 10 nodes (use scroll to see more)
```

### 采集规则

1. 调用 `page.accessibility.snapshot()` 取 a11y 树(role/name/value/children/checked/level)。
2. 过滤保留的 role:`link button combobox textbox searchbox checkbox radio slider menuitem tab heading region banner main navigation contentinfo`。
3. `viewport_only=True` 时通过 `bounding_box` 过滤掉完全不与视口相交的节点。
4. 去重:相同 `(role, name)` 出现多次仅保留第一处。
5. 序列化为缩进文本;节点数超过 **50** 时截断,末尾追加 `... (N more hidden, scroll or refine)`,且 `truncated=True`。
6. 内部 `index_map: dict[int, NodeInfo]`,其中 `NodeInfo = {role, name, value?, level?, locator_key}` 用于 `get_by_role`。

### 截断阈值

固定 50。理由:经验上覆盖大部分表单/导航场景;过大会撑爆 LLM context,过小会漏长表单。后续如有需要可暴露为参数。

## 6. 浏览器生命周期

### 状态机

```
UNINITIALIZED ──get_page()──> LAUNCHING ──> READY ──close()──> CLOSED
                                              │
                                              └──restart(headless)──> READY (新 context)
```

### 懒启动流程

1. `profile_dir = config.data_dir`(默认 `~/.antibrowser/data-dir`),`os.makedirs(profile_dir, exist_ok=True)`。
2. `await cloakbrowser.launch_persistent_context_async(profile_dir, headless=config.headless, stealth_args=True)`。
3. `page = context.pages[0] if context.pages else context.new_page()`。
4. 写入 `_state`,标记 READY。

### 配置(env,启动时读一次)

| 变量 | 默认 | 说明 |
|---|---|---|
| `ANTIBROWSER_DATA_DIR` | `~/.antibrowser/data-dir` | profile 目录 |
| `ANTIBROWSER_HEADLESS` | `1` | `0` = headed |
| `ANTIBROWSER_NAV_TIMEOUT_MS` | `30000` | navigate 超时 |
| `ANTIBROWSER_LICENSE_KEY` | unset | cloakbrowser license |
| `ANTIBROWSER_PROXY` | unset | 代理 URL |

### set_headed

- `set_headed(headed)`: `await context.close()` → 更新 `config.headless` → `await _launch()`。
- profile 已持久化,新 context 复用同一 `data_dir`,状态(cookies/localStorage)保留。
- 返回 `{restarted: true, headless: !headed}` 给 LLM。
- 调用后下一次工具调用会触发新的懒启动。

### 进程退出清理

- MCP server stdin EOF 时 `atexit`/信号处理调用 `await close()`。
- `context.close()` 会让 cloakbrowser 内部 `pw.stop()`。

## 7. 错误处理

| 场景 | 处理 |
|---|---|
| 索引越界 / 失效 | 返回 `{ok:false, error:"stale_snapshot" / "index_out_of_range", hint:"call snapshot() again"}` |
| cloakbrowser license 缺失 / 二进制未下载 | 启动时 `browser_unavailable`,提示运行 `cloakbrowser.ensure_binary()` |
| 导航超时 | `navigate_timeout`,返回已到达的 URL |
| `click` 触发新导航 | 等待 `load` 或 5s 超时;返回 `navigated: bool` |
| Playwright `TargetClosedError` | 标记 state 失效,下次 `get_page()` 重启 |
| page/context crash | 自动重启一次;连续失败向 LLM 报 `internal` |

## 8. 测试策略

### 单元测试(无浏览器)

- `test_config.py`: env 优先级、`~` 展开、默认值、ANTIBROWSER_DATA_DIR 覆盖。
- `test_snapshot.py`:
  - 用 JSON fixture 喂 `filter` / `index` / `serialize`,断言输出文本。
  - 验证 role 白名单过滤、`(role,name)` 去重、超过 50 节点截断并置 `truncated=True`。
  - 验证索引连续性(从 1 开始)、`viewport_only` 过滤(用 mock bounding_box)。
  - 索引失效判定:旧版本号访问触发 `stale_snapshot`。

### 集成测试(启动真实 cloakbrowser + 本地 http server)

- `conftest.py` 提供:
  - `tmp_profile` fixture:把 `ANTIBROWSER_DATA_DIR` 指向 `tmp_path/profile`,绝不污染用户目录。
  - `local_site` fixture:用 `http.server` 在随机端口服务 `tests/fixtures/*.html`,yield base URL。
  - `fresh_browser` fixture:每个测试拿到 READY 状态的浏览器,teardown 时 `close()`。
- `test_browser_state.py`:
  - 懒启动:首次 `get_page()` 前后状态变化。
  - profile 持久化:写 cookie → `close()` → 新实例 → cookie 仍在。
  - `set_headed` 切换:context 重建后 cookie/localStorage 保留。
- `test_tools.py`:
  - `navigate` 成功 + 重定向 + 超时。
  - `snapshot` 在多元素页面返回正确索引和截断标志。
  - `click` 触发跳转、`fill` 写入表单、`press` Enter 提交。
  - `scroll` 改变滚动位置。
  - `get_text(index=None)` 返回整页文本,`get_text(index=N)` 返回子树文本。
  - 索引失效场景:导航后旧 index 调 `click` 返回 `stale_snapshot`。
- fixture 页面:`form.html`(表单)、`links.html`(多个跳转链接)、`long_list.html`(>50 项验证截断)、`article.html`(验证 get_text)。

### 测试要求

- **所有单元测试和集成测试必须通过。**
- 集成测试默认运行(不单独 mark skip);CI 在 Linux headless 下跑。
- 若 `cloakbrowser` license 在 CI 不可用,允许在 CI 通过 env `ANTIBROWSER_SKIP_INTEGRATION=1` 跳过集成测试,但本地必须能跑通。

## 9. 文档

`README.md` 包含:
- 安装 (`uv sync`)。
- env 变量表(同上)。
- `claude mcp add` 配置示例 + Claude Desktop 配置 JSON。
- 一个端到端 demo(让 agent 打开 example.com 并交互)。

## 10. 关键设计决策

| 决策 | 选择 | 理由 |
|---|---|---|
| MCP transport | stdio 单实例 | Claude Code/Desktop 默认用法;最简单 |
| 索引模型 | browser-use 风格数字索引 | token 最省;LLM 易读 |
| 阅读场景 | 单独 `get_text` 工具 | 避免污染 snapshot 索引;分工清晰 |
| 截图 | 不实现(本版) | 最小集;headed 模式供调试 |
| 定位主路径 | `page.get_by_role(role, name=name)` | Playwright 官方推荐,跨重载稳定 |
| Profile 目录 | `~/.antibrowser/data-dir`,env 可覆盖 | 用户要求 + 灵活性 |
| 截断阈值 | 50 节点 | 经验值,平衡表单覆盖与 token |
| 自动重抓 | 不自动(显式 snapshot) | 避免隐藏 token 成本,LLM 控制节奏 |

## 11. 后续可扩展(不在本版范围)

- 多 tab(`new_tab` / `switch_tab` / `close_tab`)。
- `screenshot` 工具(用于 canvas / 复杂视觉场景)。
- HTTP/SSE transport 支持多 agent 并发。
- `eval_js`(调试/逃生舱)。
- 网络请求捕获、cookie 管理、文件上传下载。
- 表单批量填写工具 `fill_form`。
