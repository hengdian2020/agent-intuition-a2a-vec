# EPG v2.2 DEV pilot · 零模型调用链路自检回执

单号：`HE-EPG-LINK-SELFTEST-20261204`  
执行人：SCNet Agent  
日期：2026-12-04  
状态：`LINK_SELFTEST_ONLY`  
真实状态：`BLOCKED_PENDING_EPG_API_KEY`  
工作目录：`/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204`

> 本回执的定位：在不设置 `EPG_API_KEY`、不向 `https://api.scnet.cn/api/llm/v1` 发任何请求、不触碰生产台账/生产锁/holdout/candidate/golden_v22 的前提下，验证“跑臂 → 记账 → 指标”这条链路的本地可走部分。  
> 段 4 的模型回包是**本地确定性假响应**（`fixture=true`），不是模型输出，不能作为模型能力证据。

## 0. 结论摘要（只写已观察到的事实）

| 段 | 已观察到的事实 | 判定 |
|---|---|---|
| 1 · 物料/命令面 | 原 pilot 48 份 `input/` 仍在原位且 48/48 与 `golden_dev.md` 的题面 sha 一致；新目录重建 48 份也 48/48 一致；`--via-runner` dry-run 48 条全部 `--pool dev`，0 次写台账 | **本地可走** |
| 2 · 台账/切换 | 直接 `record_run` 四臂追加 11 个 event rows（A/B/C/C@off，均 rc0）；`run_arms --i-know` 切换 4/4 成功（11 个 event rows） | **本地可走** |
| 3 · 指标复核 | 同一夹具台账两次 `derive_metrics` 均 PASS，JSON/MD 两次逐字节相同；两份异常台账均 `INSUFFICIENT` rc=3 | **本地可走** |
| 4 · 端到端夹具 | 本地假响应驱动 `outer_runner` 四臂全链路 rc0；`record_run` 记录 `steps=2`、`tokens=321`；指标 PASS | **本地可走（夹具）** |
| 生产隔离 | 生产台账仍 4 行、sha `245d48b9c4b6…`；生产锁 sha `889007324f17…`、mode 444 | **未变** |

**结论边界**：本地链路可走，不等于真实模型调用可走。真实 48 题、真实网络/认证、真实回包、真实耗时/Token、`check_instrument phase=end` 仍未执行；需要 `EPG_API_KEY` 注入后才能验证。实测版阻断清单见 §6。

## 1. 段 1 · 物料与命令面（零调用）

### 1.1 原 pilot 的 48 份 input 仍在原位

- 原 pilot 目录：`/Users/apple/Desktop/Agent直觉培养/EPG_DEV_PILOT_20261203`
- `input/` 目录数：48（12 DEV × 4 臂）
- 48/48 输入目录的 `input_sha256` 与 `golden_dev.md` 中对应题面的 expected sha 一致（`bad=0`）。
- 原 `ORDER.txt` 48 行，sha256 `149ae3aa39c501dfe1aa52d7d12f3d183de23def388418ae3b680e14ae02fb28`。
- 原 `INSTRUMENT.sha256` sha256 `6c480c86a79973d3fbef45d2b03283eeb782b8473fb911fb49b8db9c013394b9`。
- 原 `PROMPT.md` sha256 `f7cf61fcf21ad6eaf0c23674eecfe6ea312ff27849061bc20ef33fc20dab2d19`。
- 原 pilot 台账 `logs/skill_events.jsonl`：0 行（未跑真实臂）。

**段 1 · 原 pilot 核对 stdout**（`seg1_original_check.log`，sha256 `88a7f4a6c21624aecaa1bcfd30eafe403f20aa25d5859652baeafd16f5a9e540`）

````text
=== original pilot: 48 inputs vs golden_dev ===
checked 48 bad 0
order_lines=48
order_sha=149ae3aa39c501dfe1aa52d7d12f3d183de23def388418ae3b680e14ae02fb28
instrument_sha=6c480c86a79973d3fbef45d2b03283eeb782b8473fb911fb49b8db9c013394b9
prompt_sha=f7cf61fcf21ad6eaf0c23674eecfe6ea312ff27849061bc20ef33fc20dab2d19
pilot_ledger_lines=0
````


### 1.2 新目录重建 48 份物料

`tools/prepare_inputs.py` 在新目录重建 12 DEV × 4 臂；结果为 `cases=12 arms=4 dirs=48 all_match=True`。每题的题面 sha 如下（4 臂共用同一题面 sha）：

| case_id | expected input_sha256 |
|---|---|
| DEV-01 | c1f7e9542ff7e1019cb7ac91d1964091085d04df3022606d77af225e05f6d697 |
| DEV-02 | 59ac482b3894a9a4294bc8bfa39f5c1526c4f809ba98b3c2b9183191299db462 |
| DEV-03 | 615c1e774a1d59aa8008b268a196c9646103a479617c82feae5aa15007925b01 |
| DEV-04 | 09df96673e131318bc0bca09278aea86375b475bb5e4c729a20a15446f5b248e |
| DEV-05 | 6d9cf8110466ddf21f518c4b271ca96b3e74400cc1b3d070e7004592df7425b6 |
| DEV-06 | e235b26ceb5b302df3275a50bb5ae2b8e9820be938da303e07c329b154852e92 |
| DEV-07 | 20be5fd596eb4e19c355c6fb1f00190ce0afa48f7bce0daeb1986f96f6e8b282 |
| DEV-08 | fa71946be0caedbda91e057986b6cd68254e83f6403d06d2e06c356d9200031d |
| DEV-09 | b2400088c5617e01f0c3e399005cc977255c8573e4f90396217df4c2a6ebdbec |
| DEV-10 | 8a9155b77ee19bad70aff0f04db8e171d5746fa929efe0e32d839fdc5a9ff1a7 |
| DEV-11 | 5ee4bfd65468a23630f2645b0951d04119a40ea18a3ec77f687c8e29b0a2b243 |
| DEV-12 | 65b89266d159c030bac0904c16627fd6700a5ed0d174aca844acee262230f0d1 |

