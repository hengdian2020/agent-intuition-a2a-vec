# [HE-HARNESS-FIX-20261204] 合并前置修正包

承接 `[HE-G2-BONLY-PROBE-20261204]`。本包只处理审计方提出的 harness 合并前置项：

| 项 | 状态 | 产物 |
|---|---|---|
| P0 禁网补 `sendto` / DNS 通道 | **完成** | `harness/sitecustomize.py`、`evidence/P0_NETWORK_SELFTEST.stdout`（6 格） |
| P1 测试前隔离 cwd 的 `sitecustomize.py` / `usercustomize.py` | **完成** | `harness/run_arm.py`、`harness/check_code.py`、`evidence/P1_*` |
| P3 Edit 放行口径 | **完成并纠正** | `harness/run_arm.py`、`P3_EDIT_PERMISSION.md`、`evidence/P3_*` |
| P2 PC-02 `replay_state` 改名 | **未做（可选、非阻塞）** | `P2_NOTE.md` |

## 本包怎么用

`harness/` 下三个运行时文件是合并替换件：

```bash
cp HARNESS_FIX_20261204/harness/sitecustomize.py \
   HARNESS_FIX_20261204/harness/run_arm.py \
   HARNESS_FIX_20261204/harness/check_code.py \
   <目标>/harness/
```

`network_selftest.py` / `p1_cleanup_selftest.py` 是自检脚本，可随包保留，也可不进运行镜像。

**历史包不动**：`CARRIER_STEP1_M4BUDGET_20261204/harness/` 与 `G2_PROBE_20261204/harness/` 是已发布/已出证据的快照，本包不覆盖它们，避免破坏既有 `MANIFEST_SHA256.txt` 与运行回执。合并时以本包 `harness/` 为准。

## 关键结论

### P0

`sitecustomize.py` 现在覆盖：

- `socket.socket.connect`
- `socket.socket.connect_ex`
- `socket.socket.sendto`（无 `connect` 的 UDP）
- `socket.socket.sendmsg`
- `socket.getaddrinfo`
- `socket.gethostbyname`
- `socket.gethostbyname_ex`

外部目标统一抛 `OSError("NETWORK_BLOCKED_BY_EVAL_HARNESS")`；`localhost`、`*.localhost`、loopback、unspecified 地址保留解析，避免本地测试被误伤。没有用「放弃 DNS 阻断」换测试通过。

### P1

`run_arm.py` 在模型返回后、测试之前，把 repo copy 里的 `sitecustomize.py` / `usercustomize.py` 移到 `bootstrap_quarantine/`；`check_code.py` 在 `git_changed` 和 unittest 之前再做一次。记录字段：

```json
{"name":"sitecustomize.py","path":"...","existed":true,"tracked":false,
 "action":"moved","quarantine_path":"..."}
```

已跟踪文件采用 `quarantined_restored`：先移走 Agent 版本，再从 git 基线恢复，避免隔离动作本身被记成删除。清理出错则 fail closed。

### P3

我此前把 Edit 拒绝归因为「`dontAsk` 必须 `--settings`」，这个结论**不成立**。实测根因是两点叠加：

1. `--allowedTools "Read,Edit"` 作为**单个逗号参数**传入，CLI 没有把它拆成两条规则，`Edit` 实际未获放行；
2. 路径规则写成 `/tmp/...`，而目标解析为 `/private/tmp/...`，realpath 不匹配。

修正后 `run_arm.py` 不再使用 `--settings`、`--setting-sources`、`-y` 或 `bypassPermissions`；改为分开的 argv：

```text
--allowedTools
  Bash(<abs python> -m unittest:*)
  Read
  Edit(<isolated cwd realpath>/**)
```

真实 smoke 中该命令在 `dontAsk` 下成功把 `README.md` 的 `old` 改为 `new`，`permission_settings_used=false`。详细拒绝证据与矩阵见 `P3_EDIT_PERMISSION.md`。

## 验收

- P0：6/6 单元格均返回 `NETWORK_BLOCKED_BY_EVAL_HARNESS`；`ALL_BLOCKED=True`；localhost 解析正常。
- P1：直接清理、`check_code.py` 前置清理、真实 `run_arm` manifest 三条路径均通过；真实 manifest 记录 `existed:true`、`tracked:true`、`action:quarantined_restored`，事后 `git status` 干净。
- P3：固定后命令的 print-only 无 `--settings`；实际运行 Edit 成功，diff 为 `old`→`new`。
- P2：未做，原因见 `P2_NOTE.md`。

## 文件

```text
HARNESS_FIX_20261204/
├── README.md
├── RECEIPT.md
├── P0_NETWORK_BLOCK.md
├── P1_BOOTSTRAP_CLEANUP.md
├── P3_EDIT_PERMISSION.md
├── P2_NOTE.md
├── HARNESS_DIFF.patch
├── MANIFEST_SHA256.txt
├── harness/
│   ├── sitecustomize.py
│   ├── run_arm.py
│   ├── check_code.py
│   ├── network_selftest.py
│   └── p1_cleanup_selftest.py
└── evidence/
    ├── P0_NETWORK_SELFTEST.stdout
    ├── P0_LOCALHOST.stdout
    ├── P1_CLEANUP_SELFTEST.stdout
    ├── P1_ACTUAL_MANIFEST/...
    ├── P3_PRINT_ONLY.stdout
    ├── P3_ACTUAL_SMOKE/...
    └── P3_ORIGINAL_DENIAL/...
```
