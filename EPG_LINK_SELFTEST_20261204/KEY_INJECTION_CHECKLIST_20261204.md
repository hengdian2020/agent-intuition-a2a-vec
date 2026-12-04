# EPG v2.2 DEV pilot · key 注入后核对清单

单号：`HE-EPG-LINK-SELFTEST-20261204`  
状态：`LINK_SELFTEST_ONLY`  
真实状态：`BLOCKED_PENDING_EPG_API_KEY`  
日期：2026-12-04

本清单只列**注入 key 之后要核对的项**。当前所有“未验证”均指本轮没有发起真实模型请求，不是对模型能力的判断。

| # | 核对项 | 本轮观察 | 判定 | 证据/备注 |
|---|---|---|---|---|
| 1 | `EPG_API_KEY` 是否注入 | `<unset>`（自检全程未设置） | **待验** | `evidence/seg4_no_network.log` |
| 2 | `EPG_API_BASE` | `<unset>`；`outer_runner` 源码默认 `https://api.scnet.cn/api/llm/v1` | **待验** | 只读源码/环境，不发请求 |
| 3 | `EPG_MODEL` | `<unset>`；走客户端默认模型名 | **待验** | 本轮未请求 `/models` |
| 4 | 端点认证 | 未发起任何请求 | **未验证** | 红线：不得 POST/GET `/models` |
| 5 | 网络连通性 | 未发起真实请求 | **未验证** | 同上 |
| 6 | 真实模型回包 | 未产生 | **未验证** | 段 4 为本地确定性假响应 |
| 7 | `model_observed` 是否为预期模型 | 仅本地假值 `SCNet-Max` | **未验证（真实值）** | `fixture_response.json` 标 `fixture=true` |
| 8 | 48 条 `run_arms --via-runner` 命令面 | 48 条，全部 `--pool dev`；ORDER 48 行 | **已核对** | `evidence/seg1_via48_dryrun.log` |
| 9 | `--checker check_claim.py` 最终生效 | `outer_runner` 内部以 `check_claim.py` 调 `record_run` | **已核对（代码路径）** | `outer_runner.py:826` |
| 10 | `--expect rc0` | `outer_runner` 默认 `rc0`；最终 `record_run` 显式传 `--expect rc0` | **已核对（默认值）** | 命令面未显式打印该参数 |
| 11 | 夹具台账四臂追加 | 11 个 event rows；A/B/C/C@off 均 rc0 | **已核对** | `logs/fixture_ledger.jsonl` |
| 12 | `record_run` 切换 | 4/4 提交成功；重复 task_id 判重未单独注入 | **已核对（切换）/未验（判重）** | `logs/switch_ledger.jsonl` |
| 13 | `RUN.lock` 封板门禁 | 切换提交通过 `meta_gate`；生产锁存在且 mode 444 | **已核对** | `seg2_switch_commit.log` |
| 14 | `derive_metrics` 正常路径 | run1/run2 均 PASS；JSON/MD 两次逐字节一致 | **已核对** | 段 3 |
| 15 | 异常台账不静默 PASS | `lock_mismatch`/`incomplete_meta` 均 `INSUFFICIENT` rc=3 | **已核对** | 段 3 |
| 16 | 本地四臂端到端链路 | 四臂 rc0；`steps=2`、`tokens=321`；指标 PASS | **已核对（夹具）** | 段 4 |
| 17 | `transcript.json` 生成 | 四臂均有，字段与 record_run 同步 | **已核对（夹具）** | 段 4 |
| 18 | `check_instrument phase=end` | 仅做了 `phase=start` | **待实际运行后执行** | 无真实跑臂 |
| 19 | 真实 48 题全跑 | 未执行；只做了 1 题 × 4 臂的本地夹具 | **待 key** | 不能替代真实证据 |
| 20 | holdout / candidate / golden_v22 | 本轮无写命令 | **未触碰** | 新目录隔离 |
| 21 | 生产台账 `logs/skill_events.jsonl` | 4 行；sha `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671`（构建时复核） | **未变** | 只读核对 |
| 22 | 生产锁 `eval/RUN.lock` | sha `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`；mode 444 | **未变** | 只读核对 |

## 注入后建议的最短核对顺序

1. 先只验凭据与模型别名：不跑 48 题，先做 1 次受控的 `/models`/单请求探测（确认端点、认证、模型名）。
2. 用 `run_arms --via-runner --dry-run` 再确认 48 条命令全部 `--pool dev`，且 `RUN.lock` 已封板。
3. 先跑 1 题 × 4 臂（不加 `--i-know` 不会写台账；确认 `transcript.json`、`steps/tokens`、`record_run` rc）。
4. 再跑全 48；跑完补 `check_instrument --write-phase end`，再 `derive_metrics`。
5. 最后复核生产台账行数、生产锁 sha/mode、holdout/candidate/golden 未变。

> 注意：第 2 步的 `run_arms` 默认“仅记账”路径有 `--pool holdout` 元数据缺陷；真实 pilot 必须保持 `--via-runner`，或先修复该路径。