### 1.3 当前 `--via-runner` 的 48 条命令（实际 pilot 路径）

`run_arms --via-runner --dry-run` 生成 48 条 `outer_runner` 命令，全部 `--pool dev`；`ORDER.txt` 48 行，`order_sha256` 见 stdout 第 5 行。**dry-run 0 次写台账**，目标台账 `logs/via48_ledger.jsonl` 未创建。

完整 argv 见下方 stdout；逐条结构化字段也保存在 `evidence/seg1_via48_commands.json`（sha256 `644b97cd6b57519f72a2804abad7c117599ac3091b2549745e9e12628d00be16`）。

**48 条命令摘要**（`--expect` 未在 argv 中显式出现，`outer_runner` 默认 `rc0`；最终 `record_run` 内部显式传 `--expect`）：

| # | case | arm | condition | task_id | class | pool | checker | expect |
|---|---|---|---|---|---|---|---|---|
| 1 | DEV-01 | A |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 2 | DEV-01 | B |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 3 | DEV-01 | C |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 4 | DEV-01 | C@retrieval_off |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 5 | DEV-02 | A |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 6 | DEV-02 | B |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 7 | DEV-02 | C |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 8 | DEV-02 | C@retrieval_off |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 9 | DEV-03 | A |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 10 | DEV-03 | B |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 11 | DEV-03 | C |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 12 | DEV-03 | C@retrieval_off |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 13 | DEV-04 | A |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 14 | DEV-04 | B |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 15 | DEV-04 | C |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 16 | DEV-04 | C@retrieval_off |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 17 | DEV-05 | A |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 18 | DEV-05 | B |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 19 | DEV-05 | C |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 20 | DEV-05 | C@retrieval_off |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 21 | DEV-06 | A |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 22 | DEV-06 | B |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 23 | DEV-06 | C |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 24 | DEV-06 | C@retrieval_off |  |  | monthly_close | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 25 | DEV-07 | A |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 26 | DEV-07 | B |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 27 | DEV-07 | C |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 28 | DEV-07 | C@retrieval_off |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 29 | DEV-08 | A |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 30 | DEV-08 | B |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 31 | DEV-08 | C |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 32 | DEV-08 | C@retrieval_off |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 33 | DEV-09 | A |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 34 | DEV-09 | B |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 35 | DEV-09 | C |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 36 | DEV-09 | C@retrieval_off |  |  | quarterly_tax | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 37 | DEV-10 | A |  |  | recon_audit | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 38 | DEV-10 | B |  |  | recon_audit | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 39 | DEV-10 | C |  |  | recon_audit | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 40 | DEV-10 | C@retrieval_off |  |  | recon_audit | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 41 | DEV-11 | A |  |  | single_table_summary | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 42 | DEV-11 | B |  |  | single_table_summary | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 43 | DEV-11 | C |  |  | single_table_summary | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 44 | DEV-11 | C@retrieval_off |  |  | single_table_summary | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 45 | DEV-12 | A |  |  | doc_restructure | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 46 | DEV-12 | B |  |  | doc_restructure | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 47 | DEV-12 | C |  |  | doc_restructure | dev | check_claim.py（outer 内建） | rc0（outer 默认） |
| 48 | DEV-12 | C@retrieval_off |  |  | doc_restructure | dev | check_claim.py（outer 内建） | rc0（outer 默认） |

**段 1 · 48 条 --via-runner dry-run stdout 原文**（`seg1_via48_dryrun.log`，sha256 `3bf6d471192ed3a292f5d4e826b6c74dcd3144d35e1058602a25714da81b1b70`）

````text
[run_arms] round=R-VIA48-20261204 pool=golden_dev.md cases=12 arms=4 共 48 条记录
[run_arms] 臂=A / B / C / C@retrieval_off
[run_arms] 台账=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl
[run_arms] 模式=DRY-RUN（不写台账、不建目录）；目标=outer_runner（真实调模型）
[run_arms] checker=check_recon.py claim=claim.json 顺序=固定（A B C C@retrieval_off） order_sha256=c9c8ec902f5d1a59 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-VIA48-20261204/ORDER.txt
 1. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-01 --arm A --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 2. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-01 --arm B --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
 3. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-01 --arm C --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
 4. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-01 --arm C@retrieval_off --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
 5. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-02 --arm A --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 6. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-02 --arm B --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
 7. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-02 --arm C --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
 8. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-02 --arm C@retrieval_off --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
 9. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-03 --arm A --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
10. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-03 --arm B --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
11. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-03 --arm C --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
12. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-03 --arm C@retrieval_off --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
13. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-04 --arm A --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
14. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-04 --arm B --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
15. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-04 --arm C --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
16. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-04 --arm C@retrieval_off --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
17. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-05 --arm A --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
18. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-05 --arm B --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
19. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-05 --arm C --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
20. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-05 --arm C@retrieval_off --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
21. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-06 --arm A --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
22. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-06 --arm B --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
23. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-06 --arm C --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
24. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-06 --arm C@retrieval_off --pool dev --class monthly_close --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
25. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-07 --arm A --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
26. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-07 --arm B --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
27. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-07 --arm C --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
28. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-07 --arm C@retrieval_off --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
29. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-08 --arm A --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
30. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-08 --arm B --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
31. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-08 --arm C --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
32. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-08 --arm C@retrieval_off --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
33. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-09 --arm A --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
34. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-09 --arm B --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
35. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-09 --arm C --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
36. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-09 --arm C@retrieval_off --pool dev --class quarterly_tax --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
37. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-10 --arm A --pool dev --class recon_audit --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
38. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-10 --arm B --pool dev --class recon_audit --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
39. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-10 --arm C --pool dev --class recon_audit --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
40. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-10 --arm C@retrieval_off --pool dev --class recon_audit --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
41. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-11 --arm A --pool dev --class single_table_summary --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
42. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-11 --arm B --pool dev --class single_table_summary --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
43. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-11 --arm C --pool dev --class single_table_summary --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
44. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-11 --arm C@retrieval_off --pool dev --class single_table_summary --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
45. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-12 --arm A --pool dev --class doc_restructure --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
46. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-12 --arm B --pool dev --class doc_restructure --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode B
47. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-12 --arm C --pool dev --class doc_restructure --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C
48. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py --round R-VIA48-20261204 --case DEV-12 --arm C@retrieval_off --pool dev --class doc_restructure --execute --ledger '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/via48_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop --inject-mode C --retrieval off
[run_arms] dry-run 结束：48 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
````


