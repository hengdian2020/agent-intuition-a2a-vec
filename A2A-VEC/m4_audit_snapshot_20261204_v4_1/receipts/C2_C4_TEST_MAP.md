# C2–C4 v4 新增测试映射（9 条）

> C1 的 24 条测试与映射不变；v4 新增 R-A/R-B 两条具名负例，故总数为 **80** = 47 旧 + 24 C1 + 9 C2–C4。
> Qoder 的“78/78”与“各加一条具名负例”算术冲突；本包未删/合并测试，实际 80/80；详见总回执 §1。

| 项 | 测试 | 断言 |
|---|---|---|
| C2-1 | `test_r2_domain_class_29_still_blocks` | 29 对/域/类仍阻断 |
| C2-2 | `test_r2_domain_class_30_passes` | 恰好 30 对通过域/类子门 |
| C2-3 | `test_domain_class_missing_is_not_imputed` | 缺失 provenance 不进 `UNKNOWN` |
| C2-4 | `test_zero_denominator_returns_none` | None 口径与 policy |
| C2-5 | `test_tampered_pair_sha_detected` | R-A：篡改源对 → `PAIR_SHA256_MISMATCH` |
| C2-6 | `test_mixed_batch_synthetic_blocks` | R-B：30 真实+5 合成、批标志 False 仍阻断 |
| C3-1 | `test_real_router_receipt_is_machine_readable` | 真 router 回执、幂等、DEDUP cap、台账链 |
| C4-1 | `test_baseline_lock_tamper_detected_by_out_of_lock_anchor` | 改锁+改 manifest 仍被锚拦截 |
| C4-2 | `test_baseline_anchor_tamper_rejected` | 改锚后代码钉住哈希不匹配 |
| C4-3 | `test_read_rejects_file_changed_during_read` | 前后 stat 变化 → `FILE_CHANGED_DURING_READ` |
| C4-probe | `evidence/SANDBOX_SHIM_STAT_PROBE.txt` | sha256 `bd71b521f9c6614fe9f627ca692f2f08d44185343f5f213f39d78121e1be952c`；记录 StopIteration 为 WorkBuddy shim 环境性失败，非逻辑失败；历史记录保留 |

> C2-4 是对既有测试的补充断言，不另计新测试；9 条新测试 = C2-1..3（3）+ C2-5..6（2）+ C3-1（1）+ C4-1..3（3）。
>
> R-C 已把 mock `side_effect` 改为 callable（首调 before，序号≥2 全部 after），仅改测试，不触被测代码。

## 运行

```bash
cd <v4>/snapshot
python3 a2a_vec/tests/run_tests.py; echo $?
```
