# skill_001 · 月结 CSV 对账（S5 极速零空转协议）

## 硬禁止（违者浪费轮次）
- 严禁执行 `Bash`/`ls`/探目录；严禁查找或读取任何 `meta.json` 文件（本题口径已在题面【本题口径】段完整给出，无该段即标准口径）。
- 严禁重复读取同一 CSV；严禁写完 `claim.json` 后再 `Read claim.json` 复查。

## A. 反例秒判（缺关键列即 1 步收口）
- 若 `input/summary.csv` 或 `input/detail.csv` 缺 `account_id`/`amount` 等对账关键列且题面无 `key_mapping` 映射：
  立刻单次 `Write claim.json`：`{"case_id":"<题目>","rows_total":<数据行数>,"rows_matched":0,"max_diff":0,"unmatched_keys":[],"accounts":{},"diffs":{}}`，直接结束。

## B. 单遍精准对账（目标 ≤ 4 次工具调用）
1. 一次性并行 `Read` `input/summary.csv` 与 `input/detail.csv`；
2. 若题面【本题口径】给了 `key_mapping`/`filters`/`calculation`/`tolerance`，严格按其归一化键、过滤、汇总；否则直接按 `account_id` 汇总 `amount` 对比；
3. 计算七字段：`case_id`、`rows_total`（有效行数）、`rows_matched`（`rows_total - len(unmatched_keys)`）、`max_diff`（最大绝对差）、`unmatched_keys`、`accounts`（全科目汇总）、`diffs`（不平项差值）；
4. 单次 `Write claim.json` 后**立刻输出一句话结束**。