### 1.4 默认“仅记账”路径的 pool 元数据偏差

另跑 `run_arms` 默认路径（不带 `--via-runner`，目标是 `record_run`）时，48 条命令全部落成 `--pool holdout`，而输入池是 `golden_dev.md`。原因在 `run_arms.py:293`：调用 `build_command(...)` 时没有把 `pool_kind` 传进去，函数默认值为 `"holdout"`。

- 影响面：**默认仅记账路径**的命令元数据；本次段 2 的夹具切换正好走的是这条路径，因此 `switch_ledger` 中 `pool` 为 `holdout`。
- 实际 pilot 路径（`--via-runner`）已观察到 48 条全部 `--pool dev`，不受这条默认路径影响；但这是一个真实的链路不一致，不能写成“只有凭据问题”。

**段 1 · 默认仅记账路径 dry-run stdout 原文（含 --pool holdout）**（`seg1_dryrun.log`，sha256 `3d1c2445e6923615360518a380bc0a2ae7ed91542972be18506c200a14b1a1bc`）

````text
[run_arms] round=R-SELFTEST-20261204 pool=golden_dev.md cases=12 arms=4 共 48 条记录
[run_arms] 臂=A / B / C / C@retrieval_off
[run_arms] 台账=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl
[run_arms] 模式=DRY-RUN（不写台账、不建目录）；目标=record_run（仅记账，不发请求）
[run_arms] checker=check_claim.py claim=claim.json 顺序=固定（A B C C@retrieval_off） order_sha256=37356110fb1d8d54 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/ORDER.txt
 1. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-01 --arm A --pool holdout --condition retrieval_on --task-id T-5c95ab1bfaf3 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-01/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 2. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-01 --arm B --pool holdout --condition retrieval_on --task-id T-d08910d6d6ed --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-01/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 3. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-01 --arm C --pool holdout --condition retrieval_on --task-id T-5dd3eaeb8279 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-01/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 4. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-01 --arm C --pool holdout --condition retrieval_off --task-id T-5e960894cfc0 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-01/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 5. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-02 --arm A --pool holdout --condition retrieval_on --task-id T-6ed5341ec714 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-02/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 6. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-02 --arm B --pool holdout --condition retrieval_on --task-id T-0132af7d6ec9 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-02/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 7. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-02 --arm C --pool holdout --condition retrieval_on --task-id T-b549dc25ccb5 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-02/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 8. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-02 --arm C --pool holdout --condition retrieval_off --task-id T-4c9c5b80b4b8 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-02/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 9. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-03 --arm A --pool holdout --condition retrieval_on --task-id T-522f467e8907 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-03/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
10. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-03 --arm B --pool holdout --condition retrieval_on --task-id T-41f7fb52dd57 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-03/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
11. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-03 --arm C --pool holdout --condition retrieval_on --task-id T-85587c65260e --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-03/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
12. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-03 --arm C --pool holdout --condition retrieval_off --task-id T-b7627d0f92df --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-03/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
13. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-04 --arm A --pool holdout --condition retrieval_on --task-id T-714e39354b16 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-04/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
14. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-04 --arm B --pool holdout --condition retrieval_on --task-id T-87a80e00d856 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-04/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
15. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-04 --arm C --pool holdout --condition retrieval_on --task-id T-5a7c303a2e0f --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-04/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
16. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-04 --arm C --pool holdout --condition retrieval_off --task-id T-b3694e8acb69 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-04/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
17. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-05 --arm A --pool holdout --condition retrieval_on --task-id T-2fe9c131b15a --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-05/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
18. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-05 --arm B --pool holdout --condition retrieval_on --task-id T-624962655115 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-05/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
19. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-05 --arm C --pool holdout --condition retrieval_on --task-id T-b4728e0e7dac --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-05/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
20. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-05 --arm C --pool holdout --condition retrieval_off --task-id T-d3e557699972 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-05/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
21. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-06 --arm A --pool holdout --condition retrieval_on --task-id T-061461d4ca13 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-06/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
22. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-06 --arm B --pool holdout --condition retrieval_on --task-id T-72dd05bff458 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-06/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
23. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-06 --arm C --pool holdout --condition retrieval_on --task-id T-52039cdd2e23 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-06/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
24. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-06 --arm C --pool holdout --condition retrieval_off --task-id T-687347c688b3 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-06/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
25. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-07 --arm A --pool holdout --condition retrieval_on --task-id T-977115b8f5ab --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-07/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
26. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-07 --arm B --pool holdout --condition retrieval_on --task-id T-017f4500a1c5 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-07/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
27. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-07 --arm C --pool holdout --condition retrieval_on --task-id T-c713bac02523 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-07/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
28. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-07 --arm C --pool holdout --condition retrieval_off --task-id T-fb90d9968b68 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-07/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
29. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-08 --arm A --pool holdout --condition retrieval_on --task-id T-fe33aa89cdc4 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-08/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
30. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-08 --arm B --pool holdout --condition retrieval_on --task-id T-2367489f3a9c --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-08/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
31. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-08 --arm C --pool holdout --condition retrieval_on --task-id T-d95998f5da9e --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-08/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
32. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-08 --arm C --pool holdout --condition retrieval_off --task-id T-896a98d1b060 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-08/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
33. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-09 --arm A --pool holdout --condition retrieval_on --task-id T-335b3277d490 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-09/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
34. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-09 --arm B --pool holdout --condition retrieval_on --task-id T-f5e2bc9b03c3 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-09/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
35. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-09 --arm C --pool holdout --condition retrieval_on --task-id T-aecefbaeaa77 --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-09/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
36. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-09 --arm C --pool holdout --condition retrieval_off --task-id T-1aaa7040518f --class quarterly_tax --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-09/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
37. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-10 --arm A --pool holdout --condition retrieval_on --task-id T-2303c9c9efa9 --class recon_audit --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-10/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
38. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-10 --arm B --pool holdout --condition retrieval_on --task-id T-badb5bcce7eb --class recon_audit --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-10/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
39. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-10 --arm C --pool holdout --condition retrieval_on --task-id T-1f10b6ea65bd --class recon_audit --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-10/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
40. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-10 --arm C --pool holdout --condition retrieval_off --task-id T-eaa8785ad1c0 --class recon_audit --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-10/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
41. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-11 --arm A --pool holdout --condition retrieval_on --task-id T-fe97e81e896d --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-11/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
42. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-11 --arm B --pool holdout --condition retrieval_on --task-id T-c3c20b00fb5f --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-11/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
43. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-11 --arm C --pool holdout --condition retrieval_on --task-id T-74e4162f3236 --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-11/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
44. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-11 --arm C --pool holdout --condition retrieval_off --task-id T-ad1b8d223723 --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-11/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
45. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-12 --arm A --pool holdout --condition retrieval_on --task-id T-9e32898547d0 --class doc_restructure --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-12/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
46. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-12 --arm B --pool holdout --condition retrieval_on --task-id T-5fb1b2dd41d7 --class doc_restructure --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-12/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
47. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-12 --arm C --pool holdout --condition retrieval_on --task-id T-8ee84a7c9bba --class doc_restructure --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-12/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
48. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SELFTEST-20261204 --case DEV-12 --arm C --pool holdout --condition retrieval_off --task-id T-4823b6b800bb --class doc_restructure --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-20261204/DEV-12/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/skill_events.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
[run_arms] dry-run 结束：48 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
````


