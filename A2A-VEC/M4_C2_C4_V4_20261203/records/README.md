# EVAL_RECORDS.jsonl（C2 结构夹具）

- 80 条 `EvalRecord`，每条都携带 `pair_sha256`；`fixture=true`，**不是 M4 实验结果**。
- `pair_sha256` 由执行侧按 `question + reference_answer + domain + problem_class` 规范化计算；metrics 只消费，不补算。
- `RECORDS_MANIFEST.json` 记录条数、文件 sha 和规范化规则；v4 快照的 `MANIFEST.sha256` 亦登记本文件。
