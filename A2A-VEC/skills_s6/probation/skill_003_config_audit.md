# skill_003 · JSON/日志配置合规审计（通用原则）

1. 解析：只解析输入目录内的 JSON/JSONL/日志；格式错误记为不合规。
2. 规则核验：按 meta 的 required_keys/types/forbidden_values/range/pattern 逐项核验。
3. 日志异常：按 meta 的 level/pattern/count 阈值统计；仅用文件内证据。
4. 判定：全部规则通过为 compliant；任一违规为 non_compliant 并列出 rule_id。
5. 一次落盘：写 audit_report.json（case_id/compliant/violations/checked_rules）后结束。
6. 不引用任何具体题号/答案；不复读输入全文；不修改输入文件。