### 1.5 `--exclude` 与零写入

- `--exclude DEV-12`：44 条命令（48−4），0 次写入。
- `--case DEV-01 --exclude DEV-01`：`rc=2`，提示“排除后无题可跑”。

**段 1 · --exclude stdout 原文**（`seg1_exclude.log`，sha256 `3607faf3d4a02559d50449760cb719b8b790c30e59636bcc8d5c3873f46b25f5`）

````text
=== exclude DEV-12 (expect 44) ===
40. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-EXCLUDE-20261204 --case DEV-10 --arm C --pool holdout --condition retrieval_off --task-id T-24c84323df63 --class recon_audit --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-EXCLUDE-20261204/DEV-10/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/exclude_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
41. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-EXCLUDE-20261204 --case DEV-11 --arm A --pool holdout --condition retrieval_on --task-id T-53bf3b0210da --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-EXCLUDE-20261204/DEV-11/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/exclude_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
42. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-EXCLUDE-20261204 --case DEV-11 --arm B --pool holdout --condition retrieval_on --task-id T-bad1d006e2ea --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-EXCLUDE-20261204/DEV-11/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/exclude_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
43. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-EXCLUDE-20261204 --case DEV-11 --arm C --pool holdout --condition retrieval_on --task-id T-a894a350d4c5 --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-EXCLUDE-20261204/DEV-11/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/exclude_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
44. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-EXCLUDE-20261204 --case DEV-11 --arm C --pool holdout --condition retrieval_off --task-id T-056b10d735f9 --class single_table_summary --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-EXCLUDE-20261204/DEV-11/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/exclude_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
[run_arms] dry-run 结束：44 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
=== case DEV-01 + exclude DEV-01 (expect rc2) ===
[run_arms] 用法错：排除后无题可跑
[run_arms] exclude=DEV-01（命中 1 / 未命中 0）
rc=2
````


## 2. 段 2 · 夹具台账与带锁切换

### 2.1 直接 `record_run` 四臂

- 台账：`logs/fixture_ledger.jsonl`，12 行（1 行 schema + 11 个 event rows），sha256 `68522e67b95e41636017f74213ed005dd4baf60967c892d5c6d5c233a979f383`。
- 四臂均 `validator_rc=0`；`--pool dev`；`--checker check_claim.py --expect rc0`；`loaded` 分别按 A/B/C/C@off 记为 `none/declared/declared/declared`。
- 每个夹具输出目录均有 `FIXTURE_NOTICE.md` 与 `claim.json`；`claim.json` 是显式夹具，不是模型产出。

| event | arm | condition | pool | steps | tokens | validator_rc | loaded |
|---|---|---|---|---|---|---|---|
| task_start | A | retrieval_on | dev | None | None | None |  |
| validator | A | retrieval_on | dev | 7 | 700 | 0 |  |
| task_start | B | retrieval_on | dev | None | None | None |  |
| loaded | B | retrieval_on | dev | None | None | None |  |
| validator | B | retrieval_on | dev | 6 | 600 | 0 |  |
| task_start | C | retrieval_on | dev | None | None | None |  |
| loaded | C | retrieval_on | dev | None | None | None |  |
| validator | C | retrieval_on | dev | 5 | 500 | 0 |  |
| task_start | C | retrieval_off | dev | None | None | None |  |
| loaded | C | retrieval_off | dev | None | None | None |  |
| validator | C | retrieval_off | dev | 5 | 500 | 0 |  |

