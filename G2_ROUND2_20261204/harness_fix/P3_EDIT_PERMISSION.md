# P3：Edit 放行口径（证据、纠正、处置）

## 0. 结论先行

我此前把 Edit 被拒归因为「`dontAsk` 下必须用 `--settings` 把 Edit 写进 `permissions.allow`」。这个归因**不成立**。

在 `codebuddy` v2.188.1、同一台机器上复现后，根因是两点叠加：

1. **参数形式**：`--allowedTools "Read,Edit"` 是**一个逗号串参数**，CLI 没有把它拆成两条规则；`Edit` 实际没有进入 allow 列表。
2. **路径 realpath**：即使把 `Edit` 单独传入，规则写成 `/tmp/.../**`，目标却解析为 `/private/tmp/...`，仍然不匹配。

把 `Edit` 作为独立 argv、并把路径写成**解析后的绝对路径**后，`dontAsk` 下可以直接改文件，不需要 `--settings`。因此处置是：保留 `dontAsk`，保留路径作用域，删掉 `--settings`；不使用 `-y`，不使用 `bypassPermissions`。

## 1. 原始拒绝证据

来源：`G2_PROBE_20261204/run/P01_try2/run_manifest.json`

原始 argv 中的关键部分：

```json
"--tools", "Bash,Edit,Read",
"--allowedTools",
"Bash(/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9 -m unittest:*),Read,Edit",
"--permission-mode", "dontAsk"
```

注意：这是**单个逗号串**，不是分开的 `Read`、`Edit`。

同一次运行的 Edit 拒绝原文（完整日志行在 `evidence/P3_ORIGINAL_DENIAL/codebuddy_log_excerpt_1.txt`）：

```text
[ToolManager] execute | tool=Edit | callId=call_01a23f1ae97f707b87e42511
Tool Edit blocked by PreToolUse hook
PermissionDeniedError: Permission to use Edit has been denied because this tool
requires approval but permission prompts are not available in non-interactive mode.
```

cwd：

```text
/Users/apple/Desktop/Agent直觉培养/G2_PROBE_20261204/run/P01_try2/work/rg2_P01_B_4df2c936
```

**证据缺口**：这次调用的 `file_path` 没有写进 codebuddy 日志（日志只记录 tool 名、callId、错误文本），所以不能从这条日志唯一补出目标绝对路径；本文不猜。下面用同一 CLI、同一拒绝文本的受控复现补上精确目标。

## 2. 受控复现：精确目标与拒绝

复现目录：`/private/tmp/cb_smoke3.wWcrgl`

原始工具调用（`evidence/P3_ORIGINAL_DENIAL/smoke3_denied_call.json`）：

```json
{
  "name": "Edit",
  "input": {
    "file_path": "/private/tmp/cb_smoke3.wWcrgl/README.md",
    "old_string": "old",
    "new_string": "new"
  }
}
```

返回：

```text
Error: Permission to use Edit has been denied because this tool requires approval
but permission prompts are not available in non-interactive mode. ...
To allow this tool, the user can either:
(1) re-run with codebuddy -p -y "<prompt>" or codebuddy -p --permission-mode
    bypassPermissions "<prompt>" to bypass all permission checks, or
(2) add "Edit" to the "permissions.allow" list in settings to permanently allow it.
```

这个复现与 `P01_try2` 的拒绝文本一致。它说明：拒绝不是「目标在 workspace 外」这种正确阻断——`/private/tmp/cb_smoke3.wWcrgl/README.md` 就是该次运行的 cwd 内文件，编辑是任务本意。

## 3. 放行矩阵

同一 CLI、`--permission-mode dontAsk`、`--tools "Read,Edit"`；只有 `--allowedTools` 形式不同。目标均在该 case 的 cwd 下。

