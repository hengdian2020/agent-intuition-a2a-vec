# EPG 附加任务 E · append-only 更正回执

| 字段 | 值 |
|---|---|
| 性质 | **append-only 新件**；不替换、不改写 `EPG_LINK_SELFTEST_RECEIPT_20261204.md` |
| 被更正文件 | `EPG_LINK_SELFTEST_RECEIPT_20261204.md` §6.1 第 1 条 |
| 任务 | 修复 `run_arms` 默认仅记账路径的 holdout 误投；在任何 key 注入前完成 |
| 状态 | `LINK_SELFTEST_ONLY` |
| 真实状态 | `BLOCKED_PENDING_EPG_API_KEY`（本轮全程未设置 `EPG_API_KEY`） |
| 日期 | 2026-12-04 |

## 1. 原句留证（保留不改）

原回执 §6.1 第 1 条原文：

> **默认仅记账路径的 pool 元数据偏差**：`run_arms` 不带 `--via-runner` 时，`build_command` 未收到 `pool_kind`，48 条命令落成 `--pool holdout`；`--via-runner` 路径落成 `--pool dev`。影响夹具/仅记账路径，实际 pilot 的 `--via-runner` 路径不受影响，但应修复后再用默认路径。

该句保留在原文件中原位；本件只追加更正，不覆盖、不删除原句。

## 2. 更正句（自本件起采用）

> **除 `EPG_API_KEY` 外，全部链路段已实证不阻断；holdout 误投已修复并有回归用例。**

## 3. 修复内容（真实代码位置）

- `eval/validators/run_arms.py:88-89`：`build_command(..., pool_kind="dev")`，默认落 `dev`。
- `eval/validators/run_arms.py:294-295`：默认仅记账路径调用 `build_command` 时**显式传入** `pool_kind`，不再使用函数默认值兜底。
- `eval/validators/run_arms.py:289-292`：`--via-runner` 路径同样显式传入 `pool_kind`。
- `eval/validators/run_arms.py:214-219`：未给 `--pool-kind` 时按池文件名提示（`golden_dev.md` → `dev`；`golden_holdout.md` → `holdout`），并打印提示；显式 `--pool-kind` 优先。
- 回归用例：`eval/validators/tests/test_run_arms_pool_kind.py`（2 条）。
  - `test_build_command_defaults_to_dev`：不传 `pool_kind` 时 `build_command` 生成 `--pool dev`。
  - `test_run_arms_propagates_explicit_dev_and_holdout`：`--pool-kind dev` 的 4 条均为 `dev`；`--pool-kind holdout` 的 4 条均为 `holdout`。

`run_arms.py` sha256：`24d4127bc33db6f56b8dbd8d84a9f2755c348bfca8ca7e67588264a3d32c3e15`  
`test_run_arms_pool_kind.py` sha256：`f53a9eb08bdf21e58a757ba675751876da76f10062eac22adb3c5302dc441edc`

## 4. 回归证据

### 4.1 48 条默认路径：48/48 `--pool dev`

命令与目录：`R-POOLFIX-20261204`，池 `golden_dev.md`，12 例 × 4 臂。stdout 原文：`evidence/segE_poolfix48.log`（sha256 `1146864ee616d11c8d9b5cefe33a21b5f21c21c8beb01d5cd342d191900c3cc7`）。

逐条断言结果：

```text
$ grep -c -- '--pool dev' evidence/segE_poolfix48.log
48
$ grep -c -- '--pool holdout' evidence/segE_poolfix48.log
0
```

首尾行原文：

```text
[run_arms] round=R-POOLFIX-20261204 pool=golden_dev.md cases=12 arms=4 共 48 条记录
 1. ... record_run.py --round R-POOLFIX-20261204 --case DEV-01 --arm A --pool dev ...
48. ... record_run.py --round R-POOLFIX-20261204 --case DEV-12 --arm C --pool dev ... --condition retrieval_off ...
[run_arms] dry-run 结束：48 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
```

结论（仅就本段）：48/48 = `dev`；`poolfix_ledger.jsonl` 不存在，写入 0 次。

### 4.2 显式 holdout 对照：4/4 `--pool holdout`

池 `golden_holdout.md`，1 例 × 4 臂；stdout 原文：`evidence/segE_poolfix_holdout.log`（sha256 `8d3c67b15d8a5fcf72f0730e3de46f3a090b8858375687f7ff5750611062751e`）。

```text
$ grep -c -- '--pool holdout' evidence/segE_poolfix_holdout.log
4
```

首行原文：

```text
[run_arms] round=R-POOLFIX-H-20261204 pool=golden_holdout.md cases=1 arms=4 共 4 条记录
```

该对照只生成命令（dry-run），`poolfix_h_ledger.jsonl` 不存在，写入 0 次；未消耗 holdout。

### 4.3 全量套件

命令：`cd /Users/apple/.sclaw/workspace/agent_sop/eval/validators && python3 tests/run_tests.py`  
stdout 原文：`evidence/segE_full_tests.log`（sha256 `d740a6f10fe773b606c512d048496d58a306ee0e385eb3c50667bda6770270f9`）

末行原文：

```text
合计 322 条，通过 322，失败 0
rc=0
```

## 5. 未触碰复核

| 对象 | 复核值 |
|---|---|
| 生产台账 `logs/skill_events.jsonl` | 4 行；sha256 `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671` |
| 生产锁 `eval/RUN.lock` | sha256 `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`；mode `444`；size 1583 |
| `EPG_API_KEY` / `EPG_API_BASE` / `EPG_MODEL` | 全部 `<unset>` |
| holdout / candidate / golden_v22 | 本轮无写命令；只读对照 |
| 真实模型请求 | 0 次（未向 `https://api.scnet.cn/api/llm/v1` 发请求） |

## 6. 结论边界

- 本件只证明：默认仅记账路径的 `--pool` 已回到 `dev`，显式 holdout 仍为 `holdout`，全量套件 322 条通过。
- 不证明真实模型链路已通过；`EPG_API_KEY` 仍未注入，真实 48 题、网络/认证、真实回包、真实耗时/Token、`check_instrument phase=end` 仍未执行。
- 真实状态：`BLOCKED_PENDING_EPG_API_KEY`；本件不改变该状态。
