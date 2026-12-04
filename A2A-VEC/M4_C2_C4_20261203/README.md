# M4 C2–C4 证据包

本目录是 A2A-VEC M3 C2/C3/C4 的实物证据；源码仍在仓库 `a2a_vec/`，本包不含生产代码副本，避免双源。

| 文件 | 作用 |
|---|---|
| `C2_C3_C4_RECEIPT.md` | 总回执与边界 |
| `C2_THRESHOLD_TRACE.json` | 29/30 对边界与 None 口径的机读 trace |
| `C3_ROUTER_RECEIPT.json` | 真实 router + ShadowAuditor 的冲突/幂等/DEDUP 回执 |
| `C4_INTEGRITY_TRACE.json` | 实仓 manifest + 锁外锚的机读校验结果 |
| `C2_C4_TEST_MAP.md` | 新增 7 条测试映射 |
| `M4_C2_C4_RESULT.log` / `TEST_EXIT_CODE` | canonical 78/78 运行与独立退出码 |
| `GAPS.md` | 未闭合项，防误报 |

## canonical

```bash
cd "/Users/apple/Desktop/Agent直觉培养"
python3 a2a_vec/tests/run_tests.py
```

## 哈希

- `C2_THRESHOLD_TRACE.json`: `54b204822017a0d8df2df48445b8ba6298b31fc131d79abf23031cdee9e05467`
- `C3_ROUTER_RECEIPT.json`: `254524eda1aab9cdbcdc4d6b4b4b5f844b3e2ae358265fc6991bf3db23d13f94`
- `C4_INTEGRITY_TRACE.json`: `8d3f5ac3616bce12ee2b0ba405fa26ea932b1b8dc70ef08c858ffe38cf31aa61`
- `M4_C2_C4_RESULT.log`: `52b0a171990971204863dfc0c29d3edfaaf3b07ffa32df635a233e576058834c`
- `TEST_EXIT_CODE`: `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`
