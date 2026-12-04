# B1 裁定请求（B2 前置）

> 证据：`audit/DECL_OVERLAP_AUDIT.json` sha256 `83529909c2e83c8e57fdf9727013d16ed7df82b97e41949aeac1b18d6d15f632`；`audit/B1_DECISION.md` sha256 `40645a2816d46d4cf1d7ded130fb0fe07b687d888daa9dde1914cbd287b08cdf`。
> 范围：8 dev × 12 holdout；boundary P21–P26 未审。未读证明体，未调用模型。

## 事实

- EXACT_TARGET_OVERLAP = 0
- BRIDGE_OVERLAP = 1（仅 `P01 → P09`）
- CONST_LEAK = 0
- NO_MATCH = 95

唯一 bridge 的证据：`dev conclusion == holdout proposition part`，part 为 `Dvd.dvd a c`；而 `P09` 自身以该 `Dvd.dvd a c` 为 h2 假设。也就是说，P01 的结论是 P09 的**已有前提**，不是 P09 缺失的中间引理。

## 请求裁定（二选一）

- **A（推荐）**：认定 P01→P09 不构成 B2 的“可复用多步中间引理”。则 B2 不开工，不建 `lemma_lib/`；C 组按工单报告 **“C 组无法检验经验复用”**，把本条作为设计结论而非失败掩盖。
- **B**：若人工认定它仍构成可复用目标，请同时给出可注入对象与验收口径；在此之前不得建 `lemma_lib/`，不得把 Mathlib 现成引理名冒充“从旧题提炼的经验复用”。

B2–B6 当前状态：`BLOCKED_PENDING_RULING`。`run_authorized` 不变。
