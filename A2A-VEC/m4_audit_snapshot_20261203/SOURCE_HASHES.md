# 关键源文件实算哈希（快照副本）

> 由脚本对快照副本实算；不引用回执手填值。

| 文件 | SHA-256 |
|---|---|
| `snapshot/a2a_vec/m3/metrics.py` | `cb81d06806a04f8e758c603a336fc62dba0f202bb1f24c82d789d2c0a1f3ad0c` |
| `snapshot/a2a_vec/m3/__init__.py` | `c44e804b0016a1d1278b39f07f6be44c581f714bad710760a84d516267441220` |
| `snapshot/a2a_vec/m3/shadow_audit.py` | `456e0e995c3cb331ad5fcd98aa6240e6fc5ef746d1ec9e9026f6f2195e2ce4eb` |
| `snapshot/a2a_vec/m3/integrity.py` | `67fe94d3c997a9629a610c94d38773ae5e9bd62929886d18876aeeb0a4504a2b` |
| `snapshot/a2a_vec/m3/M3_TASK_CARD.md` | `415c8aec68f3025c0a7c6c35be5a743cffe10445472570ee6c485d6eb1a041cf` |
| `snapshot/a2a_vec/tests/test_m3.py` | `8bf1ec0b3dbd358070fc8fab50341cf5a0e38a2baed068e159ce7c87f173059c` |
| `snapshot/a2a_vec/m3/integrity_manifest.json` | `f2c3ebea101e59ddad1bf5a677e58cea6148cd13e625d12d1b11c3cc4fa3c655` |
| `snapshot/a2a_vec/BASELINE.lock` | `5c4d668f913586e36d23e9c455cea52689714b3f754f32c0bfcaf3611d551ee1` |
| `snapshot/a2a_vec_v1_0_2_final.md` | `68094285a1e5071955e4acff5884774e165a9a1cd6743a70b263bc4642797f76` |
| `snapshot/a2a_vec/M3_RESULT.log` | `61c8fa9758342b7cf01d6addc7d3508b3b7bd1aa4ea131e753ed2af33b5ffe12` |

## 与 M3 封板回执的差异

- `metrics.py` 取实算 `cb81d068...ad0c`；回执原表 `c44e804b...` 已由 ERR-20261203-001 更正。
- `__init__.py` 实算 `c44e804b...1220`，即回执原表错位串的真实归属。
- 其余四件与回执一致。

