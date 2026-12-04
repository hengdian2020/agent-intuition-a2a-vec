# EPG v2.2 DEV pilot 回执（R-PILOT-DEV-20261203）

| 字段 | 值 |
|---|---|
| status | **`BLOCKED_CREDENTIAL`**（未发出任何模型请求） |
| failure_code | `EPG_CREDENTIAL_MISSING` |
| provisional | `true`；**无数据，不构成 pilot 结果** |
| graduation | `false`（本轮不毕业、不写 holdout/candidate） |
| pool | `eval/golden_dev.md`（12 题；`--pool-kind dev`） |
| arms | `A / B / C / C@retrieval_off`（4 臂） |
| planned | 12 × 4 = **48** |
| executed / accounted | **0 / 0** |
| model calls | **0**；仅一次凭据前置探针，未发网络请求 |
| prod lock | `eval/RUN.lock`，sha256 `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`，mode `444`（未改） |
| prod ledger | `logs/skill_events.jsonl`，**4 行**，sha256 `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671`（前/后一致） |
| independent ledger | `EPG_DEV_PILOT_20261203/logs/skill_events.jsonl`，**0 行**，sha256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

## 1. 已完成

1. **dry-run**：48 条命令；台账/report 0 写入。第二次 dry-run 在独立 round 目录写了 `ORDER.txt`（48 条），这是计划文件，不是台账。
   - `evidence/dryrun.log` sha `81e7cbedd9824bb8c4e4cd476aa386616d3aeb1a351017569959464338f418ac`
   - `evidence/dryrun2.log` sha `391c2947caced7606a2b7298fc953234c334cbfb14404c16bf6dcdbb9020e650`
   - `ORDER.txt` sha `149ae3aa39c501dfe1aa52d7d12f3d183de23def388418ae3b680e14ae02fb28`
2. **独立工作目录物料**：12 DEV × 4 臂；48 份 `input/summary.csv`（及 `detail.csv`）逐目录复算 `pool_lib.input_sha256` 通过。
   - `evidence/prepare.log` sha `5addaa5058b8f61abfd962007a44335ac44cc7c0330c67126dd6a02c7ca5573b`
   - `evidence/prepare_dev_inputs.py` 只读 DEV fixture、写独立 `runs/`；不碰仓库 `eval/runs`、不碰台账。
3. **INSTRUMENT phase=start**：独立 round 目录写入，5 个 validator 实算 sha + V22 meta manifest。
   - `INSTRUMENT.sha256` sha `6c480c86a79973d3fbef45d2b03283eeb782b8473fb911fb49b8db9c013394b9`
4. **凭据前置探针**：`outer_runner --execute` 在 `settings()` 处以 rc=2 退出，未建 report_dir、未写台账、未发请求。
   - `evidence/credential_probe.log` sha `3b70efb34ce907376d37c2fdf1dec2ce48a8615951f593e4e96f19689f167b93`
   - 原文：`[outer_runner] 缺环境变量 EPG_API_KEY（只从环境变量读，不读文件）`

## 2. 为什么停在这里

`outer_runner.settings()` **只从环境变量读** `EPG_API_KEY` / `EPG_API_BASE` / `EPG_MODEL`；当前 Agent shell 三个变量均未设置，且工具策略禁止读取本机 credential store 代替注入。没有凭据就无法发真实请求；用假 key 只会得到 401，不能算 pilot。

这是**配置/凭据阻塞**，不是权限拒绝：本轮已明确“允许真实模型调用”，但“允许”不等于“凭据存在”。

## 3. 未执行（不得写成已执行）

- `run_arms.py --i-know-this-writes-ledger`：**未跑**。若在无 key 下跑，只会产生 48 条 rc=2，不产生可用数据。
- `derive_metrics.py --mode eval`：**未跑**（独立台账 0 行；空数据不能出指标）。
- `INSTRUMENT phase=end`：**未写**（无真实 run，不伪造收尾）。
- holdout / candidate / V22：**未触碰**。
- 生产 4 行台账：**未写入**（前/后 sha 相同）。

## 4. 恢复条件与命令

由何工/外层在**同一 shell 环境**注入三项（值不落盘、不进对话）：

```bash
export EPG_API_KEY='<from-credential-store>'
export EPG_API_BASE='https://api.scnet.cn/api/llm/v1'
export EPG_MODEL='SCNet-Max'
```

然后从独立目录继续（本轮实际用的是 `golden_dev.md` 绝对路径；仓库没有名为 `dev` 的池文件，`--pool dev` 会解析为不存在的 `eval/dev`）：

```bash
cd /Users/apple/.sclaw/workspace/agent_sop/eval
python3 validators/run_arms.py \
  --round R-PILOT-DEV-20261203 \
  --pool /Users/apple/.sclaw/workspace/agent_sop/eval/golden_dev.md \
  --pool-kind dev \
  --log /Users/apple/Desktop/Agent直觉培养/EPG_DEV_PILOT_20261203/logs/skill_events.jsonl \
  --workdir /Users/apple/Desktop/Agent直觉培养/EPG_DEV_PILOT_20261203/runs \
  --via-runner \
  --i-know-this-writes-ledger
```

跑完再写 `check_instrument.py --round-dir <独立 round> --write-phase end`，然后用**独立台账**跑 `derive_metrics.py --mode eval`；生产 4 行台账继续只读复核。

## 5. 复用锁说明

- 锁 sha `88900732…`、mode `444`，未改；这是本轮唯一条件锁。
- 锁内 `round_id` 仍为 `R-20261127-01`（历史锁没有 pilot round 字段）；本轮 `R-PILOT-DEV-20261203` 只出现在独立输出与独立台账。按既有 v2.2 待办，这是“轮次标签无第三方锚点”的已知边界，不伪称锁已绑定该 round。
