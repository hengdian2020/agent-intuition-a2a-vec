# A2A-VEC M4 C1 复审快照 v2

本快照只读冻结 A2A-VEC 完整源码与 C1 证据；不触碰 `agent_sop/eval/`、`RUN.lock`、`math_exp/`。

## 结构

- `snapshot/a2a_vec/`：完整源码（31 个文件，排除缓存/旧运行日志）
- `snapshot/a2a_vec_v1_0_2_final.md`：基线规范
- `evidence/M3_RESULT.log`：canonical 71 测试日志
- `evidence/TEST_EXIT_CODE`：独立退出码文件（内容 `0`）
- `TEST_MAP.md` / `N_MAP.md`：24/24 与 N1–N17 映射
- `ERR-20261203-004.md` / `M3_RECEIPT_v2_20261203.md`：勘误与 v2 回执
- `diagnostics/`：两次前置条件失败记录（非 canonical）
- `MANIFEST.sha256` / `SNAPSHOT.sha256`：脚本实算清单

## 复跑

```bash
cd <snapshot>/snapshot
python3 a2a_vec/tests/run_tests.py; echo $? > /tmp/test_exit_code
```

必须先进入 `snapshot/` 再执行；若在 `a2a_vec/` 内执行，测试夹具的相对校准路径会失败。
