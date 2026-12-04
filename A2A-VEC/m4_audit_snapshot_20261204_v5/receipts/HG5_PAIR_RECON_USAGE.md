# M4-HG-5 · 真实题池三方对账机制用法

状态：`REGISTERED`（机制就位；真实题池尚未引入，未做真实题池对账）。  
脚本：`evidence/PAIR_SHA_RECON.py`（通用）；`evidence/PAIR_SHA_RECALC_80.py` 为 v4.1 80 行兼容入口。

## 1. 命令

```bash
cd "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/m4_audit_snapshot_20261204_v5"
python3 evidence/PAIR_SHA_RECON.py \
  --records records/EVAL_RECORDS.jsonl \
  --pairs records/PAIRS_FIXTURE_80.jsonl
```

参数：

- `--records`：`EVAL_RECORDS.jsonl` 路径（每条含 `request_id`、`pair_sha256`）。
- `--pairs`：题对来源 JSONL 路径（每条含 `request_id` 与四字段）。
- `--rule`：规范化规则，默认且当前唯一为 `json-sort-keys-utf8-v1`：
  UTF-8、`json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`，只取 `question/reference_answer/domain/problem_class`。
- `--fields`：四字段列表，默认 `question,reference_answer,domain,problem_class`。
- `--max-mismatches`：最多打印条数，默认 5。

## 2. 输出与退出码

输出固定两行：

```text
<匹配数>/<records 总数>
<最多 5 条不一致 JSON>
```

退出码：

| rc | 语义 |
|---:|---|
| 0 | 所有 records 匹配；无缺失/多余/重复；无空字段 |
| 1 | 内容对账不一致：缺字段、缺 pair、多余 pair、sha 格式非法或 hash 不一致 |
| 2 | 用法/结构输入错误：文件缺失、JSON 非法、重复 `request_id`、空文件 |

## 3. 失败分支（已实测）

| 分支 | 命令输入 | 实测 |
|---|---|---|
| 缺 fixture | `--pairs /tmp/nope.jsonl` | `FILE_NOT_FOUND`，rc=2 |
| 缺字段 | pair 首条删 `reference_answer` | `79/80`，`MISSING_FIELD:reference_answer`，rc=1 |
| 重复 `request_id` | records/pairs 各复制首条 | `DUPLICATE_REQUEST_ID: records:e0`，rc=2 |
| 多余 `request_id` | pairs 追加 `extra-999` | `80/80` + `EXTRA_PAIR`，rc=1 |
| sha 格式非法 | records 首条改为 `not-a-sha` | `79/80` + `SHA_FORMAT_INVALID`，rc=1 |

stdout 原文：`evidence/HG5_SELFTEST.log`。

## 4. 边界

- 本脚本是**审计/对账**入口，不是 eval 执行器；`PAIRS_FIXTURE_80.jsonl` 仅用于结构自检，**永久禁止作为 eval 输入或题面分发**。
- 真实题池尚未引入；本件只登记机制，**不声称真实题池对账通过**。
- M4 引入真实 records 后、任何 eval 运行前，必须用真实 records + 真实题对来源重跑本脚本，要求 `0 不一致、0 空字段`，stdout 原文入 receipts。
