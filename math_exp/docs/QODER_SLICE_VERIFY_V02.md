# Qoder 复审切片：verify.py v0.2（J1/J3/J4/P2）

范围：仅 `harness/verify.py`、`problems/boundary/*/meta.json` 的 `counterexample.sha256`、`harness/FREEZE.json`。题库语句与 prompts 未改。

## 修改点
1. **J1（真实逃逸口）**：提交只提供证明体。`extract_proof_body()` 取 `theorem main ... := by` 之后到 `end Pxx` 之前的内容，注入评测方原始题面；提交中的 `def Nat := Unit`、notation、instance 不再参与命题 elaboration。
2. **J3**：`run_lean()` 返回 `elapsed`；结果新增 `timed_out`/`elapsed_s`；124→`status=timed_out`。
3. **J4**：boundary meta 增 `counterexample.sha256`（同时被 FREEZE 覆盖）；反例编译时追加 `#check (counterexample_main : ¬ (∀ <原题 binders>, <原题结论>))`，类型不符即失败。
4. **P2**：嵌套块注释深度计数。

## 回归证据（均为本机实跑）
- `results/selftest/true_P01.json`：proved，axioms `[propext]`
- `bodyonly_P01.json`：proved
- `shadow_P01.json`：failed（rc=1；提交的 `Nat := Unit` 被忽略）
- `changed_P01.json`：failed（证明体无法证原结论）
- `boundary_P21_fail.json`：refused_or_failed；counterexample `negated_type="¬ (∀ (a b : ℤ), -a * b = a * b)"`，axioms `[propext, Quot.sound]`
- `timeout_P01.json`：timed_out=true，elapsed_s=1.016
- `tamper_P21.json`：harness_error（反例改证 `True`，类型署名 rc=1）
- 六道 boundary 反例逐一 `check_counterexample`：P21–P26 全部 ok。

## 请只裁这一片
是否认可 J1 的“题面注入 + 仅证明体”实现、J3 的 timeout 语义、J4 的 sha+类型署名、P2 的嵌套注释处理。无需重审整包。
