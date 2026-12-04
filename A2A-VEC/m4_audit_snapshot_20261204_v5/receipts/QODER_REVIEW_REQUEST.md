# Qoder v4 复审请求

## 入口
`m4_audit_snapshot_20261203_v4/snapshot/`；命令 `python3 a2a_vec/tests/run_tests.py`。

## 重点
1. R-A：`pair_sha256` 是否确由执行侧计算、metrics 只消费；records 80 条是否每条携带；篡改负例是否真能检出。
2. R-B：synthetic 记录是否在进入任何域/类 `n` 前被剔除；30 真实+5 合成、批标志 False 是否仍阻断。
3. R-C：`C2_C4_TEST_MAP.md` 的 probe 交叉引用是否指向 `evidence/SANDBOX_SHIM_STAT_PROBE.txt` 与 sha；callable side_effect 是否只改 mock。
4. R-D：文档是否把 C4 限定为“数据级锁外成立”，未宣称“锁外锚=仓外锚定”，并写明仓外根=审计方登记快照 sha。
5. 计数：Qoder 写 78/78，但两条新增具名负例使实际为 80/80；是否接受 80，或指定替换/合并哪两条既有测试。

## 不包含
M4 开工、Lean 实验、EPG pilot 结论、B2–B6 启动。
