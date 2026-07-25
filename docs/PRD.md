# OutlookGen 产品需求文档（PRD）

| 字段 | 值 |
|------|-----|
| 文档版本 | v0.3-draft |
| 状态 | 提案中（文档修订，待再评审） |
| 最后更新 | 2026-07-25 |
| 关联提案 | [改造方案：Selenium → CloakBrowser](./reform-plan-cloakbrowser-migration.md) |

---

## 1. 背景与问题陈述

OutlookGen 是一个极简 Python 项目，当前通过 **Selenium + ChromeDriver** 驱动 Outlook/Hotmail 注册页自动化。随着维护成本上升、同步机制脆弱、以及业务范围与安全边界不清晰，项目需要进行**底座重构**，而非功能扩张。

### 1.1 当前痛点

| 类别 | 现状 | 影响 |
|------|------|------|
| 浏览器底座 | Selenium 4 + ChromeOptions + 本地 ChromeDriver | 平台耦合、参数过时、与 stealth 方案重复 |
| 同步机制 | 自定义 `fElement()` 轮询 + 多处固定 `sleep` | 不稳定、难调试、无法表达页面状态 |
| 业务范围 | 无限循环批量建号、代理轮换、验证码求解、token 注入 | 超出「迷你测试工具」定位，合规与安全风险高 |
| 敏感信息 | 明文打印/落盘密码，历史凭证文件在仓库中 | 泄露风险 |
| 配置 | Captcha、DriverArguments、Proxy 等字段与目标不符 | 误导使用者、增加维护面 |

### 1.2 改造目标（一句话）

将浏览器自动化底座替换为 **CloakBrowser 官方 Playwright 兼容接口**，保留最小必要的页面操作能力，改为**单次、可观察的注册流程 smoke test**，明确人工验证节点，不扩展批量或风控绕过能力。

---

## 2. 产品定位

### 2.1 是什么

- 一个**本地可运行的浏览器自动化 smoke test 工具**
- 用于验证：能否通过 CloakBrowser 导航 Outlook 注册页、定位表单、填写测试数据，并在进入最终安全验证/账号创建阶段前安全停止
- 命令行入口保持不变：`python main.py`

### 2.2 不是什么

- 不是批量账号生成器
- 不是验证码求解服务集成
- 不是代理轮换/风控绕过框架
- 不是 GUI、Computer Use 或复杂自动化平台
- 不在文档或代码中提供绕过 Microsoft 安全验证的指引

---

## 3. 用户与使用场景

| 角色 | 场景 | 期望结果 |
|------|------|----------|
| 维护者 | 验证 CloakBrowser 集成是否正常 | 单次运行成功启动浏览器、完成前序表单步骤、干净退出 |
| 审查者 | 阅读 PR / 文档理解改造范围 | 有清晰 PRD、改造方案、验收标准 |
| 本地开发者 | 观察 headed 模式下的页面行为 | 可见浏览器窗口，遇验证码时收到明确人工处理提示 |

**不在目标用户范围内：** 需要大规模自动化建号、自动过验证码的生产化运营场景。

---

## 4. 功能需求

### 4.1 必须实现（P0）

| ID | 需求 | 验收标准 |
|----|------|----------|
| F-01 | 使用 CloakBrowser `launch()` 启动浏览器 | `requirements.txt` 含精确锁定的 `cloakbrowser==<version>`；无 `selenium` |
| F-02 | Playwright 风格页面操作 | 使用 `page.goto`、`locator`、`fill`、`click`、`select_option` |
| F-03 | 显式状态等待 | 使用 `locator.wait_for` 或 Playwright expect；`main.py` 无固定 `sleep` 作 DOM 同步 |
| F-04 | iframe 定位能力 | 使用 `frame_locator`；不在 iframe 内调用验证码 solver |
| F-05 | 单次测试流程 | `run()` 仅执行一次；无 `while True` 批量循环 |
| F-06 | `stop_before_submit` 默认行为 | 见 §6.3；允许点击各步骤间普通「下一步」，填完出生信息后停止，不进入最终安全验证/建号阶段 |
| F-07 | 验证码人工节点 | 检测到安全验证 UI 时停止自动化，提示用户手动处理；不注入 token |
| F-08 | 统一浏览器生命周期 | 每次运行一次 `launch` + 一次 `close`；`try/finally` 保证清理 |
| F-09 | 配置校验 | 启动前校验 `Domain` 等为合法单一值 |
| F-10 | 敏感信息保护 | 不打印/记录密码、Token、Cookie；不追加明文凭证文件 |

### 4.2 明确不做（Out of Scope）

