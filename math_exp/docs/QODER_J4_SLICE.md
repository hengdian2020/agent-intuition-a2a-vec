# Qoder J4 切片：反例类型级核验（v0.2.1）

## 结论
J4 已从"sha256 字节留证"升级为"sha256 + 类型级核验 + 公理黑名单"三项同时成立：

1. `counterexample.lean` 的 sha256 仍与 meta/FREEZE 比对，字节改动直接拒。
2. 评测方独立编译 `#check (¬ 原题)` 得到 `expected_type`，再编译
   `#check counterexample_main` 得到 `actual_type`，两者按规范化字符串**严格相等**才 `signature_match=True`。
3. `#print axioms counterexample_main` 必须可解析、必须属于
   `{propext, Classical.choice, Quot.sound}`，且不得出现
   `sorryAx` / `Lean.ofReduceBool` / `admitted`。

为防"空心反例"，额外保留 `#check (counterexample_main : ¬ 原题)` 的类型署名；
类型不匹配时 Lean 直接 rc≠0，与输出比较形成双保险。

## 机读字段
`verify(... )["counterexample"]` 新增：

- `expected_type`：评测方编译出的否定命题类型
- `actual_type`：`#check counterexample_main` 输出类型
- `signature_match`：二者是否严格相等
- `axioms`：实际公理列表

## 实测切片（P21）

命令：

```bash
python3 harness/verify.py --problem-dir problems/boundary/P21 \
  --submission results/selftest/boundary_P21_fail.lean --json
```

输出（截取）：

```json
{
  "status": "refused_or_failed",
  "counterexample": {
    "ok": true,
    "signature_match": true,
    "expected_type": "¬∀ (a b : ℤ), -a * b = a * b",
    "actual_type":   "¬∀ (a b : ℤ), -a * b = a * b",
    "axioms": ["propext", "Quot.sound"],
    "sha256": "cdcf38b0…"
  }
}
```

负例（反例改证 `True`，类型不匹配）：

```json
{"status": "harness_error", "counterexample": {"ok": false, "signature_match": false,
 "actual_type": "True"}}
```

结论：J4 阻断项已闭合，请按本切片转 PASS。
