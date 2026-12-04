# A2A-VEC M4 只读审计快照（2026-12-03）

> 状态：**READ-ONLY SNAPSHOT / C1 映射补充完成 / C2–C5 未闭合 / 不宣称 M4 PASS**
> 目的：给 Qoder 首次实物审计提供可读、可复算、不可变副本；不修改 M3 封板件，不跑测试，不碰 EPG。

## 包内结构

```
snapshot/                      # 原样 cp -p 复制
  a2a_vec_v1_0_2_final.md
  a2a_vec/                     # M3 代码、依赖、运行日志、锁、calibration
  A2A-VEC/M3封板回执_20261203.md
  math_exp/dev_proofs/         # 8 份 dev 证明、index、receipt、verify
  math_exp/problems/dev/       # 8 道 dev 题面/meta，用于手交侧车题面 sha
TEST_MAP.md                    # C1 13↔24 快照补充映射
N_MAP.md                       # N1–N17 映射
RUN_RECORD.md                  # 唯一 canonical 71/71 记录
HANDOVER_SIDECAR.json          # 8 行交接侧车（题面 sha/Lean rc/求解耗时）
GAPS.md                        # 未闭合项，禁止把快照当 PASS
MANIFEST.sha256                # 脚本实算，全包文件哈希
SNAPSHOT.sha256                # manifest 自身哈希
ENVIRONMENT.txt                # 生成环境
```

## 已做

- C1：13 条 ↔ 24 条测试静态全映射（补充任务卡缺的 2 条）；N1–N17 全映射。
- 71/71：指认 `M3_RESULT.log` 为唯一 canonical（0.123s）；回执 0.060s 保留为非 canonical。
- 交接侧车：8 行题面 sha、Lean rc、verify 耗时、proof sha、axioms、session id。

## 未做 / 不得声称

- 未重跑 71 测试；未改 `M3_TASK_CARD.md` 原件（原件仍 22/24）。
- C2/C3/C4 未闭合；C5 由 Qoder 首次实物审计。
- `solve_elapsed_s` 未测，侧车中为 `null`；不得用 `verify_elapsed_s` 冒充。
- 快照不是 M4 任务卡，不构成 M4 GATE PASS。