| ID | 排除项 |
|----|--------|
| X-01 | Selenium、ChromeDriver、`DriverArguments` 配置 |
| X-02 | `anycaptcha.py`、`2captcha-python`、FunCaptcha token 注入 |
| X-03 | 代理文件读取、代理轮换、`check_proxy` |
| X-04 | 无限批量运行、`eGenerated` / `solvedCaptcha` 计数器 |
| X-05 | `AutoUpdater` 远程覆盖本地代码（**已决议：删除**） |
| X-06 | 复杂抽象层、GUI、Computer Use |
| X-07 | 验证码 API 余额查询、控制台标题展示余额 |
| X-08 | `reach_captcha_only` 等重复语义配置 |

### 4.3 可选（P1，实施阶段再定）

| ID | 需求 | 说明 |
|----|------|------|
| O-01 | 失败时截图 | **默认关闭**；仅当已清空或遮盖密码、邮箱、姓名等敏感字段后才允许启用 |
| O-02 | 邮箱日志打码 | 如 `ab***@outlook.com` |

---

## 5. 非功能需求

### 5.1 安全

- 密码、Token、Cookie、个人信息：不得硬编码、明文打印或写入普通日志
- `account.txt` / `accounts.txt` / `proxy.txt` 加入 `.gitignore`，停止追踪，并从 Git 历史中清除（**已决议**；现有凭据按已泄露处理）
- License Key 不进 `config.json`

### 5.2 CloakBrowser 授权（非 P0 阻塞项）

| 场景 | 要求 |
|------|------|
| 免费版启动 | **不要求** License Key；`launch()` 可直接使用 |
| Pro 最新二进制 | 可选设置 `CLOAKBROWSER_LICENSE_KEY` 环境变量 |
| `cloakbrowser login` | 可选便利方式，**不是** P0 验收前置条件 |

### 5.3 可维护性

- 保持现有文件结构：`main.py`、`Utils.py`、`config.json`
- Locator 集中定义，便于 DOM 变更时修改
- README 与 PRD 同步更新

### 5.4 可观察性

- 默认 `headless=false`（可配置），便于人工观察
- 日志输出步骤名、耗时、停止原因；不输出凭证

### 5.5 依赖

