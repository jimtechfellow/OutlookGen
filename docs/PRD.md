# OutlookGen 产品需求文档（PRD）

| 字段 | 值 |
|------|-----|
| 文档版本 | v0.2-draft |
| 状态 | 提案中（待 PR 评审） |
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
- 用于验证：能否通过 CloakBrowser 导航 Outlook 注册页、定位表单、填写测试数据、在提交前或验证码处安全停止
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
| 维护者 | 验证 CloakBrowser 集成是否正常 | 单次运行成功启动浏览器、完成表单步骤、干净退出 |
| 审查者 | 阅读 PR / 文档理解改造范围 | 有清晰 PRD、改造方案、验收标准 |
| 本地开发者 | 观察 headed 模式下的页面行为 | 可见浏览器窗口，遇验证码时收到明确人工处理提示 |

**不在目标用户范围内：** 需要大规模自动化建号、自动过验证码的生产化运营场景。

---

## 4. 功能需求

### 4.1 必须实现（P0）

| ID | 需求 | 验收标准 |
|----|------|----------|
| F-01 | 使用 CloakBrowser `launch()` 启动浏览器 | `requirements.txt` 含 `cloakbrowser`；无 `selenium` |
| F-02 | Playwright 风格页面操作 | 使用 `page.goto`、`locator`、`fill`、`click`、`select_option` |
| F-03 | 显式状态等待 | 使用 `locator.wait_for` 或 Playwright expect；`main.py` 无固定 `sleep` 作 DOM 同步 |
| F-04 | iframe 定位能力 | 使用 `frame_locator`；不在 iframe 内调用验证码 solver |
| F-05 | 单次测试流程 | `run()` 仅执行一次；无 `while True` 批量循环 |
| F-06 | 默认不完成真实注册 | `stop_before_submit=true` 时，填表至 birth 信息后停止，不点击最终提交 |
| F-07 | 验证码人工节点 | 检测到安全验证 UI 时停止自动化，提示用户手动处理；不注入 token |
| F-08 | 统一浏览器生命周期 | 每次运行一次 `launch` + 一次 `close`；`try/finally` 保证清理 |
| F-09 | 配置校验 | 启动前校验 `Domain` 等为合法单一值；License 通过环境变量或 `cloakbrowser login` |
| F-10 | 敏感信息保护 | 不打印/记录密码、Token、Cookie；不追加明文凭证文件 |

### 4.2 明确不做（Out of Scope）

| ID | 排除项 |
|----|--------|
| X-01 | Selenium、ChromeDriver、`DriverArguments` 配置 |
| X-02 | `anycaptcha.py`、`2captcha-python`、FunCaptcha token 注入 |
| X-03 | 代理文件读取、代理轮换、`check_proxy` |
| X-04 | 无限批量运行、`eGenerated` / `solvedCaptcha` 计数器 |
| X-05 | `AutoUpdater` 远程覆盖本地代码 |
| X-06 | 复杂抽象层、GUI、Computer Use |
| X-07 | 验证码 API 余额查询、控制台标题展示余额 |

### 4.3 可选（P1，实施阶段再定）

| ID | 需求 | 说明 |
|----|------|------|
| O-01 | 失败时截图 | `page.screenshot(path="error.png")`，不含敏感字段 |
| O-02 | 邮箱日志打码 | 如 `ab***@outlook.com` |
| O-03 | 从 git 历史移除 `account.txt` | 需维护者确认 |

---

## 5. 非功能需求

### 5.1 安全

- 密码、Token、Cookie、个人信息：不得硬编码、明文打印或写入普通日志
- `account.txt` / `accounts.txt` / `proxy.txt` 加入 `.gitignore`
- License Key 仅通过 `CLOAKBROWSER_LICENSE_KEY` 或 `~/.cloakbrowser/license.key`，不进 `config.json`

### 5.2 可维护性

- 保持现有文件结构：`main.py`、`Utils.py`、`config.json`
- Locator 集中定义，便于 DOM 变更时修改
- README 与 PRD 同步更新

### 5.3 可观察性

- 默认 `headless=false`（可配置），便于人工观察
- 日志输出步骤名、耗时、停止原因；不输出凭证

### 5.4 依赖

| 包 | 用途 |
|----|------|
| `cloakbrowser>=0.5.1` | 浏览器底座（内含 Playwright） |
| `colorama` | 终端彩色输出 |
| `unique-names-generator` | 测试数据生成 |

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
    "stop_before_submit": true
  },
  "EmailInfo": {
    "Domain": "@outlook.com",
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

### 6.2 环境变量

| 变量 | 用途 |
|------|------|
| `CLOAKBROWSER_LICENSE_KEY` | CloakBrowser 授权（优先于配置文件） |

---

## 7. 流程规格

```
启动 → 读取 config → CloakBrowser launch → new_page
  → goto signup URL
  → 等待表单可见
  → 填写 email / password / name / country / birth
  → [stop_before_submit?] 是 → 打印摘要并 close
  → 否 → 继续 → 检测验证码 iframe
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
5. `python main.py` 单次运行：启动 → 填表 → 停止 → 退出码 0
6. 无密码/Token 出现在 stdout 或新增日志文件
7. README 说明 CloakBrowser 安装与单次测试语义
8. 本 PRD 与改造方案文档已提交至 `docs/`

---

## 9. 里程碑

| 阶段 | 交付物 | 状态 |
|------|--------|------|
| M0 | PRD + 改造方案文档（本文档 + reform-plan） | 进行中 |
| M1 | 依赖与配置清理 | 未开始 |
| M2 | `main.py` 底座替换 | 未开始 |
| M3 | 安全与文档收尾 | 未开始 |
| M4 | PR 合并 | 未开始 |

---

## 10. 风险与假设

| 风险 | 缓解 |
|------|------|
| Outlook 注册页 DOM 变更 | Locator 集中管理；失败截图 |
| CloakBrowser 首次下载体积大 | 文档说明 `python -m cloakbrowser install` |
| 无 License 时能力受限 | 文档说明 `cloakbrowser login` |
| 当前代码硬编码 Country=Turkey | 改造时改为可配置或使用中性默认值（见改造方案） |

### 假设

- 审查者同意将项目定位从「批量生成器」收窄为「单次 smoke test」
- CloakBrowser 0.5.x 官方 `launch()` API 保持稳定
- 测试环境可访问 `outlook.live.com` 注册页

---

## 11. 文档索引

- [改造方案（PR 提案正文）](./reform-plan-cloakbrowser-migration.md)
- 实施后更新：`README.md`（安装与运行说明）

---

## 12. 变更记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v0.1 | — | （无历史 PRD，首版自当前仓库分析生成） |
| v0.2-draft | 2026-07-25 | Selenium → CloakBrowser 改造提案 PRD |
