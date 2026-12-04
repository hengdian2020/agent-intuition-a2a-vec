# 日志—源 sha 声明级绑定表

> **声明级绑定已补，生成级绑定待运行时自证或重生成。**
>
> 六份既有 FINAL.log 末尾的 `[provenance]` 行是**声明级绑定**：事后追加不证明「日志由该版源生成」。本轮另给 `run_arms_selfsha.py` 的运行时自算样例；旧日志未重生成。

旧版（本轮 EPG 红线复算所用版本，钉死不动）：`run_arms.py` sha256 `b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992`
源文件（仓内）：`/Users/apple/.sclaw/workspace/agent_sop/eval/validators/run_arms.py`
源文件（收口件副本）：`epg_redline/run_arms.py`（同 sha）

## 源文件

| 文件 | 角色 | sha256 |
|---|---|---|
| `epg_redline/run_arms.py` | 旧版；本轮 EPG 红线复算版本（钉死） | `b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992` |
| `epg_redline/run_arms_selfsha.py` | 新版；带运行时自算 sha 自证，供后续版本 | `e42639ca0ed1e18f0b9da0ea9bd81a70d74441b74669c7c579b56b5ce7f01d4e` |

新版实际运行（`SELF_SHA_RUNTIME.log`）首行：

```text
[provenance] run_arms_selfsha.py sha256 = e42639ca0ed1e18f0b9da0ea9bd81a70d74441b74669c7c579b56b5ce7f01d4e  (self-reported at runtime; path=/Users/apple/.sclaw/workspace/agent_sop/eval/validators/run_arms_selfsha.py)
```

自算值与文件实算一致：`SELF_SHA_VERIFY.log` 显示 `actual_sha == reported_sha`、`MATCH=YES`、`target_ledger=ABSENT`。旧版 `run_arms.py` 未被改动。

## MANIFEST 32→35 增量记录（3 条新增）

- 32 条目基线：`CLOSEOUT_MANIFEST.sha256` sha `670a2707e5659ccda19b5a857d399f361b12c4304dd3bde985eb0da622ae16f4`。
- 当前 35 条目：新增下列 3 个路径；其余 32 条为既有件（本轮只改其内容 sha，不改变条目集合）。

| 新增路径 | sha256 | 作用 |
|---|---|---|
| `epg_redline/run_arms_selfsha.py` | `e42639ca0ed1e18f0b9da0ea9bd81a70d74441b74669c7c579b56b5ce7f01d4e` | 带运行时自算 sha 的新版 `run_arms`；不替换旧版 b27 |
| `epg_redline/SELF_SHA_RUNTIME.log` | `4ffaa6cdfaec7013a91f4ba19f016fec90e6af7dec00271246ba00ec865b7b87` | 新版实际运行 stdout；含实名、自算值、路径 |
| `epg_redline/SELF_SHA_VERIFY.log` | `849b7f98e629189d08692003e6a9cc28767b2c6fae18afaa6b9e376c0561fcc9` | 自算值与文件实算对照；`MATCH=YES` |

## 日志对照

| 日志 | 日志 sha256（追加 provenance 后） | 源 sha256 | 源路径 | 生成/用途 |
|---|---|---|---|---|
| `epg_redline/POOLFIX48_FINAL.log` | `23d5dfa4d9b3d542e0d0c49ff2aa7a76393167af32ef014243d88a8e0ab3a6ae` | `b27c633f…6992` | `eval/validators/run_arms.py` | b27 下 48 条 dev 命令生成 |
| `epg_redline/POOLFIX_HOLDOUT_FINAL.log` | `2a875e21822e619125677a84a42eedacf5bc0f6839b206a2f9366cd0c1d142a1` | `b27c633f…6992` | `eval/validators/run_arms.py` | b27 下显式 holdout 对照 |
| `epg_redline/MUTATION_PROBE_FINAL.log` | `6fc7c65bba14e881e1a454dc3c0b6ec459b411e3959fa8f47a4343a70d8fe799` | `b27c633f…6992`（基源） | `eval/validators/run_arms.py` | 基源 b27；探针副本 sha `85991e892e3cf172ba973cb0efe57a95849ab0871cb5f86e27397213e1475463` |
| `epg_redline/FAIL_CLOSED_DEFAULT.log` | `a0d2dbde50182f0583fc4d7aa9e9555db99e6e1eded191e9bb8534b35316f811` | `b27c633f…6992` | `eval/validators/run_arms.py` | b27 下默认路径 fail-closed |
| `epg_redline/FULL_TESTS_FINAL.log` | `940e39a3105d45a05aa9f5ce67d958a342658748e20d65e59ce727a8bb5323ad` | `b27c633f…6992` | `eval/validators/run_arms.py`（测试运行时工作树） | 322/322 全量测试 |
| `epg_redline/EXECUTION_EVIDENCE.log` | `b2ab16ea3adf4200f63ff565259f7651615fdf9fe2bab5fa908d43a74ef56427` | `b27c633f…6992`（工作树） | `eval/validators/run_arms.py` | **shell 证据扫描**；provenance 行绑定生成时工作树源，不表示由 `run_arms.py` 调用产生 |

说明：
- 每个 FINAL.log 末尾均追加了一行，既有输出行未改写：
  ```text
  [provenance] 本日志由 run_arms.py sha256 = b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992 生成
  ```
- `EXECUTION_EVIDENCE.log` 是历史证据扫描件；它的 provenance 行只声明“生成时工作树源为 b27”，不冒充 `run_arms` 调用产物。
- 追加前后差异：`epg_redline/PROVENANCE_APPEND.log`；Qoder 同款 grep 结果：`epg_redline/SOURCE_SHA_BINDING_CHECK.log`。
- `run_arms.py` 源文件仍为 b27；本轮未改其行为逻辑。

## 追加前后 sha（同一日志）

| 日志 | 追加前 | 追加后 |
|---|---|---|
| `POOLFIX48_FINAL.log` | `56f5e6a4fc1ed1a15935291dff9583f29e491bb80503482dbfbc451a925e28d7` | `23d5dfa4d9b3d542e0d0c49ff2aa7a76393167af32ef014243d88a8e0ab3a6ae` |
| `POOLFIX_HOLDOUT_FINAL.log` | `95d9b7a9ae055bed611beb84ddc628ada0fe4407e57e1f5b3fb6136fe7abcbd5` | `2a875e21822e619125677a84a42eedacf5bc0f6839b206a2f9366cd0c1d142a1` |
| `MUTATION_PROBE_FINAL.log` | `fd5995159e611552f2684c6d8d742a55caa7137cd7ecabb38f4c2af0873d40ff` | `6fc7c65bba14e881e1a454dc3c0b6ec459b411e3959fa8f47a4343a70d8fe799` |
| `FAIL_CLOSED_DEFAULT.log` | `6079e9ce995b25b4dc2f0b0891bb9feda39ef5a5d2f781b09bc86b0cfe973904` | `a0d2dbde50182f0583fc4d7aa9e9555db99e6e1eded191e9bb8534b35316f811` |
| `FULL_TESTS_FINAL.log` | `6c929fbd5ad7ed2ed5efbb481da5a62c2f06bbd1f9b03e938451870c72ba9d3c` | `940e39a3105d45a05aa9f5ce67d958a342658748e20d65e59ce727a8bb5323ad` |
| `EXECUTION_EVIDENCE.log` | `aaff693df717f30d23eae06dfebed1754489bf3399d557a1d5449fa53ce9664e` | `b2ab16ea3adf4200f63ff565259f7651615fdf9fe2bab5fa908d43a74ef56427` |