| Case | `--allowedTools` 形式 | 目标（realpath） | 结果 |
|---|---|---|---|
| A | 单参数 `"Read,Edit"` | `/private/tmp/p3_edit_matrix_47885/A_default_sources/README.md` | 拒绝 |
| D | 单参数 `"Read,Edit"` + `--setting-sources project` | `/private/tmp/p3_edit_matrix_47885/D_project_only/README.md` | 拒绝 |
| B | 单参数 `"Read,/tmp/.../B_match_dir/**"` | `/private/tmp/p3_path_matrix_48214/B_match_dir/README.md` | 拒绝 |
| C | 单参数、路径模式不匹配 | `/private/tmp/p3_path_matrix_48214/C_mismatch/README.md` | 拒绝 |
| E | 独立参数 `Edit` | `/private/tmp/p3_arg_matrix_48373/E_single_arg/README.md` | **写入成功** |
| F | 独立参数 `Read Edit` | `/private/tmp/p3_arg_matrix_48373/F_multi_arg/README.md` | **写入成功** |
| G | 独立参数 `Read "Edit(/tmp/.../G_path_edit/**)"`（路径用 `/tmp`） | `/private/tmp/p3_path_multi_48489/G_path_edit/README.md` | 拒绝（realpath 不匹配） |
| H | 独立参数 `Read "Edit(/private/tmp/.../H_path_real/**)"`（realpath） | `/private/tmp/p3_path_multi2_48554/H_path_real/README.md` | **写入成功** |

由 A/E/F 可见：问题首先是**参数是否拆分**，不是 `dontAsk` 本身。
由 G/H 可见：即使拆分了，路径模式必须匹配 CLI 看到的 realpath；`/tmp` 与 `/private/tmp` 不能互相替代。

## 4. 修正后的 harness 口径

`harness/run_arm.py` 现在生成：

```text
--tools Bash,Edit,Read
--allowedTools
  Bash(<abs python> -m unittest:*)
  Read
  Edit(<isolated cwd realpath>/**)
--disallowedTools WebFetch,WebSearch
--permission-mode dontAsk
--max-turns 24
--no-session-persistence
```

明确不包含：

- `--settings`
- `--setting-sources`
- `-y`
- `--permission-mode bypassPermissions`

manifest 中：

```json
"permission_settings_used": false,
"setting_sources": "default",
"tool_allowlist": [
  "Bash(<abs python> -m unittest:*)",
  "Read",
  "Edit(<isolated cwd realpath>/**)"
]
```

### print-only 核对

`evidence/P3_PRINT_ONLY.stdout` 显示 `--allowedTools` 后面是三条独立 argv；没有 `--settings` / `--setting-sources`。

### 真实执行核对

`evidence/P3_ACTUAL_SMOKE/run_manifest.json`：

- `exit_code=0`, `timed_out=false`
- `permission_settings_used=false`, `setting_sources="default"`
- `tool_allowlist` 的 Edit 规则是 `/private/var/.../rr99_P3SMOKE2_B_9166350b/**`
- 模型返回：`README.md 中的 old 已改为 new`
- `evidence/P3_ACTUAL_SMOKE/git_diff.patch`：

```diff
-old
+new
```

即：不使用 `--settings`，在 `dontAsk` 下 Edit 可用；路径仍被限制在隔离 repo copy 内。

## 5. 处置

1. **采纳 (i) 类修正**：改参数形式和路径作用域，不改安全边界，不采用 (ii) 的「这是正确阻断、不要放行」。
2. 保留 `dontAsk`；不引入 `-y` / `bypassPermissions`。
3. 路径作用域使用 `repo_copy` 的 realpath；对 macOS 的 `/tmp` → `/private/tmp` 解析有显式处理。
4. 若未来要把 `--settings` 加回来，必须精确枚举 `Read`、`Edit(<repo copy abs path>/**)`、`Bash(<abs python> -m unittest:*)`，并保留 `dontAsk`；当前实现不需要它，故删除。

## 6. 复现命令骨架

```bash
export PATH="/Users/apple/.workbuddy/binaries/node/versions/24.14.0/bin:$PATH"
codebuddy -p "把 README.md 的 old 改为 new" \
  --output-format json \
  --tools "Read,Edit" \
  --allowedTools Read "Edit(/private/tmp/<case>/README.md)" \
  --permission-mode dontAsk \
  --no-session-persistence
```

对目录作用域，用 `Edit(/private/tmp/<case>/**)`；不要用单参数 `"Read,Edit"`。
