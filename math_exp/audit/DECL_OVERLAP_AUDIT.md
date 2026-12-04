# B1 声明级目标重叠审计

- Lean：`audit/DeclOverlapGenerated.lean` sha256 `c1b147c95cb6708d1b2fdad4b768dd454e18f69f12a319b76441d01230efcf47`
- 范围：8 dev × 12 holdout；boundary P21–P26 留人工裁定
- 证据：`audit/DECL_OVERLAP_AUDIT.json`

## 矩阵（E=EXACT，B=BRIDGE，L=CONST_LEAK，.=NO_MATCH）

| dev\holdout | P09 | P10 | P11 | P12 | P13 | P14 | P15 | P16 | P17 | P18 | P19 | P20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | B | . | . | . | . | . | . | . | . | . | . | . |
| P02 | . | . | . | . | . | . | . | . | . | . | . | . |
| P03 | . | . | . | . | . | . | . | . | . | . | . | . |
| P04 | . | . | . | . | . | . | . | . | . | . | . | . |
| P05 | . | . | . | . | . | . | . | . | . | . | . | . |
| P06 | . | . | . | . | . | . | . | . | . | . | . | . |
| P07 | . | . | . | . | . | . | . | . | . | . | . | . |
| P08 | . | . | . | . | . | . | . | . | . | . | . | . |

## 计数

- EXACT_TARGET_OVERLAP: 0
- BRIDGE_OVERLAP: 1
- CONST_LEAK: 0
- NO_MATCH: 95

## BRIDGE 证据

- P01 → P09: `dev conclusion == holdout proposition part`；`((((Dvd.dvd@[0] Nat@[]) Nat.instDvd@[]) $a) $c)`

## 结论

本审计只回答“题面类型是否存在可复用目标”，不读取证明体、不调用任何推断服务。若矩阵只有 NO_MATCH，则不得以“经验复用”名义硬建库；BRIDGE 亦需何工/Qoder 人工裁定是否构成可复用子目标。
