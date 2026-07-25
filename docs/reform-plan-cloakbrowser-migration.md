# 改造方案：OutlookGen 浏览器底座 Selenium → CloakBrowser

> **文档类型：** PR 提案 / 改造计划  
> **状态：** 文档修订中（待再评审；仍不含代码改动）  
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

根据 CloakBrowser 官方文档与源码（`cloakbrowser.browser.launch`）：

- **Drop-in Playwright**：`from cloakbrowser import launch` → 返回标准 Playwright `Browser`
- **API 稳定**：`page.goto`、`locator`、`fill`、`click`、`select_option`、`frame_locator` 等与 Playwright sync API 一致
- **无需 ChromeDriver**：首次运行自动下载 stealth Chromium 二进制
- **免费版可直接启动**：不要求 License Key；Pro 最新二进制才需 `CLOAKBROWSER_LICENSE_KEY`
- **官方明确边界**：「CloakBrowser doesn't solve CAPTCHAs」—— 与本提案「遇验证码停止、人工处理」一致

> **API 来源：** [CloakBrowser README](https://github.com/CloakHQ/CloakBrowser)、[PyPI cloakbrowser](https://pypi.org/project/cloakbrowser/) 当前包内 `browser.py`。实施时以官方文档为准，不凭记忆臆造接口。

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
| `requirements.txt` | selenium, 2captcha-python | cloakbrowser（精确版本锁定） |
| `proxy.txt` | 代理列表 | **删除**（不再使用） |
| `account.txt` | 历史明文凭证 | gitignore + 停止追踪 + **Git 历史清除** |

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

- **Country 硬编码为 Turkey**（L266）：改为可配置，**默认留空且不操作页面**
- **`Utils.logger` 写 `accounts.txt`**，config 声明 `OutputFile: account.txt`：路径不一致，整段删除
- **`account.txt` 含明文凭证**：按**已泄露**处理；gitignore + 历史清除
- **`AutoUpdater`**：**已决议删除**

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
| 停止点 | `stop_before_submit=true`（默认） | 见 §5.4 精确定义 |
| 验证码 | 检测 → 停止 → 提示人工 | 不集成 solver |
| License | 免费版无需 Key；Pro 可选 `CLOAKBROWSER_LICENSE_KEY` | 非 P0 阻塞 |
| 代理 | 不实现 | 超出极简范围 |
| 失败截图 | 默认关闭 | 见 §6.2 |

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
| `driver.quit()` × N | `browser.close()` 一次（finally） |
| `driver.execute_script(token注入)` | **删除** |
| `--proxy-server=...` 循环注入 | **删除** |
| `ChromeOptions.add_argument(...)` | 依赖 CloakBrowser 默认 stealth；必要时 `launch(args=[...])` |

### 4.1 推荐代码形态（示意，非 PR 代码变更）

```python
import os
from cloakbrowser import launch

launch_kwargs = {
    "headless": config["Browser"]["headless"],
    "locale": config["Browser"]["locale"],
}
# 仅 Pro 需要；免费版不传 license_key
if key := os.environ.get("CLOAKBROWSER_LICENSE_KEY"):
    launch_kwargs["license_key"] = key

browser = launch(**launch_kwargs)
try:
    page = browser.new_page()
    page.set_default_timeout(config["Browser"]["timeout_ms"])
    page.goto("https://outlook.live.com/owa/?nlp=1&signup=1")
    page.locator("#MemberName").wait_for(state="visible")
    page.locator("#MemberName").fill(email_local_part)
    page.locator("#iSignupAction").click()  # 中间步骤「下一步」，允许
    # ... 更多中间步骤 ...
    page.locator("#BirthYear").fill(str(birth_year))
    if config["Browser"]["stop_before_submit"]:
        return  # 不点击 birth 后的 iSignupAction
    page.locator("#iSignupAction").click()  # 仅 stop_before_submit=false 时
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
"Common.ProxyCheckTimeout": "..."
```

### 5.2 新增

```json
"Browser": {
  "headless": false,
  "timeout_ms": 30000,
  "locale": "en-US",
  "stop_before_submit": true,
  "screenshot_on_failure": false
}
```

### 5.3 保留并修正

- `EmailInfo.Domain`：必须为 `@outlook.com` 或 `@hotmail.com` 单一值
- `EmailInfo.Country`：可选，**默认 `""`**；为空时不操作 `#Country`
- `EmailInfo.*Length` / `minBirthDate` / `maxBirthDate`：仅用于生成测试数据
- `Common.Prefix` / `Timer`：保留

### 5.4 `stop_before_submit` 精确定义

**默认值：** `true`

| 行为 | `stop_before_submit=true` |
|------|---------------------------|
| 填写 email / password / name，并逐步点击 `#iSignupAction` 推进 | **允许**（普通「下一步」） |
| 填写 birth month/day/year | **允许** |
| birth 填写完成后点击 `#iSignupAction`，进入 FunCaptcha / 建号阶段 | **禁止** |
| 将所有 `#iSignupAction` 一概视为最终 submit 而全部跳过 | **错误做法** |

**对照现有 `main.py`：** birth 信息填写后的 `#iSignupAction`（L276）是应被阻止的「最终阶段入口」；此前的 `#iSignupAction` 点击（L249、L258、L264）属于允许的前序步骤。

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
| AutoUpdater | `main.py` L34–101（**已决议删除**） |

### 6.2 失败截图策略

| 规则 | 说明 |
|------|------|
| 默认值 | `screenshot_on_failure: false`（关闭） |
| 启用条件 | 仅当实现能**清空或遮盖**密码、邮箱、姓名等敏感字段后才允许设为 `true` |
| 验收 | **不得**将「截图不含敏感信息」作为无法在 CI/自动化中验证的硬性验收项 |

### 6.3 必须新增的保护

- `.gitignore` 增加：`account.txt`, `accounts.txt`, `proxy.txt`, `.cloakbrowser/`
- `account.txt` 从 Git 历史中清除；现有凭据按**已泄露**处理
- 日志仅输出：步骤、耗时、打码邮箱（可选）、停止原因
- 默认 `stop_before_submit=true`

### 6.4 人工验证节点

当检测到以下任一条件：

- `#enforcementFrame` 可见
- 页面出现 FunCaptcha / Turnstile 等安全验证 UI

**自动化必须：**

1. 停止后续点击/填表
2. 输出：`检测到安全验证，请在浏览器中手动完成。`
3. headed 模式下可选 `input("按 Enter 继续观察...")` 后直接 `close`
4. **禁止**调用 solver、**禁止**注入 token

### 6.5 CloakBrowser 授权说明

| 场景 | 说明 |
|------|------|
| 免费版 | `launch()` 可直接使用，**不要求** License Key |
| Pro 最新二进制 | 设置 `CLOAKBROWSER_LICENSE_KEY` 环境变量 |
| `cloakbrowser login` | 可选，**不是** P0 必需或验收前置条件 |

---

## 7. 依赖版本策略

**原则：**

1. 以 [PyPI cloakbrowser](https://pypi.org/project/cloakbrowser/) **当前最新稳定版**为准
2. 实施时在 `requirements.txt` 写 **`cloakbrowser==<version>`** 精确锁定
3. **不使用** `cloakbrowser>=...` 等最低版本约束
4. 文档不在正文重复写死具体版本号；实施 PR 提交时注明所查询的 PyPI 版本与验证日期

**示例（实施 PR 中填写实际查询结果）：**

```
cloakbrowser==<PyPI 当前最新稳定版>
colorama==0.4.6
unique-names-generator~=1.0.2
```

---

## 8. 文件变更清单

### 8.1 修改（implementation PR，非本文档 PR）

- `main.py` — 底座与流程重写
- `config.json` — 结构简化
- `Utils.py` — 移除 `logger()` 明文落盘
- `requirements.txt` — 依赖替换（精确锁定）
- `README.md` — 安装与使用说明
- `.gitignore` — 敏感文件

### 8.2 删除（implementation PR）

- `anycaptcha.py`
- `proxy.txt`
- `AutoUpdater` 类（从 `main.py` 移除）

### 8.3 新增（文档 PR #2）

- `docs/PRD.md`
- `docs/reform-plan-cloakbrowser-migration.md`

### 8.4 Git 历史清理（implementation PR）

- 从 Git 历史中移除 `account.txt`（如 `git filter-repo` 或等效方案）
- 停止追踪并 gitignore

---

## 9. 分步实施计划

> 以下步骤在 **本文档 PR 合并后** 另开 implementation PR 执行。

| 步骤 | 内容 | 验证 |
|------|------|------|
| 0 | 查询 PyPI 最新稳定版，写入 `requirements.txt` 精确锁定 | `pip install -r requirements.txt` |
| 1 | 更新 `config.json`、`.gitignore`；删除 `anycaptcha.py`、`proxy.txt`、AutoUpdater | 配置加载正常 |
| 2 | 清除 `account.txt` Git 历史；安全化 `Utils.py` | 无明文文件写入；历史中无 account.txt |
| 3 | 重写 `main.py`：CloakBrowser + locator + 单次 run + stop_before_submit | 无 License 时可运行；默认在 birth 后停止 |
| 4 | 验证码检测与人工节点 | headed 模式下提示正确 |
| 5 | 更新 `README.md` | 按文档从零可运行（免费版无需 Key） |

---

## 10. 验收标准

- [ ] 无 Selenium / ChromeDriver 依赖与文档
- [ ] 使用 CloakBrowser 官方 `launch()` API
- [ ] `requirements.txt` 为 `cloakbrowser==<version>` 精确锁定（非 `>=`）
- [ ] 无固定 `sleep` DOM 同步
- [ ] 无批量循环、代理轮换、Captcha 集成、token 注入、AutoUpdater
- [ ] 单次 smoke test：默认完成前序表单，birth 后停止，不进入安全验证阶段
- [ ] 免费版在无 `CLOAKBROWSER_LICENSE_KEY` 时可运行
- [ ] 无密码/Token 泄露到日志或 git
- [ ] `account.txt` 已 gitignore 且从 Git 历史清除
- [ ] PRD 与本文档一致

**不纳入验收：** 失败截图（默认关闭）。

---

## 11. 已决议项

| 议题 | 决定 |
|------|------|
| AutoUpdater | **删除** |
| account.txt | 加入 `.gitignore`、停止追踪、**从 Git 历史中清除**；现有凭据按**已泄露**处理 |
| Country | 配置可选，默认留空；为空时不操作 `#Country` |
| stop_before_submit | 默认 `true`；允许前序「下一步」，禁止 birth 后进入安全验证/建号（见 §5.4） |
| reach_captcha_only | **不增加** |
| 失败截图 | 默认关闭；仅敏感字段已清空/遮盖后才可启用 |
| CloakBrowser 授权 | 免费版无需 Key；`CLOAKBROWSER_LICENSE_KEY` 仅 Pro；非 P0 |

---

## 12. 参考资料

- CloakBrowser GitHub: https://github.com/CloakHQ/CloakBrowser
- CloakBrowser PyPI: https://pypi.org/project/cloakbrowser/
- Playwright Python Locators: https://playwright.dev/python/docs/locators
- 当前仓库入口: `main.py` → `eGen().run()`

---

*本文档为改造提案正文。文档 PR 批准后再进行代码实施。*
