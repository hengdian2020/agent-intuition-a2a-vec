# M3 71/71 封板运行记录（唯一 canonical）

> 性质：只读快照；不重新执行测试，只指认既有日志。
> 本件解决“0.060s vs 0.123s 两次运行未单一指认”的 C1 子项：以 `snapshot/a2a_vec/M3_RESULT.log` 为唯一 canonical。

## 1. 唯一 canonical

| 字段 | 值 |
|---|---|
| run_id | `M3-CANONICAL-20261203-M3_RESULT` |
| evidence_file | `snapshot/a2a_vec/M3_RESULT.log` |
| evidence_sha256 | `61c8fa9758342b7cf01d6addc7d3508b3b7bd1aa4ea131e753ed2af33b5ffe12` |
| file_mtime | `2026-12-02T23:27:03` |
| command | `cd "/Users/apple/Desktop/Agent直觉培养" && python3 a2a_vec/tests/run_tests.py` |
| cwd | `/Users/apple/Desktop/Agent直觉培养` |
| tests | 71 |
| ok | 71 |
| failures | 0 |
| elapsed_from_log | `0.123s` |
| terminal | `OK` |
| exit_code_source | 日志末行 `OK`；无独立 rc 文件（不伪造 rc） |
| coverage | 旧 47 + M3 新增 24 |

## 2. 非 canonical 记录

| 来源 | 值 | 处置 |
|---|---|---|
| `A2A-VEC/M3封板回执_20261203.md` §2 | `0.060s` | 保留为历史声明；**不作为 canonical** |
| `snapshot/a2a_vec/M3_RESULT.log` | `0.123s` | 本件唯一 canonical |

## 3. 残余形式缺口

- 没有机器可读的 `exit_code` 文件；只能以日志 `OK` 为终态证据。
- 没有记录 Python/OS/Lean 版本到该日志；环境另见 `ENVIRONMENT.txt`。
- 不声称“本次快照重新跑过”；本件只是既有运行的证据指认。