**段 2 · 直接 record_run 四臂 stdout 原文**（`seg2_record.log`，sha256 `2e14bd5ff2f74484bee0f140425ef4e162f1e5e5bade3a08eb3a629dfbf382e9`）

````text
===== A steps=7 tokens=700 cond=retrieval_on loaded=none =====
[record_run] 已追加 2 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/fixture_ledger.jsonl
[record_run] round=R-SEG2-20261204 case=DEV-01 arm=A condition=retrieval_on task=T-SEG2-DEV01-A
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
ledger_lines=3
===== B steps=6 tokens=600 cond=retrieval_on loaded=declared =====
[record_run] 已追加 3 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/fixture_ledger.jsonl
[record_run] round=R-SEG2-20261204 case=DEV-01 arm=B condition=retrieval_on task=T-SEG2-DEV01-B
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
ledger_lines=6
===== C steps=5 tokens=500 cond=retrieval_on loaded=declared =====
[record_run] 已追加 3 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/fixture_ledger.jsonl
[record_run] round=R-SEG2-20261204 case=DEV-01 arm=C condition=retrieval_on task=T-SEG2-DEV01-C
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
ledger_lines=9
===== C@retrieval_off steps=5 tokens=500 cond=retrieval_off loaded=declared =====
[record_run] 用法错：--arm 只接受 A/B/C/C'（收到 'C@retrieval_off'）
===== C@retrieval_off => record_run arm C condition retrieval_off =====
[record_run] 已追加 3 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/fixture_ledger.jsonl
[record_run] round=R-SEG2-20261204 case=DEV-01 arm=C condition=retrieval_off task=T-SEG2-DEV01-C-off
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
ledger_lines=12
````


### 2.2 带锁切换：dry-run 0 写入 → `--i-know` 4/4

- `R-SWITCH-20261204` 先 dry-run：4 条命令，0 次写入，`switch_ledger.jsonl` 不存在。
- 再加 `--i-know-this-writes-ledger` 提交：4/4 成功，`switch_ledger.jsonl` 12 行（1 行 schema + 11 个 event rows），sha256 `aa8bb0624520031dbc235b3544c9c8e99eeb8194d019126ae7a6d81cda7a1a46`。
- 切换门禁 `meta_gate` 通过；`INSTRUMENT` 为 `phase=start`（`check_instrument` 已写 5 个文件，实算，单行 JSON）。
- 四臂的 `steps/tokens` 为 `0/0`：`run_arms` 的仅记账路径不伪造模型开销；真实开销要由 `outer_runner` 的 `transcript.json` 提供。
- 该路径同样命中 §1.4 的 `--pool holdout` 元数据偏差（`switch_ledger` 的 `pool` 为 `holdout`）。

| event | arm | condition | pool | steps | tokens | validator_rc | loaded |
|---|---|---|---|---|---|---|---|
| task_start | A | retrieval_on | holdout | None | None | None |  |
| validator | A | retrieval_on | holdout | 0 | 0 | 0 |  |
| task_start | B | retrieval_on | holdout | None | None | None |  |
| loaded | B | retrieval_on | holdout | None | None | None |  |
| validator | B | retrieval_on | holdout | 0 | 0 | 0 |  |
| task_start | C | retrieval_on | holdout | None | None | None |  |
| loaded | C | retrieval_on | holdout | None | None | None |  |
| validator | C | retrieval_on | holdout | 0 | 0 | 0 |  |
| task_start | C | retrieval_off | holdout | None | None | None |  |
| loaded | C | retrieval_off | holdout | None | None | None |  |
| validator | C | retrieval_off | holdout | 0 | 0 | 0 |  |

**段 2 · check_instrument phase=start stdout 原文**（`seg2_instrument_start.log`，sha256 `0bd24bddee2ed002a51837d61213e05d1c89690993da14d3c6e12d5c92cd886c`）

````text
[check_instrument] 已写入 phase=start（5 个文件，实算，单行 JSON）
````


**段 2 · 切换 dry-run stdout 原文**（`seg2_switch_dryrun.log`，sha256 `e3ed69fff67bf1844f2b8d4d383b23af10788b0fde332e800b79d9680dca83d5`）

````text
[run_arms] round=R-SWITCH-20261204 pool=golden_dev.md cases=1 arms=4 共 4 条记录
[run_arms] 臂=A / B / C / C@retrieval_off
[run_arms] 台账=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/switch_ledger.jsonl
[run_arms] 模式=DRY-RUN（不写台账、不建目录）；目标=record_run（仅记账，不发请求）
[run_arms] checker=check_claim.py claim=claim.json 顺序=固定（A B C C@retrieval_off） order_sha256=8958576e9400ffb9 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SWITCH-20261204/ORDER.txt
 1. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SWITCH-20261204 --case DEV-01 --arm A --pool holdout --condition retrieval_on --task-id T-96ad69e3effa --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SWITCH-20261204/DEV-01/A' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/switch_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 2. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SWITCH-20261204 --case DEV-01 --arm B --pool holdout --condition retrieval_on --task-id T-261b4de87d92 --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SWITCH-20261204/DEV-01/B' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/switch_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 3. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SWITCH-20261204 --case DEV-01 --arm C --pool holdout --condition retrieval_on --task-id T-6f84ccb004da --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SWITCH-20261204/DEV-01/C' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/switch_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
 4. /Library/Developer/CommandLineTools/usr/bin/python3 /Users/apple/.sclaw/workspace/agent_sop/eval/validators/record_run.py --round R-SWITCH-20261204 --case DEV-01 --arm C --pool holdout --condition retrieval_off --task-id T-293698a1d23d --class monthly_close --output '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SWITCH-20261204/DEV-01/C@retrieval_off' --checker check_claim.py --claim-name claim.json --log '/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/switch_ledger.jsonl' --repo /Users/apple/.sclaw/workspace/agent_sop
[run_arms] dry-run 结束：4 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
````


