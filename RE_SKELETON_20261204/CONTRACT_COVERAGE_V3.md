# 契约 → 覆盖题号映射（2.2）

> 每行一个“契约 × 题 × 载体”。同一契约的载体不得同名；本表由 `scripts/build_step1.py` 生成。

| 契约 | 卡 | 覆盖题 | 题 | 表名 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|:--|:--|
| `RC-01` | `PC-01R` | Q01, Q03, Q07 | Q01 | `svc_core.retry_register` | `attempt_ordinal`, `stamp_value`, `last_stamp` | limit=3; stamp=2*(attempt_ordinal+1)+1; last=2*3-1 | `RetryCeiling_3117`; `RetryOrder_3118`; `RetryStamp_3119` |
| `RC-01` | `PC-01R` | Q01, Q03, Q07 | Q03 | `svc_batch.replay_guard` | `try_serial`, `ticket_stamp`, `terminal_stamp` | limit=2; stamp=2*(try_serial+1)+1; last=2*2-1 | `SerialCeiling_4802`; `SerialOrder_4803`; `SerialStamp_4804` |
| `RC-01` | `PC-01R` | Q01, Q03, Q07 | Q07 | `svc_edge.admission_counter` | `hop_ordinal`, `claim_stamp`, `last_hop_stamp` | limit=5; stamp=2*(hop_ordinal+1)+1; last=2*5-1 | `HopCeiling_5934`; `HopOrder_5935`; `HopStamp_5936` |
| `RC-02` | `PC-02R` | Q02, Q05, Q08 | Q02 | `svc_edge.packet_manifest` | `wire_major`, `wire_minor`, `built_major`, `built_minor`, `packet_phase`, `packet_slot`, `packet_try` | K=13; M=7; T=2; S=3; slot=(major*K+minor)%M; expected=(try*S)%M | `PacketMajor_6207`; `PacketMinor_6208`; `PacketZero_6209`; `PacketDrift_6210`; `PacketAxis_6211` |
| `RC-02` | `PC-02R` | Q02, Q05, Q08 | Q05 | `svc_batch.bundle_manifest` | `bundle_major`, `bundle_minor`, `artifact_major`, `artifact_minor`, `bundle_phase`, `bundle_slot`, `bundle_try` | K=17; M=9; T=2; S=5; slot=(major*K+minor)%M; expected=(try*S)%M | `BundleMajor_7041`; `BundleMinor_7042`; `BundleZero_7043`; `BundleDrift_7044`; `BundleAxis_7045` |
| `RC-02` | `PC-02R` | Q02, Q05, Q08 | Q08 | `svc_batch.schema_manifest` | `schema_major`, `schema_minor`, `payload_major`, `payload_minor`, `schema_phase`, `schema_slot`, `schema_try` | K=11; M=5; T=3; S=7; slot=(major*K+minor)%M; expected=(try*S)%M | `SchemaMajor_8123`; `SchemaMinor_8124`; `SchemaZero_8125`; `SchemaDrift_8126`; `SchemaAxis_8127` |
| `RC-03` | `PC-03R` | Q04, Q06, Q07 | Q04 | `svc_batch.custody_slip` | `freeze_code`, `proof_ref`, `hold_slot`, `hold_mark`, `job_state` | limit=2; slot=2*(limit-prior_count)-1; mark=0 on quota | `CustodyQuota_2419`; `CustodyOrder_2420`; `CustodyProof_2421` |
| `RC-03` | `PC-03R` | Q04, Q06, Q07 | Q06 | `svc_core.halt_docket` | `stop_code`, `trace_ref`, `pause_slot`, `halt_mark`, `run_state` | limit=4; slot=2*(limit-prior_count)-1; mark=0 on quota | `HaltQuota_3512`; `HaltOrder_3513`; `HaltProof_3514` |
| `RC-03` | `PC-03R` | Q04, Q06, Q07 | Q07 | `svc_edge.entry_docket` | `block_code`, `evidence_ref`, `admit_slot`, `entry_mark`, `edge_state` | limit=3; slot=2*(limit-prior_count)-1; mark=0 on quota | `EntryQuota_4621`; `EntryOrder_4622`; `EntryProof_4623` |

## 自检结论

- R-a：`RC-01` 3 题、`RC-02` 3 题、`RC-03` 3 题。
- R-c：每个契约 3 个载体的表名、字段集、错误码集均不同；去数字后的名称签名也不同。
- 覆盖：Q01–Q08 全 8 题；Q07 承载 2 条，其余 7 题各 1 条。
- 每条载体至少 3 个专有成分（表名 + 字段 + 错误码）。

机器可读结果见 `CONTRACT_SELFCHECK.json`；stdout 见 `evidence/STEP1_CHECK.stdout`。
