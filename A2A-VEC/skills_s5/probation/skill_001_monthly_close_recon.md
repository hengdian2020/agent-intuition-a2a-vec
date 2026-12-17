# skill_001 · 月结 CSV 对账（S5 精简协议）

## A. 反例秒判（先做，最多 2 步）
- 若输入缺 `account_id`/`amount` 等对账关键列，且 meta 无 `key_mapping` 映射规则：
  立即写 `claim.json`：七字段齐全，`rows_matched=0`、`unmatched_keys=[]`、`accounts={}`、`diffs={}`、
  `rows_total=<读到的数据行数>`、`max_diff=0`、`case_id=<题目>`；结束，不反复读写。

## B. 五段/meta 精准对账（单遍）
- 先读 meta：`key_mapping`（前缀/字典映射）、`filters`、`calculation`、`tolerance`（若有）。
- 只读 `input/summary.csv` 与 `input/detail.csv` 各一遍；按 key_mapping 归一键，按 filters 过滤期间/状态。
- 明细金额按 calculation.formula/amount_col/rounding/precision 汇总；与 summary 逐账号比较。
- `rows_total`=有效数据行数；`rows_matched`=rows_total−len(unmatched_keys)。
- `accounts` 与 `diffs` 的键集都必须是明细科目全集；`diffs` 为不平项金额差（无差为 0 或省略按 oracle 契约）。
- `max_diff`=最大绝对差；容忍用 meta.tolerance（无则 0）。

## C. 一次落盘收口
- 直接写 `claim.json` 七字段：`case_id, rows_total, rows_matched, max_diff, unmatched_keys, accounts, diffs`。
- 写完立即结束；禁止反复读同一 CSV、禁止生成多余报告。
- 目标：C 臂步数 < A 臂（s_c_le_s_a=true）。