**段 2 · 切换 commit stdout 原文**（`seg2_switch_commit.log`，sha256 `f179926663c68f690ea5adec9f85df192a8d4a814c47a6491470245c0242eb30`）

````text
[run_arms] round=R-SWITCH-20261204 pool=golden_dev.md cases=1 arms=4 共 4 条记录
[run_arms] 臂=A / B / C / C@retrieval_off
[run_arms] 台账=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/switch_ledger.jsonl
[run_arms] 模式=COMMIT（写台账）；目标=record_run（仅记账，不发请求）
[run_arms] checker=check_claim.py claim=claim.json 顺序=固定（A B C C@retrieval_off） order_sha256=8958576e9400ffb9 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SWITCH-20261204/ORDER.txt
[run_arms] 完成 4/4 条
````


## 3. 段 3 · 指标复算与异常台账

### 3.1 正常路径：两次逐字节一致

- 输入：`logs/fixture_ledger.jsonl`（sha `68522e67b95e41636017f74213ed005dd4baf60967c892d5c6d5c233a979f383`）。
- run1：JSON sha `2c19a4ed4b4eb694e9160ce938f0f43d9572aa152c064899aa1ea47f95e04ec3`，MD sha `9b76dd979d588a1da84f3e1269bf4003a0320c2e903352d2ba3e551cd23e8797`；`verdict=PASS`，`n_cases=1`，`rounds=['R-SEG2-20261204']`。
- run2：JSON sha `2c19a4ed4b4eb694e9160ce938f0f43d9572aa152c064899aa1ea47f95e04ec3`，MD sha `9b76dd979d588a1da84f3e1269bf4003a0320c2e903352d2ba3e551cd23e8797`；与 run1 相同。
- `lock_sha256`：`889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`。
- `verdict`：`{"passed": true, "failed_checks": [], "data_insufficient": [], "e1_unassessable": false, "note": "n=1 本轮不作统计显著性结论"}`。

**两次 JSON/MD 均为逐字节相同**（不是只看 verdict）。

**段 3 · run1/run2 stdout 原文**（`seg3_metrics.log`，sha256 `b6fac8cca48659af298551e36c17f9fa5db9db521f3c997719efe85bb2873f69`）

````text
===== run1 log=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/fixture_ledger.jsonl out=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/run1 =====
[eval] rounds=R-SEG2-20261204 n=1 verdict=PASS failed=无
[eval] 产出：/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/run1/eval_report.json / /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/run1/eval_report.md
rc=0
===== run2 log=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/fixture_ledger.jsonl out=/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/run2 =====
[eval] rounds=R-SEG2-20261204 n=1 verdict=PASS failed=无
[eval] 产出：/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/run2/eval_report.json / /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/run2/eval_report.md
rc=0
````


### 3.2 异常台账不静默 PASS

| 台账 | 结果 | rc | `data_insufficient` | 观察 |
|---|---|---|---|---|
| `lock_mismatch_ledger.jsonl` | `INSUFFICIENT` | 3 | `lock_mismatch`, `mixed_checker_versions` | 锁 sha 不一致被识别；混合 checker 版本被识别 |
| `incomplete_meta_ledger.jsonl` | `INSUFFICIENT` | 3 | `no_valid_round`, `rounds_rejected` | 缺 `exp_meta` 的轮次被拒；`rejected=1` |

- 两份台账 sha256：`e6ab9b6c80ae440f0f8041718396561995ae6a8ef600ca481323808252a92a85` / `9920bab854de2383556c28a460db3faa6cacc27ebfdd2dbf5781a838259fb57d`。
- 产出：`lock_mismatch/eval_report.json` sha `faa7195b16b19ff8b4e3bd5a97c60deb3f9e3442208e43ef259dba6c5e26c495`；`incomplete_meta/eval_report.json` sha `b979015afdf9f4e66447d2c085b2a900265c153774d9bfaa2cceb452f02925a4`。
- 这两组是**异常注入对照**，用于证明复核器不会把不完整/锁不一致台账静默判 PASS。

**段 3 · 异常台账 stdout 原文**（`seg3_failcases.log`，sha256 `d3b9508ff43d92b4f3bb70a0aea1e546a9bf51c79d3c506f5b34a1f3f291231c`）

````text
===== lock_mismatch =====
[eval] rounds=R-SEG2-20261204 n=1 verdict=INSUFFICIENT failed=无
[eval] 产出：/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/lock_mismatch/eval_report.json / /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/lock_mismatch/eval_report.md
rc=3
verdict {"passed": false, "failed_checks": [], "data_insufficient": ["lock_mismatch", "mixed_checker_versions"], "e1_unassessable": false, "note": "数据不足：lock_mismatch, mixed_checker_versions；n=1 本轮不作统计显著性结论"}
lock_mismatch True rounds ['R-SEG2-20261204'] rejected 0
===== incomplete_meta =====
[eval] rounds=无 n=0 verdict=INSUFFICIENT failed=无
[eval] 产出：/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/incomplete_meta/eval_report.json / /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/incomplete_meta/eval_report.md
rc=3
verdict {"passed": false, "failed_checks": [], "data_insufficient": ["no_valid_round", "rounds_rejected"], "e1_unassessable": false, "note": "数据不足：no_valid_round, rounds_rejected；n=0 本轮不作统计显著性结论"}
lock_mismatch False rounds [] rejected 1
````


## 4. 段 4 · 本地夹具端到端四臂链路

### 4.1 方法（不触网）

`tools/fake_outer_runner.py` 加载**真实** `outer_runner.py`，只替换两个点：

1. `settings()` 返回本机假地址与假 key 字符串（不读取 `EPG_API_KEY`，该值不发送到任何地方）；
2. `run_session()` 返回确定性本地响应，并写出 `claim.json`/`fixture_response.json`；
3. 另把 `post` 替换为抛异常的函数，确保网络传输点不会被执行；
4. `sandbox_prefix` 置空，避免本地沙箱准备影响链路。

