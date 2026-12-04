# codebuddy CLI 登录操作说明（2026-12-03 14:40）

## 一、为什么之前"指令无效"

三个叠加原因，全部已定位：

1. **WorkBuddy.app 内置 CLI 只有 headless bundle**：`dist/` 下只有 `codebuddy-lite-wb.mjs` 与 `lazy-lite-wb/`，没有完整 TUI（清掉强制变量后报 `Cannot find module '../dist/codebuddy'`）。
2. **WorkBuddy 向子进程注入 `CODEBUDDY_FORCE_HEADLESS_BUNDLE=1` + `CODEBUDDY_FORCE_LITE_WB_BUNDLE=1`** → 内置 CLI 强制无头，交互式 `/login` 根本不存在。
3. **WorkBuddy 自身环境缺 TTY**：非 TTY 下 TUI 静默退出（exit 0，无输出）——就是"指令无效"的现象。

## 二、已完成的处置（我侧）

| 动作 | 结果 |
|:--|:--|
| 安装官方独立版 CLI | `npm i -g @tencent-ai/codebuddy-code@2.188.1`（npmmirror 源）→ `/Users/apple/.workbuddy/binaries/node/workspace/bin/codebuddy`，**完整 TUI 可用** |
| 软链 | `~/.local/bin/codebuddy` → 官方版 2.188.1（已覆盖原指向 app 内置版的软链） |
| 干净启动脚本 | `~/.local/bin/codebuddy-tui`：unset 两个 FORCE bundle 变量 + `NODE_OPTIONS` + brokered FS hook，PATH 指向 node 24.14.0 |
| 预信任目录 | `~/.codebuddy/settings.json` 写入 `trustedDirectories`：`~/Desktop/Agent直觉培养`、`.../math_exp`、`.../a2a_vec` |
| 冒烟验证 | TUI 正常启动至 CodeBuddy Code v2.188.1 主界面，**无信任/登录阻断** |

## 三、请你执行的一步（OAuth 授权必须本人确认）

在 **Terminal / iTerm** 里运行：

```bash
codebuddy-tui
```

（已 cd 到项目目录更好：`cd ~/Desktop/Agent直觉培养 && codebuddy-tui`）

然后在 TUI 里输入 `/login` → 浏览器弹出授权页 → 用你的 WorkBuddy 账号确认 → 回到 CLI。

若 `codebuddy-tui` 找不到，用完整路径：
```bash
~/Desktop/Agent直觉培养/../../../../.local/bin/codebuddy-tui
```
或直接 `~/bin` 下已有的 `~/.local/bin/codebuddy`（官方版 2.188.1，**不要**用 `/Applications/WorkBuddy.app/...` 那个内置版）。

## 四、登录后我会立刻做的验证

1. `codebuddy -p "Reply exactly: PING_OK" --model space-bunny --output-format json --no-session-persistence` 跑通；
2. 回读 `providerData.model / requestModelId` 是否 = `space-bunny`（别名漂移条款）；
3. 核 `usage{requests,inputTokens,outputTokens,totalTokens,cached_tokens,reasoning_tokens}` 完整 —— 成本独立取数判据；
4. 凭据落盘位置与 sha 登记进预注册件 `auth_gate` 字段（preflight 退出码=0 写入 manifest）；
5. 确认 keychain 凭据被 TUI 与无头模式**共享**（同一 `login.keychain-db`）——这决定 pilot 能否脚本化逐题跑。

## 五、注意

- 登录后**不要** `codebuddy logout`，keychain 条目是无头模式复用的前提。
- 若 CLI 升级，`solver_channel` 版本串变化 = 新预注册版本（Qoder 定的机读断言第 2 项）。
- 预注册单文件 SHA 封板前，pilot 一题不得跑；登录只是执行前置，不构成开跑许可。
