# A2A-VEC M4 C1–C4 复审快照 v3

本快照只读冻结完整 A2A-VEC 源码、C1 历史证据与 C2–C4 新证据；不触碰 `agent_sop/eval/`、`RUN.lock`、`math_exp/`。

## 结构

- `snapshot/a2a_vec/`：完整源码（含 `m3/BASELINE_ANCHOR.json`、`m3/router_receipt.py`）
- `snapshot/a2a_vec_v1_0_2_final.md`：基线规范
- `c1/`：C1 的 24/24 映射、N1–N17、v2 回执与历史 71/71 日志（历史件，不冒充 v3 78/78）
- `receipts/`：C2–C4 总回执、测试映射、状态
- `evidence/M4_RESULT.log`：v3 canonical 78/78 日志
- `evidence/TEST_EXIT_CODE`：独立退出码 `0`
- `evidence/C2_THRESHOLD_TRACE.json`、`C3_ROUTER_RECEIPT.json`、`C4_INTEGRITY_TRACE.json`：机读证据
- `MANIFEST.sha256` / `SNAPSHOT.sha256`：脚本实算

## canonical

```bash
cd <snapshot>/snapshot
python3 a2a_vec/tests/run_tests.py
```

必须先进入 `snapshot/`；测试夹具的校准路径相对 cwd。

## 关键 sha

- `M4_RESULT.log`: `b10d0b72265afd24d05c24f676b988019212163ae07a20976cf475cfb7504f39`
- `TEST_EXIT_CODE`: `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`
- `C2_THRESHOLD_TRACE.json`: `54b204822017a0d8df2df48445b8ba6298b31fc131d79abf23031cdee9e05467`
- `C3_ROUTER_RECEIPT.json`: `7d9f4f3984ca69c6620ac85c3331877fab0ee39aa9dc3892856cfd4ceef3af34`
- `C4_INTEGRITY_TRACE.json`: `72815b993e05fcbee1769c8f4399e30a37163ba458c5cc69ee4061b98159a396`
- `test_m3.py`: `213ec80b2da4154875132e5efa2b33e8431e9e5c2090b57c8faa70e8f29d2344`
- `metrics.py`: `862b4564d26995c73466ae78eac4ef4606f9a9c01a3db6b1f51f5128a12c7487`
- `integrity.py`: `67a20b49f6f958ac24dcb0029ec02c27d619c54e8f732f080e6374e58bde77e2`
- `BASELINE_ANCHOR.json`: `474392115d51cdf0372a7ee211b3a4230b21a47ef693665abf86bab0bb0b9a7c`
