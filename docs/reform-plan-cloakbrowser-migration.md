# 改造方案：OutlookGen 浏览器底座 Selenium → CloakBrowser

> **文档类型：** PR 提案 / 改造计划  
> **状态：** 待评审（仅文档，不含代码改动）  
> **关联 PRD：** [docs/PRD.md](./PRD.md)  
> **目标仓库：** OutlookGen（`main.py` 为唯一入口）

---

## 摘要

本提案建议将 OutlookGen 的浏览器自动化底座从 **Selenium + ChromeDriver** 迁移至 **[CloakBrowser](https://github.com/CloakHQ/CloakBrowser) 官方 Playwright 兼容接口**，同时**收窄产品范围**：删除批量建号、代理轮换、验证码求解与 token 注入逻辑，改为**单次、可观察的注册流程 smoke test**。

改造遵循「最小 diff、不扩展业务、安全优先」原则，保留 `main.py` 命令行入口与 `Utils.py` / `config.json` 基本结构。

---

## 1. 动机

### 1.1 为什么要改底座

当前 `main.py` 使用 Selenium 4 驱动 Chrome，存在以下结构性问题：

1. **ChromeDriver 运维负担**：README 要求按平台手动安装 chromedriver，与「极简项目」目标冲突。
2. **同步机制脆弱**：`fElement()` 通过 100 次 `sleep(0.3)` 轮询查找元素，无法表达「可见 / 可点击 / 已加载」等状态。
3. **过时参数**：`excludeSwitches`、`useAutomationExtension`、`desired_capabilities` 等与 Selenium 4 / 现代 Chromium 不匹配。
4. **生命周期混乱**：`CreateEmail()` 在 `try` / `except` / `finally` 中多次调用 `driver.quit()`。

### 1.2 为什么选择 CloakBrowser

根据 CloakBrowser **0.5.1** 官方文档与源码（`cloakbrowser.browser.launch`）：

- **Drop-in Playwright**：`from cloakbrowser import launch` → 返回标准 Playwright `Browser`
- **API 稳定**：`page.goto`、`locator`、`fill`、`click`、`select_option`、`frame_locator` 等与 Playwright sync API 一致
- **无需 ChromeDriver**：首次运行自动下载 stealth Chromium 二进制
- **官方明确边界**：「CloakBrowser doesn't solve CAPTCHAs」—— 与本提案「遇验证码停止、人工处理」一致

> **API 来源：** [CloakBrowser README](https://github.com/CloakHQ/CloakBrowser)、PyPI `cloakbrowser==0.5.1` 包内 `browser.py`。实施时以官方文档为准，不凭记忆臆造接口。

### 1.3 为什么要收窄业务范围

当前代码包含：

- `while True` 无限循环批量建号
- 代理轮换与 `check_proxy`
- TwoCaptcha / Anycaptcha 求解 FunCaptcha
- `postMessage` 注入 `sessionToken` 绕过 challenge

这些能力超出「迷你项目 / smoke test」定位，带来合规与安全风险。本提案**主动删除**，而非迁移。

---

## 2. 现状分析（基于真实代码）

### 2.1 文件职责

| 文件 | 当前职责 | 改造后 |
|------|----------|--------|
| `main.py` | Selenium 驱动、批量 run、Captcha、代理 | CloakBrowser 单次测试主逻辑 |
| `Utils.py` | 随机字符串、邮箱生成、**明文 logger** | 保留生成逻辑；移除明文落盘 |
| `config.json` | Chrome 参数、Captcha、代理 | Browser 段 + EmailInfo |
| `anycaptcha.py` | 验证码 API 客户端 | **删除** |
| `requirements.txt` | selenium, 2captcha-python | cloakbrowser |
| `proxy.txt` | 代理列表 | **删除**（不再使用） |
| `account.txt` | 历史明文凭证 | gitignore；不再写入 |

### 2.2 Selenium 使用点清单（`main.py`）

| 行号区间 | 用途 | 问题 |
|----------|------|------|
| L19–22 | `webdriver`, `By`, `Select` 导入 | 需整体替换 |
| L111–136 | `ChromeOptions` + `DriverArguments` | 与 CloakBrowser stealth 重复 |
| L172–182 | `fElement()` 轮询 | 固定 sleep，应改为 `wait_for` |
| L233–297 | `CreateEmail()` 全流程 | 含 Captcha、多次 quit、明文日志 |
| L299–312 | `run()` 无限循环 + 代理 | 需改为单次 |
| L277–281 | iframe + solver + token 注入 | **整段删除** |

### 2.3 其他问题

- **Country 硬编码为 Turkey**（L266）：与注册页默认值无关，应改为可配置或使用页面默认项，避免无意义的地理绑定。
- **`Utils.logger` 写 `accounts.txt`**，config 声明 `OutputFile: account.txt`：路径不一致。
- **`account.txt` 含 15 条明文 `email:password`**：安全风险，应 gitignore 且不再写入。
- **`AutoUpdater`**：启动时从 GitHub 覆盖本地文件，建议删除。

---

## 3. 目标架构

### 3.1 改造后组件关系

```mermaid
flowchart LR
    CLI["python main.py"] --> eGen["eGen 类"]
    eGen --> Config["config.json"]
    eGen --> Utils["Utils.py\n测试数据生成"]
    eGen --> CB["cloakbrowser.launch()"]
    CB --> PW["Playwright Browser / Page"]
    PW --> Outlook["outlook.live.com signup"]
    eGen --> Manual["人工验证节点\n(验证码)"]
```

### 3.2 核心设计决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 同步 API | CloakBrowser sync `launch()` | 与现有同步代码风格一致，改动最小 |
| 等待策略 | `locator.wait_for(state="visible")` | 替代 `fElement` + sleep |
| 运行次数 | 单次 | 符合 smoke test 定位 |
| 注册完成 | 默认不提交 | `stop_before_submit=true` |
| 验证码 | 检测 → 停止 → 提示人工 | 不集成 solver |
| License | 环境变量 / CLI login | 不进 config.json |
| 代理 | 不实现 | 超出极简范围；CloakBrowser 支持单次 `proxy=` 但本提案不引入 |

---

## 4. Selenium → CloakBrowser/Playwright 映射表

| Selenium（当前） | CloakBrowser / Playwright（目标） |
|------------------|-------------------------------------|
| `webdriver.Chrome(options=...)` | `browser = launch(headless=..., locale=...)` |
| `driver.get(url)` | `page.goto(url, wait_until="domcontentloaded")` |
| `driver.find_element(By.ID, "x")` | `page.locator("#x")` |
| `fElement(..., delay=0.3)` × 100 | `locator.wait_for(state="visible", timeout=...)` |
| `element.send_keys(t)` | `locator.fill(t)` |
| `element.click()` | `locator.click()` |
| `Select(el).select_by_value(v)` | `locator.select_option(value=v)` |
| `driver.switch_to.frame(id)` | `page.frame_locator("#id")` |
| `driver.title` / assert in title | `page.title()` / Playwright expect |
| `driver.quit()` × N | `browser.close()` 一次（finally） |
| `driver.execute_script(token注入)` | **删除** |
| `--proxy-server=...` 循环注入 | **删除** |
| `ChromeOptions.add_argument(...)` | `launch(args=[...])` 或依赖 CloakBrowser 默认 stealth |

### 4.1 推荐代码形态（示意，非 PR 代码变更）

```python
from cloakbrowser import launch

browser = launch(
    headless=config["Browser"]["headless"],
    locale=config["Browser"]["locale"],
    license_key=os.environ.get("CLOAKBROWSER_LICENSE_KEY"),
)
try:
    page = browser.new_page()
    page.set_default_timeout(config["Browser"]["timeout_ms"])
    page.goto("https://outlook.live.com/owa/?nlp=1&signup=1")
    page.locator("#MemberName").wait_for(state="visible")
    page.locator("#MemberName").fill(email_local_part)
    # ... fill / select_option ...
finally:
    browser.close()
```

---

## 5. 配置改造

### 5.1 删除

```json
"Captcha": { ... },
"DriverArguments": [ ... ],
"Common.ProxyFile": "...",
"Common.ProxyCheckTimeout": ...
```

### 5.2 新增

```json
"Browser": {
  "headless": false,
  "timeout_ms": 30000,
  "locale": "en-US",
  "stop_before_submit": true
}
```

### 5.3 保留并修正

- `EmailInfo.Domain`：必须为 `@outlook.com` 或 `@hotmail.com` 单一值
- `EmailInfo.*Length` / `minBirthDate` / `maxBirthDate`：仅用于生成测试数据
- `Common.Prefix` / `Timer`：保留

---

## 6. 安全边界

### 6.1 必须删除的行为

| 行为 | 当前位置 |
|------|----------|
| 打印密码 | `main.py` L257 |
| 打印完整邮箱 | `main.py` L248 |
| 明文写入凭证 | `Utils.logger()` |
| Captcha API Key 配置 | `config.json` Captcha 段 |
| sessionToken 注入 | `main.py` L280–281 |

### 6.2 必须新增的保护

- `.gitignore` 增加：`account.txt`, `accounts.txt`, `proxy.txt`, `.cloakbrowser/`
- 日志仅输出：步骤、耗时、打码邮箱（可选）、停止原因
- 默认 `stop_before_submit=true`，避免测试 run 完成真实注册

### 6.3 人工验证节点

当检测到以下任一条件：

- `#enforcementFrame` 可见
- 页面出现 FunCaptcha / Turnstile 等安全验证 UI

**自动化必须：**

1. 停止后续点击/填表
2. 输出：`检测到安全验证，请在浏览器中手动完成。`
3. headed 模式下可选 `input("按 Enter 继续观察...")` 后直接 `close`
4. **禁止**调用 solver、**禁止**注入 token

---

## 7. 文件变更清单

### 7.1 修改

- `main.py` — 底座与流程重写
- `config.json` — 结构简化
- `Utils.py` — 移除 `logger()` 明文落盘
- `requirements.txt` — 依赖替换
- `README.md` — 安装与使用说明
- `.gitignore` — 敏感文件

### 7.2 删除

- `anycaptcha.py`
- `proxy.txt`

### 7.3 新增（本 PR）

- `docs/PRD.md`
- `docs/reform-plan-cloakbrowser-migration.md`

### 7.4 不改动

- `LICENSE`
- `images/`
- `.github/dependabot.yml`（实施阶段可更新依赖名）

---

## 8. 分步实施计划

> 以下步骤在 **PR 文档合并后** 另开 implementation PR 执行。

| 步骤 | 内容 | 验证 |
|------|------|------|
| 1 | 更新 `requirements.txt`、`config.json`、`.gitignore`；删除 `anycaptcha.py`、`proxy.txt` | `pip install -r requirements.txt`；`python -m cloakbrowser info --quick` |
| 2 | 安全化 `Utils.py` | 无明文文件写入 |
| 3 | 重写 `main.py`：CloakBrowser + locator + 单次 run | `python main.py` 单次成功 |
| 4 | 验证码检测与人工节点 | headed 模式下提示正确 |
| 5 | 更新 `README.md` | 按文档从零可运行 |

---

## 9. 验收标准

- [ ] 无 Selenium / ChromeDriver 依赖与文档
- [ ] 使用 CloakBrowser 官方 `launch()` API
- [ ] 无固定 `sleep` DOM 同步
- [ ] 无批量循环、代理轮换、Captcha 集成、token 注入
- [ ] 单次 smoke test 可运行且默认不完成注册
- [ ] 无密码/Token 泄露到日志或 git
- [ ] PRD 与本文档已纳入 `docs/`

---

## 10. PR 描述建议（可直接用于 GitHub PR）

**Title:** `docs: add PRD and reform plan for Selenium → CloakBrowser migration`

**Body 要点:**

1. 添加产品需求文档（`docs/PRD.md`）与改造方案（本文档）
2. 明确改造范围：底座替换 + 业务范围收窄 + 安全边界
3. **本 PR 仅包含文档，不包含代码实现**；implementation 将 follow-up PR 进行
4. 请求审查：产品定位、删除项列表、验收标准是否可接受

---

## 11. 开放问题（评审时可讨论）

1. **`AutoUpdater` 是否删除？** 建议删除（非浏览器职责，有 supply-chain 风险）。
2. **`account.txt` 是否从 git 历史清除？** 建议 gitignore + 新 PR 不追踪；历史清理需维护者确认。
3. **Country 字段：** 改为 config 可配置，或使用页面默认，移除 Turkey 硬编码。
4. **`stop_before_submit` 默认值：** 建议 `true`；若需「走到验证码前一步」的可选模式，可另加 `reach_captcha_only`  flag。

---

## 12. 参考资料

- CloakBrowser GitHub: https://github.com/CloakHQ/CloakBrowser
- CloakBrowser PyPI: https://pypi.org/project/cloakbrowser/0.5.1/
- Playwright Python Locators: https://playwright.dev/python/docs/locators
- 当前仓库入口: `main.py` → `eGen().run()`

---

*本文档为改造提案正文，供 PR 评审使用。批准后再进行代码实施。*