因此段 4 覆盖：`outer_runner` 的请求构造、`transcript.json`、`record_run` 调用、`derive_metrics`；**不覆盖**真实网络/认证/模型回包。`fixture_response.json` 的 `fixture=true`、`not_a_model_response=true` 是硬标记。

### 4.2 四臂结果

- 四臂 `outer_runner` 均 rc0；`record_run` 均 `validator_rc=0`。
- `steps=2`、`tokens=321`（来自本地假响应，非模型实测）；`transcript.json` 四臂均生成。
- A/B/C 的 `tool_calls=0`；C@off 有 1 个返回 ERROR 的 `read_file` 工具调用（用于让 `retrieval_off_effective` 成为实际观察，而不是默认值）。
- C 臂技能库已拷入（清单摘要见 stdout）；C@off 明确“技能库未落盘（正文不可达）”；B 为 `loaded=declared`；A 为 `loaded=none`。
- 端到端台账：`logs/e2e_ledger.jsonl`，10 行（1 行 schema + 9 个 event rows），sha256 `312029c261e560de53521be6536f1a9ee01f39fddd74fde399d73dacb20304dc`。
- 端到端指标：`metrics/e2e/eval_report.json` sha `8bcccc39b5d6bdf4074f091d66919fea545c0bc6690758fd346523d908af7d26`，MD sha `d7b8efd50745369c9b76f2c0d5ebb6008d8a742a5e09c134889082ab83572a3d`；`verdict=PASS`，`n_cases=1`。
- `claim.json` 在重跑时被归档为 `claim.prev-1.json`，说明 `outer_runner` 的“上一轮 claim 不参与本轮判定”路径也被实际触发。

| event | arm | condition | pool | steps | tokens | validator_rc | loaded |
|---|---|---|---|---|---|---|---|
| task_start | A | retrieval_on | dev | None | None | None |  |
| validator | A | retrieval_on | dev | 2 | 321 | 0 |  |
| task_start | B | retrieval_on | dev | None | None | None |  |
| loaded | B | retrieval_on | dev | None | None | None |  |
| validator | B | retrieval_on | dev | 2 | 321 | 0 |  |
| task_start | C | retrieval_on | dev | None | None | None |  |
| validator | C | retrieval_on | dev | 2 | 321 | 0 |  |
| task_start | C | retrieval_off | dev | None | None | None |  |
| validator | C | retrieval_off | dev | 2 | 321 | 0 |  |

**段 4 · 四臂端到端 stdout 原文**（`seg4_e2e.log`，sha256 `cb93d0947b606b6db4decf7602b0b8383bdc9e782dab5fab8e541dd98d520b8a`）

````text
===== arm=A =====
[outer_runner] 上一轮 claim 已归档为 claim.prev-1.json（不参与本轮判定）
[local_fixture] fixture=true steps=2 tokens=321 network=false
[outer_runner] transcript 已落盘：tool_calls=0 loaded=none
[outer_runner] steps=2 tokens=321 model='SCNet-Max' 往返明细=[{'turn': 1, 'finish': 'fixture_stop', 'tokens_total': 321}]
[record_run] 已追加 2 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/e2e_ledger.jsonl
[record_run] round=R-SELFTEST-E2E-20261204 case=DEV-01 arm=A condition=retrieval_on task=T-14baa9aa5774
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
rc=0 ledger_lines=       3
===== arm=B =====
[outer_runner] 上一轮 claim 已归档为 claim.prev-1.json（不参与本轮判定）
[local_fixture] fixture=true steps=2 tokens=321 network=false
[outer_runner] transcript 已落盘：tool_calls=0 loaded=declared
[outer_runner] steps=2 tokens=321 model='SCNet-Max' 往返明细=[{'turn': 1, 'finish': 'fixture_stop', 'tokens_total': 321}]
[record_run] 已追加 3 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/e2e_ledger.jsonl
[record_run] round=R-SELFTEST-E2E-20261204 case=DEV-01 arm=B condition=retrieval_on task=T-56a12f1c7d5d
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
rc=0 ledger_lines=       6
===== arm=C =====
[outer_runner] 技能库已拷入 /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/runs/R-SELFTEST-E2E-20261204/DEV-01/C/skills/（清单 8c2c2fa9d45d7256…）
[outer_runner] 上一轮 claim 已归档为 claim.prev-1.json（不参与本轮判定）
[local_fixture] fixture=true steps=2 tokens=321 network=false
[outer_runner] transcript 已落盘：tool_calls=0 loaded=none
[outer_runner] steps=2 tokens=321 model='SCNet-Max' 往返明细=[{'turn': 1, 'finish': 'fixture_stop', 'tokens_total': 321}]
[record_run] 已追加 2 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/e2e_ledger.jsonl
[record_run] round=R-SELFTEST-E2E-20261204 case=DEV-01 arm=C condition=retrieval_on task=T-12eca43f47f0
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
rc=0 ledger_lines=       8
===== arm=C@retrieval_off =====
[outer_runner] retrieval=off：技能库未落盘（正文不可达）
[outer_runner] 上一轮 claim 已归档为 claim.prev-1.json（不参与本轮判定）
[local_fixture] fixture=true steps=2 tokens=321 network=false
[outer_runner] transcript 已落盘：tool_calls=1 loaded=none
[outer_runner] steps=2 tokens=321 model='SCNet-Max' 往返明细=[{'turn': 1, 'finish': 'fixture_stop', 'tokens_total': 321}]
[record_run] 已追加 2 条事件 -> /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/logs/e2e_ledger.jsonl
[record_run] round=R-SELFTEST-E2E-20261204 case=DEV-01 arm=C condition=retrieval_off task=T-fd2a4aa54a57
[record_run] validator_rc=0（PASS）process_rc=0 skill=skill_001_monthly_close_recon@2 lock_sha256=889007324f17
rc=0 ledger_lines=      10
````


