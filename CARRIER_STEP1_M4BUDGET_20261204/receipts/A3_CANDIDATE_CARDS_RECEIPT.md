# A3 候选模式卡回执

- 派工：`[HE-CARRIER-STEP1-M4BUDGET-20261204]` / 派工 A / A3
- 状态：**A3 已完成；A4–A7 与 B 的最终状态见总回执**
- 生成时间：2026-12-04T03:06:24Z
- 边界：本回执只覆盖候选卡与 repo 骨架的静态自检；未执行 G1.2 公开检索、未执行 G2 真实臂、未建 `pattern_lib/`、未造正式题面。

## 交付

| 文件 | 字节 | sha256（脚本计算） |
|---|---:|---|
| `candidate_pattern_cards/PC-01_core_before_edge.md` | 4767 | `d52df35c415daa6eafb4f4c51b10153012c1423e4037787b8470d7fce105a182` |
| `candidate_pattern_cards/PC-02_stable_opkey_replay.md` | 5036 | `e8e9870a997c2154452e705cd45885ee204accfadc2ac11a81ab8c8ea242afdd` |
| `candidate_pattern_cards/PC-03_manifest_freeze.md` | 5232 | `65e0d6528e7608665b3b3e8ace9d11ac6960f85a48f73664cc05e12614f35b75` |
| `candidate_pattern_cards/README.md` | 731 | `c006bc2d963385006bf27ca5b9ef275150031e32da24f071b60283f2a17c1a7b` |
| `evidence/A3_CARD_CHECK.log` | 706 | `077a94f19cd61b178547c426056fdcff5d76fc076f4d7bb24ffbc89cd937e79e` |

## 自检结果

- 3 张卡，每张 8 个二级段，均有：触发条件、4 个有序步骤、≥1 不变量、完整约束串、≥3 专有成分、多步性自证。
- 引用约定：`PC-01`→`CONV-01/02`；`PC-02`→`CONV-04/05`；`PC-03`→`CONV-03/06`。
- 公开模式名扫描：`candidate_pattern_cards/` 与 `repo_skeleton/` 中为 0 命中（模式串按 A2 清单，日志只记计数）。
- repo 骨架：`python3 -m compileall -q repo_skeleton` 通过；`IMPORT_OK` 通过。
- 卡内检索建议只列专有成分查询串与记录格式，**未预填命中数，未宣布 G1.2 通过**。

## 明确未做项

- 未执行任何公开检索；`G1.2` 仍未判定。
- 未运行任何 B 臂或 G2 探针；`G2` 仍未判定。
- 未写 `pattern_lib/`、未写正式题面/dev/holdout 题、未写隐藏测试。
- 未触碰 holdout / candidate / golden_v22 / 生产台账 / `eval/RUN.lock`。
