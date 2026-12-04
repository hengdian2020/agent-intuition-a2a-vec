# v2 canonical 运行记录

| 字段 | 值 |
|---|---|
| run_id | `M4-C1-CANONICAL-20261203-v2` |
| cwd | `<snapshot>/snapshot` |
| command | `python3 a2a_vec/tests/run_tests.py` |
| tests | 71 |
| result | `Ran 71 tests in 0.129s` / `OK` |
| exit_code | `0` |
| log_sha256 | `960569b3990e48a699dadbdb1c7ee7d21eb0436b5bee40cadd2c5a9f2f6d274e` |
| exit_file_sha256 | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` |
| note | 必须从 `snapshot/` 执行；测试夹具用相对 cwd 的校准路径 |

诊断失败见 `diagnostics/`，不进入 canonical。
