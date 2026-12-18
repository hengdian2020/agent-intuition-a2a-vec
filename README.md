# AI直觉培养 — 项目导航

> 工程级实验「Agent 经验复用与外部治理中间件」。检验在 coding agent 上叠加外部治理规范（A2A-VEC）＋经验复用＋换载体判定，能否带来**可复现**的能力提升。
> 证据纪律：L1 本机独立复算 / L2 回执＋抽查 / L3 自报不得放行；全程 append-only 台账 ＋ SHA 基线（`MANIFEST_SHA256_20261204.txt`）。

---

## 1. 项目状态：S5 大满贯收官

| 阶段 | EPG E1 | 工程证据链 | M3/M4 毕业 |
|:--|:--|:--|:--|
| S4（`golden_v22` / SCNet-Max） | FAIL | CONDITIONAL_PASS | REJECTED |
| S5-A（`golden_v22` / space-bunny） | **PASS** | CONDITIONAL_PASS | REJECTED（仅样本/explore） |
| **S5-B**（`golden_s5b` / space-bunny） | **PASS** | **CONDITIONAL_PASS** | **ELIGIBLE_PASS** 🏆 |

**核心科学结论**（两轮独立盲审交叉印证）：S5-B 80/80 槽，`graduation_eligible=true`、`blocking_reasons=[]`、7 项 M3 指标 + P95 全非 null、`explore_guard contaminated=0`、E1 五规则全 true；C 臂以更低成本（12.0 步 / 5.49 万 tokens）达到与 A 臂相同通过率。

> ⚠️ **跨批不可比**：S4/S5-A/S3/T3-7/dev 40 格跨批不可比，仅各阶段内部四臂（`A@on/B@on/C@on/C@retrieval_off`）同模型严格对照。所有结论如实保留，未调路由复活、未伪造数据。

---

## 2. 核心入口（终版证据）

| 类别 | 文件 |
|:--|:--|
| 封板纪要 | `S4_正式封板归档纪要_20261217.md`、`S5-A_E1翻盘里程碑封板纪要_20261218.md` |
| S5-B 独立复核 | `S5-B_SpaceBunny_80槽_WorkBuddy独立复核报告_20261218.md` |
| S5-B 盲审 | `S5-B_SpaceBunny_80槽_Qoder第三方独立盲审报告_20261218.md` |
| 项目全景 | `AI直觉培养_项目全景图_S4封板_20261217.png`、`AI直觉培养_项目全景图_S5封板_20261218.png` |
| 全景演示 | `AI直觉培养_项目全景演示_S4封板_20261217.html`、`AI直觉培养_项目全景演示_S5封板_20261218.html` |
| 总台账 / 计划书 | `最终状态台账与待决清单_20261204.md`、`项目开发计划书_20261204.md`、`PATHS.md` |

---

## 3. 目录结构

```
Agent直觉培养/
├── a2a_vec/                  # Python 源码包（m3 指标/记录加载/路径溯源）
├── A2A-VEC/                  # 规范文档 + scripts/（S5 harness）+ skills_s5/（精简技能包）
├── EPG_RUN_LOGS/             # 跑批台账（*.jsonl）、正式报告、watchdog 日志
├── ops/                      # 运维配置
├── archive/                  # 归档：legacy_zips/ logs/ docs_drafts/ docs_patrols/ 历史备份
├── deliverables/             # 交付件
├── orchestration/            # 调度编排
├── math_exp/                 # 复算/阈值推导/巡检脚本
├── v2_2_fixtures/            # v2.2 题池 fixtures
├── tri_agent_mcp.py          # 三端调度 MCP（SCNet/Qoder/WorkBuddy）
├── gen_manifest_sha256.py    # SHA 基线生成器（--verify 复算）
├── check_path_confusion.py   # 路径混淆持续检测
└── MANIFEST_SHA256_20261204.txt  # 完整性基线（含生产侧 ~/.sclaw/agent_sop 绝对路径条目）
```

---

## 4. 一键验证

```bash
cd /Users/apple/Desktop/Agent直觉培养
# ① SHA 基线复算（应 100% 一致）
python3 gen_manifest_sha256.py --verify MANIFEST_SHA256_20261204.txt
# ② 路径混淆检测（应 PASS）
python3 check_path_confusion.py
# ③ 回归测试（应 84/269 全绿）
python3 a2a_vec/tests/run_tests.py
python3 -m unittest a2a_vec.tests.test_m4a
```

---

## 5. 红线纪律

- **Git**：双 commit（源码/文档先于基线）、禁 `amend`/`rebase`/`reset --hard`、禁 `git add -A`、源码 sha 早于基线 sha。
- **冻结资产**：`RUN.lock`(444)、`golden_v22`/`golden_s5b`、holdout、v5 冻结件、生产台账 `245d48b9…` —— 绝不触碰。
- **凭据**：只经进程环境变量注入，不落盘、不回显、不进仓库。
- **隔离**：S4/S5 跑批期间不写 `.workbuddy/`（防 `ISOLATION_GUARD_FAILED`）。
- **可复现**：`--verify` 100% 是每次整理/提交后的硬门槛。
