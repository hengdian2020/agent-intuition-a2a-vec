# B1 判定：声明级目标重叠审计结果

> 范围：8 dev × 12 holdout；P21–P26 boundary 留人工。
> 证据：`audit/DECL_OVERLAP_AUDIT.json` sha256 `83529909c2e83c8e57fdf9727013d16ed7df82b97e41949aeac1b18d6d15f632`；`audit/DECL_OVERLAP_AUDIT.md` sha256 `179c899abd819d34fed26ef49bd040f5cd2a6f5e5a3d1133f9db370a76171083`；脚本 sha256 `868621152121caa97ec910839ac1283f95ebbcdb4fc7d9c49d5ca4b324032614`。
> 性质：只读题面声明/类型，**未读证明体、未调用任何模型**。

## 1. 计数

| 类 | 数量 |
|---|---:|
| EXACT_TARGET_OVERLAP | 0 |
| BRIDGE_OVERLAP | 1 |
| CONST_LEAK | 0 |
| NO_MATCH | 95 |

## 2. 唯一非 NO_MATCH

- `P01` → `P09`：**BRIDGE_OVERLAP**；evidence `dev conclusion == holdout proposition part`；part `((((Dvd.dvd@[0] Nat@[]) Nat.instDvd@[]) $a) $c)`。

## 3. 判定

- **EXACT 目标 = 0**：没有任何 dev 结论类型与 holdout 目标类型在规范化后完全重合。
- **唯一 BRIDGE（P01→P09）不是“可注入引理”**：`P09` 的命题本身以 `Dvd.dvd a c` 为假设 h2；P01 的结论恰好是该假设。把 P01 当 lemma 注入，不会给 P09 增加新的证明路径，只是重复已有 hypothesis。故它至多是“目标/假设关系”证据，不能自动算作 B2 的“可复用多步中间引理”。
- **CONST_LEAK = 0**：没有 dev 证明常量泄漏到 holdout 题面。
- 结论：**B2 不自动开工**。按工单，BRIDGE 需何工/Qoder 人工裁定；在裁定前不得建 `lemma_lib/`、不得把 Mathlib 现成引理名冒充“从旧题提炼的经验复用”。

## 4. 对 B2 的含义（预置，不执行）

若人工裁定 P01→P09 构成可复用目标，B2 也只能把“已有 Mathlib 直调/单步策略”与“从旧证明提炼的多步中间引理”分开登记；本批 dev 证明中没有命名 helper lemma，P03/P06 的多行 tactic 是直接证明，不是可抽取的中间引理。若人工裁定不构成，则 C 组按工单报告 **“C 组无法检验经验复用”**，不硬建库。

## 5. CI 负例

对脚本副本注入 `openai` 令牌后，脚本以 `CI model-call guard failed: ['openai']`、rc=1 拒绝运行；证明 CI 断言不是空话。原始脚本未含模型调用令牌（`no_model_call_tokens=true`）。
