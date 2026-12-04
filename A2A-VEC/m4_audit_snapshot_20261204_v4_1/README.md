# A2A-VEC v4 复审快照

v4 是 v3 NO_PASS 的一次性整改包；C2 的关闭权仍在 Qoder v4 复审，不自宣 M4 门禁通过。

## 结构

- `snapshot/a2a_vec/`：完整源码（含 `m3/pair_provenance.py`、metrics/R-A/R-B、router_receipt、integrity + anchor）
- `snapshot/a2a_vec_v1_0_2_final.md`：基线规范
- `c1/`：C1 历史证据（24/24、N1–N17、71/71、两次前置失败诊断）
- `records/EVAL_RECORDS.jsonl`：80 条带 `pair_sha256` 的结构夹具（**不是 M4 结果数据**）
- `records/RECORDS_MANIFEST.json`：条数、文件 sha、规范化规则
- `evidence/M4_RESULT.log` + `TEST_EXIT_CODE`：canonical 80/80
- `evidence/C2_V4_TRACE.json`：pair 篡改、29/30、混批 synthetic
- `evidence/C3_ROUTER_RECEIPT.json`：v3 C3 真 router 回执（v4 未改）
- `evidence/C4_INTEGRITY_TRACE.json`：v3 C4 trace（v4 未改）
- `evidence/SANDBOX_SHIM_STAT_PROBE.txt`：R-C 环境性失败历史
- `receipts/`：v4 总回执、测试映射、Qoder 复审请求、GAPS

## 入口

```bash
cd <v4>/snapshot
python3 a2a_vec/tests/run_tests.py
```

## 关键 sha

- `M4_RESULT.log`: `78a4689d5b7e3935394fdcab677a1e89f47fce761cb4a4ea06a2cd8c62427ddf`
- `TEST_EXIT_CODE`: `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`
- `records/EVAL_RECORDS.jsonl`: `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104`
- `C2_V4_TRACE.json`: `308c97419c0e183a60ef76c15659adefcc9ab81b831b379e212b48861c884690`
- `C3_ROUTER_RECEIPT.json`: `7d9f4f3984ca69c6620ac85c3331877fab0ee39aa9dc3892856cfd4ceef3af34`
- `C4_INTEGRITY_TRACE.json`: `72815b993e05fcbee1769c8f4399e30a37163ba458c5cc69ee4061b98159a396`
