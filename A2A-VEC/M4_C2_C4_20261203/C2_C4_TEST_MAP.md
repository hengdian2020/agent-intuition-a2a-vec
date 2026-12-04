# C2–C4 新增测试映射（7 条）

> 原有 C1 的 24 条测试与映射不变；本表只覆盖 C2–C4 新增断言。总测试数 78 = 47 旧 + 24 C1 + 7 新增。

| 项 | 测试 | 断言 |
|---|---|---|
| C2-1 | `test_r2_domain_class_29_still_blocks` | 29 对/域/类仍阻断，两个 `INSUFFICIENT_*_SAMPLES` |
| C2-2 | `test_r2_domain_class_30_passes` | 恰好 30 对通过域/类子门 |
| C2-3 | `test_domain_class_missing_is_not_imputed` | 缺失 provenance 不进 `UNKNOWN`，显式阻断 |
| C2-4 | `test_zero_denominator_returns_none` | `zero_denominator` + policy 明示 |
| C3-1 | `test_real_router_receipt_is_machine_readable` | 真 router 回执、内部 sha、幂等、DEDUP cap、台账链 |
| C4-1 | `test_baseline_lock_tamper_detected_by_out_of_lock_anchor` | 改锁+改 manifest 仍被锚拦截 |
| C4-2 | `test_baseline_anchor_tamper_rejected` | 改锚后代码钉住哈希不匹配 |
| C4-3 | `test_read_rejects_file_changed_during_read` | 前后 stat 变化 → `FILE_CHANGED_DURING_READ` |

> C2-4 是既有测试的补充断言；其余 7 条是新测试类/方法。C4 的 `test_real_dependencies_verify` 也增加了 anchor 断言，但计数仍按原测试项。

## 运行

```bash
cd "/Users/apple/Desktop/Agent直觉培养"
python3 a2a_vec/tests/run_tests.py; echo $?
```

`M4_C2_C4_RESULT.log` sha256 `52b0a171990971204863dfc0c29d3edfaaf3b07ffa32df635a233e576058834c`；`TEST_EXIT_CODE` sha256 `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`。