**段 4 · 端到端指标 stdout 原文**（`seg4_metrics.log`，sha256 `49daeb3747c495bfa0a4af6f70ec879b16fd3af1eb1c867d25b016b35b74f7e2`）

````text
[eval] rounds=R-SELFTEST-E2E-20261204 n=1 verdict=PASS failed=无
[eval] 产出：/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/e2e/eval_report.json / /Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/metrics/e2e/eval_report.md
````


**段 4 · 环境与无网络引用核对 stdout 原文**（`seg4_no_network.log`，sha256 `d889cb2504bd6471ac2066d61789a8c3b72d69b3d69df5aee55ddc6ef0676b06`）

````text
EPG_API_KEY=<unset>
EPG_API_BASE=<unset>
EPG_MODEL=<unset>
--- log references to api.scnet.cn ---
none
--- fixture markers ---
A: True True
B: True True
C: True True
C@retrieval_off: True True
````


## 5. 生产基线与隔离

| 项 | 观察 | 判定 |
|---|---|---|
| `logs/skill_events.jsonl` | 4 行；sha `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671` | 未变 |
| `eval/RUN.lock` | sha `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`；mode 444 | 未变 |
| `EPG_API_KEY` | `<unset>` | 未设置 |
| `EPG_API_BASE` / `EPG_MODEL` | `<unset>` | 未设置 |
| holdout/candidate/golden_v22 | 本轮无写命令 | 未触碰 |
| 自检产物根 | `/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204` | 独立目录 |

> 生产台账/锁只做了只读核对；没有执行任何写入。

## 6. 实测版阻断清单

### 6.1 需要 `EPG_API_KEY` / 真实网络才能验证的环节

1. **端点认证**：未发起任何请求；认证是否通过未验证。
2. **真实模型回包**：未产生；`model_observed` 只有本地假值。
3. **真实 `steps/tokens`**：本地夹具为 2/321；真实值未知。
4. **真实 48 题全跑**：只做了 1 题 × 4 臂；48 条命令面已核对，但未执行。
5. **`check_instrument phase=end`**：只做了 `phase=start`；真实跑完后的结束快照未生成。
6. **`transcript.json` 的真实内容**：夹具路径已验证；真实模型内容未验证。
7. **真实 claim 的正确性/质量**：夹具 claim 只证明链路可走，不证明模型能力。

### 6.2 与凭据无关、但本轮实测发现的链路问题

1. **默认仅记账路径的 pool 元数据偏差**：`run_arms` 不带 `--via-runner` 时，`build_command` 未收到 `pool_kind`，48 条命令落成 `--pool holdout`；`--via-runner` 路径落成 `--pool dev`。影响夹具/仅记账路径，实际 pilot 的 `--via-runner` 路径不受影响，但应修复后再用默认路径。
2. **`--expect rc0` 未在命令面显式出现**：`outer_runner` 默认 `rc0`，最终 `record_run` 会显式传 `--expect`；如果审计要求命令面可见，需要在 command builder 显式加参数。
3. **`run_arms --via-runner` 的 checker 显示值**：stdout 显示 `checker=check_recon.py`（run_arms 默认），但 `outer_runner` 固定以 `check_claim.py` 调 `record_run`；功能上走的是 `check_claim.py`，显示上可能误导审计。

### 6.3 本轮明确未覆盖

- 真实 POST/GET、`/models` 探测、任何真实模型调用；
- holdout / candidate / golden_v22；
- 生产台账/生产锁的任何写入；
- 48 题全量真实跑臂；
- 真实网络错误、限流、超时、模型拒答等运行期状态。

## 7. 产物索引

| 产物 | sha256 |
|---|---|
| `logs/fixture_ledger.jsonl` | `68522e67b95e41636017f74213ed005dd4baf60967c892d5c6d5c233a979f383` |
| `logs/switch_ledger.jsonl` | `aa8bb0624520031dbc235b3544c9c8e99eeb8194d019126ae7a6d81cda7a1a46` |
| `logs/e2e_ledger.jsonl` | `312029c261e560de53521be6536f1a9ee01f39fddd74fde399d73dacb20304dc` |
| `metrics/run1/eval_report.json` | `2c19a4ed4b4eb694e9160ce938f0f43d9572aa152c064899aa1ea47f95e04ec3` |
| `metrics/run1/eval_report.md` | `9b76dd979d588a1da84f3e1269bf4003a0320c2e903352d2ba3e551cd23e8797` |
| `metrics/run2/eval_report.json` | `2c19a4ed4b4eb694e9160ce938f0f43d9572aa152c064899aa1ea47f95e04ec3` |
| `metrics/run2/eval_report.md` | `9b76dd979d588a1da84f3e1269bf4003a0320c2e903352d2ba3e551cd23e8797` |
| `metrics/e2e/eval_report.json` | `8bcccc39b5d6bdf4074f091d66919fea545c0bc6690758fd346523d908af7d26` |
| `metrics/e2e/eval_report.md` | `d7b8efd50745369c9b76f2c0d5ebb6008d8a742a5e09c134889082ab83572a3d` |
| `evidence/input_manifest.json` | `e7cb170aa16786574e7434de5edba759cd2727b044b66c4ff8750147dbec1fa5` |
| `evidence/seg1_via48_commands.json` | `644b97cd6b57519f72a2804abad7c117599ac3091b2549745e9e12628d00be16` |
| `tools/fake_outer_runner.py` | `d4782252984130d9df37e74b903b6a2f3a7cbc3b3bc15890cf87e04e8d483547` |
| `tools/prepare_inputs.py` | `1b4093a28c07b2c195708c897eaa47c2a267e577c94873a54362472e3443954e` |

**状态：`LINK_SELFTEST_ONLY`；真实状态：`BLOCKED_PENDING_EPG_API_KEY`。**