| 包 | 用途 | 版本策略 |
|----|------|----------|
| `cloakbrowser` | 浏览器底座（内含 Playwright） | 实施前查询 [PyPI cloakbrowser](https://pypi.org/project/cloakbrowser/) 当前最新稳定版，在 `requirements.txt` 中以 `cloakbrowser==<version>` **精确锁定**；不使用 `>=` 最低版本约束 |
| `colorama` | 终端彩色输出 | 保持现有锁定方式 |
| `unique-names-generator` | 测试数据生成 | 保持现有锁定方式 |

移除：`selenium`、`2captcha-python`、`tqdm`（若仅用于参数加载动画）

---

## 6. 配置规格（目标态）

```json
{
  "Common": {
    "Prefix": "&beGen&5>> ",
    "Timer": true
  },
  "Browser": {
    "headless": false,
    "timeout_ms": 30000,
    "locale": "en-US",
    "stop_before_submit": true,
    "screenshot_on_failure": false
  },
  "EmailInfo": {
    "Domain": "@outlook.com",
    "Country": "",
    "minBirthDate": 1980,
    "maxBirthDate": 1999,
    "PasswordLength": 10,
    "FirstNameLength": 5,
    "LastNameLength": 5
  }
}
```

### 6.1 删除的配置段

- `Captcha`（providers / api_key / site_key）
- `DriverArguments`
- `Common.ProxyFile`、`Common.ProxyCheckTimeout`、`Common.OutputFile`（若不再落盘凭证）

### 6.2 环境变量（可选）

| 变量 | 用途 |
|------|------|
| `CLOAKBROWSER_LICENSE_KEY` | 可选；仅在使用 CloakBrowser Pro 最新二进制时需要 |

### 6.3 `stop_before_submit` 精确定义

**默认值：** `true`

**含义：**

- **允许**完成前序多步骤表单，包括各步骤之间点击普通「下一步」按钮（如 `#iSignupAction` 用于 email → password → name → birth 等阶段推进）。
- **禁止**在填完出生信息（BirthMonth / BirthDay / BirthYear）之后，点击会进入**最终安全验证**（如 FunCaptcha iframe）或**账号创建完成**阶段的按钮。
- **不得**将所有 `#iSignupAction` 点击一概视为「最终 submit」而全部跳过。

**对照当前页面流程（`main.py` 现有步骤）：**

| 步骤 | 动作 | `stop_before_submit=true` 时 |
|------|------|------------------------------|
| 填写 MemberName → 点击 iSignupAction | 中间步骤「下一步」 | **允许** |
| 填写 PasswordInput → 点击 iSignupAction | 中间步骤「下一步」 | **允许** |
| 填写 FirstName/LastName → 点击 iSignupAction | 中间步骤「下一步」 | **允许** |
| 填写 Country（若配置）/ Birth → 点击 iSignupAction | 进入安全验证/建号阶段 | **禁止** |
| 之后 enforcementFrame / 验证码 | 最终安全验证 | 不应到达；若到达则走人工节点 |

### 6.4 `Country` 字段（已决议）

- 配置可选，**默认留空**（`""`）
- 为空时：**不操作**页面 `#Country` 字段，使用页面默认值
- 非空时：按配置值选择（如 `"Turkey"`）

---

## 7. 流程规格

```
启动 → 读取 config → CloakBrowser launch（免费版无需 License）
  → new_page → goto signup URL → 等待表单可见
  → [可选] 选择 hotmail 域名
  → 填写 email → 点击 iSignupAction（下一步，允许）
  → 填写 password → 点击 iSignupAction（下一步，允许）
  → 填写 first/last name → 点击 iSignupAction（下一步，允许）
  → [Country 非空则 select_option，否则跳过]
  → 填写 birth month/day/year
  → [stop_before_submit=true] → 停止，不点击 birth 后 iSignupAction → 打印摘要 → close
  → [stop_before_submit=false] → 点击 birth 后 iSignupAction
      → 检测安全验证 UI
          → 有 → 暂停，提示人工处理 → close
          → 无 → 观察终态 → close
```

**人工验证节点：** 出现 `#enforcementFrame` 或等效安全验证 UI 时，自动化必须停止。

---

## 8. 验收标准（Release Criteria）

1. `grep -r selenium main.py requirements.txt` 零匹配
2. `grep -rE 'captcha|solver|sessionToken|twocaptcha|anycaptcha' main.py` 零匹配
3. `grep 'while True' main.py` 零匹配
4. `grep 'sleep(' main.py` 零匹配（`input()` 等人机阻塞除外）
5. `python main.py` 单次运行：启动 → 完成前序表单 → 在 birth 后停止（默认）→ 退出码 0
6. 无密码/Token 出现在 stdout 或新增日志文件
7. 免费版 CloakBrowser 在无 `CLOAKBROWSER_LICENSE_KEY` 时可完成 smoke test
8. README 说明 CloakBrowser 安装与单次测试语义
9. 本 PRD 与改造方案文档已提交至 `docs/`
10. `account.txt` 已加入 `.gitignore` 并从 Git 历史中清除

**不纳入验收：** 失败截图（默认关闭，且无法在无法确认敏感字段已遮盖时作为硬性验收项）。

---

## 9. 里程碑

| 阶段 | 交付物 | 状态 |
|------|--------|------|
| M0 | PRD + 改造方案文档 | 文档修订中 |
| M1 | 依赖与配置清理 | 未开始 |
| M2 | `main.py` 底座替换 | 未开始 |
| M3 | 安全与文档收尾（含 account.txt 历史清除） | 未开始 |
| M4 | PR 合并 | 未开始 |

---

## 10. 风险与假设

| 风险 | 缓解 |
|------|------|
| Outlook 注册页 DOM 变更 | Locator 集中管理；日志输出失败步骤名 |
| CloakBrowser 首次下载体积大 | 文档说明 `python -m cloakbrowser install` |
| PyPI 版本更新 | 实施前查询 PyPI 并以精确版本锁定 |
| 历史 `account.txt` 凭证泄露 | 按已泄露处理；git 历史清除 + 轮换/作废凭据 |

### 假设

- 审查者同意将项目定位从「批量生成器」收窄为「单次 smoke test」
- CloakBrowser 官方 `launch()` API 与 Playwright sync API 保持兼容
- 测试环境可访问 `outlook.live.com` 注册页

---

## 11. 已决议项（原开放问题）

| 议题 | 决定 |
|------|------|
| AutoUpdater | **删除** |
| account.txt | 加入 `.gitignore`、停止追踪、**从 Git 历史中清除**；现有凭据按**已泄露**处理 |
| Country | 配置可选，默认留空；为空时不操作 `#Country` |
| stop_before_submit | 默认 `true`，按 §6.3 精确定义执行 |
| reach_captcha_only | **不增加**；保持单一 `stop_before_submit` 配置 |

---

## 12. 文档索引

- [改造方案（PR 提案正文）](./reform-plan-cloakbrowser-migration.md)
- 实施后更新：`README.md`（安装与运行说明）

---

## 13. 变更记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v0.1 | — | （无历史 PRD，首版自当前仓库分析生成） |
| v0.2-draft | 2026-07-25 | Selenium → CloakBrowser 改造提案 PRD |
| v0.3-draft | 2026-07-25 | 按 PR #2 评审意见修订：版本/授权/stop_before_submit/截图/已决议项 |
