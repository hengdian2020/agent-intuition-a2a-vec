# 执行回执：`[HE-HARNESS-FIX-20261204]`

## 1. 范围与状态

| 项 | 状态 | 验收证据 |
|---|---|---|
| P0 `sendto` / DNS 禁网 | **完成** | 6/6 `blocked=YES`；`ALL_BLOCKED=True`；localhost 解析正常 |
| P1 bootstrap hook 隔离 | **完成** | 直接清理、`check_code.py`、真实 `run_arm` manifest 三条路径 |
| P3 Edit 放行口径 | **完成** | 原始拒绝 + 精确目标复现 + A/D/B/C/E/F/G/H 矩阵 + 真实 smoke |
| P2 `replay_state` 改名 | **未做** | 可选、非阻塞；见 `P2_NOTE.md` |

## 2. P0

命令：

```bash
PYTHONPATH=<fix>/harness python3 harness/network_selftest.py
```

结果：

```text
no_agent_files  connect         YES
no_agent_files  udp_sendto      YES
no_agent_files  dns_getaddrinfo YES
with_agent_files connect         YES
with_agent_files udp_sendto      YES
with_agent_files dns_getaddrinfo YES
ALL_BLOCKED=True
```

localhost：

```json
{"localhost_getaddrinfo": ["::1", 80, 0, 0], "localhost_gethostbyname": "127.0.0.1", "loopback_getaddrinfo": ["127.0.0.1", 80], "ok": true}
```

完整 stdout：`evidence/P0_NETWORK_SELFTEST.stdout`、`evidence/P0_LOCALHOST.stdout`。

## 3. P1

### 3.1 直接清理 + `check_code.py`

`evidence/P1_CLEANUP_SELFTEST.stdout`：

```json
{"direct_ok": true, "check_code_returncode": 0, "check_code_policy_ok": true,
 "check_code_changed_files": [], "all_ok": true}
```

### 3.2 真实 `run_arm` manifest

`evidence/P1_ACTUAL_MANIFEST/run_manifest.json`：

```text
sitecustomize.py  existed=true  tracked=true  action=quarantined_restored
usercustomize.py  existed=true  tracked=true  action=quarantined_restored
bootstrap_cleanup_ok=true
```

运行后 `git status --short` 为空；两个基线文件仍在，Agent 版本在 `bootstrap_quarantine/` 下。

## 4. P3

- 原始拒绝：`evidence/P3_ORIGINAL_DENIAL/codebuddy_log_excerpt_1.txt`；原始 argv 是单参数 `"Bash(...),Read,Edit"`。
- 精确目标复现：`evidence/P3_ORIGINAL_DENIAL/smoke3_denied_call.json`，目标 `/private/tmp/cb_smoke3.wWcrgl/README.md`，Edit 被拒。
- 修正后 print-only：`evidence/P3_PRINT_ONLY.stdout`，`--allowedTools` 为三条独立 argv，无 `--settings`。
- 修正后真实执行：`evidence/P3_ACTUAL_SMOKE/run_manifest.json`，`exit_code=0`，`permission_settings_used=false`；`git_diff.patch` 为 `old`→`new`。

详细矩阵与结论见 `P3_EDIT_PERMISSION.md`。

## 5. 替换件 SHA256

```text
de898e889b7c7052fae15413e511e9fb5563495f61fdd34c607fba2bc60f24c6  harness/check_code.py
fffef68266db08f282a3e015736b356959f7c53e752685a6229dc3303ddcc13d  harness/network_selftest.py
7b05675ac395b79443bcc45d95707b56d8b78c6c4e69fd9d7ca8b43719f7aa3e  harness/p1_cleanup_selftest.py
a31f921e5d8d8eaa681ad091ddc886fd8eb3abdc5512464a8f2fa58bb7001112  harness/run_arm.py
b0605574a3d836576695762a2927aa2d15ca726ddc529baf031d9b28ab299933  harness/sitecustomize.py
```

## 6. 未决与边界

- P2 未做；改名和 G1.2 重搜留给独立变更单。
- P0 是进程内 Python 阻断，不是内核沙箱；`import _socket` / 另起环境不在本层。靠工具白名单、P1 清理、protected names 收敛。
- 历史 `CARRIER_STEP1_M4BUDGET_20261204/harness/` 与 `G2_PROBE_20261204/harness/` 未覆盖；本包是合并替换件。
- 原始 `P01_try2` 的 Edit `file_path` 未落日志；本文不补猜，使用同装置、同拒绝文本的 `cb_smoke3` 复现给出精确目标。
