# M3 N1–N17 负例映射（快照补充件）

> 任务卡原件已有 N1–N17；封板回执只写 N1–N14。本件统一到 N1–N17。
> 只读映射，不修改任务卡或回执。

| 编号 | 负例 | 测试 |
|---|---|---|
| N1 | explore 来自 FROZEN 包 | `test_refuses_explore_from_ineligible_packet` |
| N2 | explore 来自 SUSPENDED 包 | `test_refuses_explore_from_ineligible_packet` |
| N3 | explore 来自过期包 | `test_refuses_explore_from_ineligible_packet` |
| N4 | explore 来自 state_eff=1 包 | `test_refuses_explore_from_ineligible_packet` |
| N5 | explore conf_eff=0.10 | `test_refuses_explore_from_ineligible_packet` |
| N6 | explore 缺包溯源 | `test_refuses_explore_from_ineligible_packet` |
| N7 | 合成数据 | `test_r2_synthetic_forces_ineligible` |
| N8 | 每层仅 5 条 | `test_r2_insufficient_samples` |
| N9 | 非严格模式混入脏 explore | `test_non_strict_marks_contamination` |
| N10 | 冻结/挂起/未验证/过期包抽样 | `test_frozen_unverified_expired_never_sampled` |
| N11 | 未抽中却提交复核 | `test_review_requires_sampled_request` |
| N12 | 冲突重放 | `test_conflict_replay_is_idempotent` |
| N13 | 篡改 calibration.json 副本 | `test_tampered_calibration_copy_rejected` |
| N14 | 缺失依赖文件 | `test_missing_dependency_fail_closed` |
| N15 | 空完整性清单 | `test_empty_manifest_refused` |
| N16 | BASELINE.lock 内 spec 哈希不符 | `test_baseline_registered_spec_tamper_rejected` |
| N17 | 清单未登记 BASELINE.lock | `test_manifest_must_declare_baseline` |

## 计数

- N 编号：17/17 有测试指向
- 回执缺口：回执只列 N1–N14；N15–N17 在任务卡存在、在测试存在，本件补齐引用



## v2 执行补充（2026-12-03）

N1–N17 均有测试指向；v2 canonical 运行 71/71 OK、rc=0。
