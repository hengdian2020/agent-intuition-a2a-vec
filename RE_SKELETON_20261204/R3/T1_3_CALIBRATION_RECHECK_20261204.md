# T1-3 档位修正复核（设备侧）

- 依据：何工 `HE-S1-3P-20261204`（2026-12-04 21:18 书面签批）
- 复核对象：`harness/run_r3.py`（审计方已直接改动）
- 代码 sha256：`08da1e079687a4fafac033de8814a65c87aae0b0407e9ff3e6679a00b8a5fa1b`
- 复核方式：静态读取 + `py_compile` + 参数分支假执行（`subprocess.run` 打桩，不调用 codebuddy / 不发起模型调用）
- 结论：三档实际值正确；非 Q07 使用长尾档 fail-closed；默认档未被改动。

## 1. 代码实际值

| 档位 | 实际赋值 | 位置 |
|:--|:--|:--|
| 默认（无 `--calibration`） | `--timeout 300` / `--max-turns 32` | `run_r3.py:91-92` |
| `--calibration main` | `320 / 24` | `run_r3.py:97` |
| `--calibration q07-long-tail`（`case=Q07`） | `900 / 80` | `run_r3.py:109` |
| `--calibration q07-long-tail`（`case!=Q07`） | `rc=2`，不进入 runner | `run_r3.py:105-108` |

`python3 -m py_compile harness/run_r3.py` → **OK**。

## 2. 参数分支实测（打桩）

| 调用 | 观察到的子进程参数 | rc | 判定 |
|:--|:--|--:|:--|
| 默认，`Q01` | `300` / `32` | 0 | 默认未被改动 |
| `--calibration main`，`Q01` | `320` / `24` | 0 | 与签批一致 |
| `--calibration q07-long-tail`，`Q07` | `900` / `80` | 0 | 与签批一致 |
| `--calibration q07-long-tail`，`Q01` | 无子进程 | **2** | fail-closed |

拒绝输出原文：

```text
[run_r3] 拒绝执行：--calibration q07-long-tail 仅限 Q07 单题，收到 'Q01'
```

## 3. 边界与未做项

- 本节只复核**代码路径与阈值**，**不是**一次真实 Q07 长尾跑批；不宣称 80 轮下模型必然正确。
- `CAL_Q07_RUN` 是历史实测探针，实际以 200 轮执行并 CUTOFF（902.742s，`SyntaxError`）；该历史事实保留在 `evidence/T1_3_CALIBRATION.json::probe`。
- 旧草案 200 轮已标记为 superseded；批准值为 `long_tail_exception.max_turns=80`。
- 未启动正式 A/B/C 跑批；本轮无 SCNet-Max 调用，未触碰配额。
- 未修改 M1–M3 的 71 条测试、冻结件、`eval/RUN.lock`。

## 4. 同步更正

- `evidence/T1_3_CALIBRATION.json`：新增 `approved_profiles`，`long_tail_exception` 改为 `900/80`，旧 200 轮保留为 `historical_draft`。
- `S1_RECEIPT_20261204.md`：追加「补记」，标明第 141/151 行的 200 轮为签批前草案；旧记录不删除。
- 本文不覆盖 `S1_RECEIPT` 的原始探针数据。
