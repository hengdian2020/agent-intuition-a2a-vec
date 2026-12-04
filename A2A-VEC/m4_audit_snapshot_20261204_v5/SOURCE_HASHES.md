# v5 关键文件 sha256（脚本实算，无手填）

| 文件 | sha256 | 说明 |
|---|---|---|
| `snapshot/a2a_vec/m3/record_loader.py` | `a4a795c0ae1f2e101d4a8bb1be48a18a70c14ae2280fc8e3aa1c4ff167204f34` | HG-4 加载路径 |
| `snapshot/a2a_vec/tests/test_m4_hg4.py` | `16b2683ec6daea2672e7aa0c17a785c68216baf7a8395942edd180664a3df708` | HG-4 具名负例（4 条） |
| `snapshot/a2a_vec/tests/run_tests.py` | `7423c15263f434b26a6d0e112a94d93232bb9cb06a18f3d1a1dcd7a132c20b28` | 注册 TestM4Hg4Loader |
| `snapshot/a2a_vec/m3/__init__.py` | `5189477c715106d89b7a3e941b79d5d1096fc9a937ed18f1b88bb011972f6da7` | 导出 loader 符号 |
| `snapshot/a2a_vec/tests/test_m3.py` | `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e` | 未改动 |
| `snapshot/a2a_vec/m3/metrics.py` | `04713e2d1c5199f7350b6091be122cd7e8a7ebf7025eb56af011bab287c2dd39` | 未改动 |
| `snapshot/a2a_vec/m3/pair_provenance.py` | `26fdf1b0bd4440bbd1ebc4181b8cbca9e68bbb340928bd0e9184987ae8305a96` | 未改动 |
| `records/EVAL_RECORDS.jsonl` | `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104` | 未改动，80 条 |
| `records/PAIRS_FIXTURE_80.jsonl` | `4c0c837ab1bc3660b8a0fb8059a3f9b072e5e56d44e966db59a545b7c6599359` | 审计专用，未改动 |
| `receipts/C2_C3_C4_V4_RECEIPT.md` | `1f0274ae11032ebc1a71f4b06bd1594ed6cbcef0a855ffd8e0c842dba5d5e36e` | v4 原回执，未改动 |
| `evidence/M4_HG4_TESTS_84.log` | `0c459e523b3e8a6ef6a52d1aff471a23a4e0d4737b75d89a34de7f6cd6e57c29` | v5 84/84 stdout |
| `evidence/M4_BASELINE_80_ONCE.log` | `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365` | v4.1 80/80 stdout |
| `evidence/HG4_DOUBLE_MUTATION.log` | `6b10aa3faa83734420cdfd319acce9de8ba189bc6ba0d029b4759a64134d6836` | HG-4 双变异两轮 stdout |
| `evidence/PAIR_SHA_RECON.py` | `98c8a23480cc03be55efeb685ba7a6924781b68c7c44d01e6c66d6b6435ca167` | HG-5 通用对账脚本 |
| `evidence/PAIR_SHA_RECALC_80.py` | `0be04f761bff7a7790fc9eaeb870571cb86e43fd1ff6ce8d8314926aedf81802` | HG-5 80 行兼容入口 |
| `evidence/HG5_SELFTEST.log` | `6aabd38767c6fb50130b0e4541a8d8cd2a82bb4557741bc3ceaf861a17568be3` | HG-5 自检与失败分支 |
| `evidence/HG5_WRAPPER_80.log` | `46f7669106525c61ec77e23252feda41d683987f09aa98504c34cb16de29bcad` | HG-5 80/80 入口自检 |
| `receipts/HG5_PAIR_RECON_USAGE.md` | `124b8f2f8db8ec38d35a92b5d289e95b5a5378d1344a1960ff88174b372abdb2` | HG-5 用法 |
| `receipts/HG2_C1_RECONCILIATION.md` | `8d361074181f68bafecd13ae97e963afe72a1e2876e3dd0f4ea7082c55e91297` | HG-2 归集 |
| `receipts/M4_TASK_CARD_CARRIER_AGNOSTIC.md` | `37306853ee32ff7c0ea6b206980d31ee5d2664ef5945be419fce41fa00429183` | M4 任务卡（载体无关） |
| `GAPS.md` | `4ab2f330b2e5add2f1b64ef69e86dbdf4d02e828f9e78e824d8b31156d4e2c30` | v5 状态表 |
| `README.md` | `8a3b12289ef54cf91fa68364b539072e76266237c80c5c402dff69910d9f68a6` | v5 说明 |
| `RUN_RECORD.md` | `d6372e315b1e137be42d109988a0ec818be209cb396abaa1f69c6dff7ed1b092` | v5 运行记录 |

本文件自身与 `MANIFEST.sha256`、`SNAPSHOT.sha256` 不登记自身；由 MANIFEST 统一登记。
