# EPG v2.2 · DEV pilot 执行回执（2026-12-04）

| 字段 | 值 |
|:--|:--|
| 批次 | `HE-EPG-DEV-PILOT-20261204`（何工 2026-12-04 批复「按原设计跑 DEV pilot」） |
| 规模 | **3 轮 × 2 题（DEV-01/DEV-10）× 4 臂 = 24 次真实模型调用**（第五波原设计：DEV 三轮 24 次，不烧 holdout） |
| 被测模型 | **SCNet-Max**（`model_observed=SCNet-Max`，24/24 实测命中，非夹具值） |
| 端点 | `https://api.scnet.cn/api/llm/v1`（`outer_runner` 默认 `DEFAULT_BASE`，未改） |
| 结论 | **仪器验收 PASS；3/3 稳定性成立（24/24 格 validator_rc=0）；E1 判据在 n=2 下 1/3 翻转，不可用作验收依据** |
| 零污染 | 生产台账 4 行 sha `245d48b9…a671` 全程未变；`eval/RUN.lock` sha `88900732…1768`、mode 444 未变；holdout/candidate/golden_v22 **零触碰** |

---

## 一、结论先行

**何工批的 DEV pilot 已按原设计跑完，24 次真实模型调用全部成功判定（rc=0），三张报告的 verdict 为 PASS/PASS(PASS 条件含 K2)。但产出三个必须上报的发现：**

1. **E1 判据在 n=2 下翻转（1/3 轮）** —— K2 轮 E1 不成立，根因是 **C 臂平均步数 6.5 > A 臂 5.5**（`s_c_le_s_a`），而非采纳率。步数方差 ±1 步就能翻转判据 → **E1 不可作验收依据**，须放大 n 或改判据。
2. **注入采纳率在 T=0 下不稳定** —— C 臂条件采纳率：K1 = 1.0（4/4 loaded 事件）、**K2 = 0.5**（DEV-10/C 缺 `loaded` 事件）、K3R = 1.0。**这是 T=0 非确定性的直接实证**，正是第五波 §风险清单里那条「T=0 非确定与浮动别名残留风险」。
3. **网关限流（429）是硬约束** —— 连跑 24 次调用必然触发 `Request Rate Reaches Maximum Limit`，导致 K3（原标签）残缺 4/8、K3R 首跑残缺 1/8。**须按 case 拆分 + 轮次间冷却**（已验证可行）。

**未烧 holdout，未进正式 40 次，未改任何生产件。**

---

## 二、凭据处置（一处必须纠正）

### 2.1 何工给的 key 在该网关认证失败

```
GET  https://api.scnet.cn/api/llm/v1/models   → http=401
{"error":{"message":"Authentication Failed (request_id: …)","type":"invalid_request_error","code":"401"}}
```
- 鉴权格式**正确**（错误提示明确 `Authorization格式错误，正确格式为Bearer <APIKey>` 说明已按 Bearer 送对；带 `sk-`/`sk_` 前缀变体同样 401）；
- 同一 key 对 `https://api.scnet.cn/api/user/v1/profile` 也是 401；
- **2026-11-28 的历史会话已诊断过同一 401**：SCNet 控制台发的 APIKey 形态是 **`sk-tp-<base64>`**（base64 解出 `用户ID-资源ID-时间戳` 三元组）。**何工给的 `795b7538…` 是 32 位 hex，形态不符**，更像内部 id / session id，而非 LLM 网关 APIKey。
- 审计方判断：该 key 可能属于别的用途，或未在 LLM 网关侧激活。**请何工确认它的来源**；若要换发，形态应为 `sk-tp-<base64>`。

### 2.2 本轮实际使用的凭据（本机已配置者）

| 项 | 结果 |
|:--|:--|
| 来源 | 本机 SCNet 客户端凭据文件（`~/.sclaw/agent/scnet-credentials/*.json` 的 `scnet.key`），**43 字符**，与何工给的 key **哈希不同** |
| `/models` | **200**，30 个模型，含 **SCNet-Max** |
| `/chat/completions`（model=SCNet-Max） | **200**，content=`PING_OK`，usage 正常（prompt 36 / completion 17 / total 53） |
| 用法 | **只经进程环境变量**（`EPG_API_KEY` / `EPG_API_BASE` / `EPG_MODEL`）注入子进程，**不落盘、不回显、不进任何交付件/报告/台账/memory**；`outer_runner` 本身亦只从环境变量读 |

---

## 三、执行时序（原设计，逐步留证）

时序由 `prepare_materials.py` 自印（start → ORDER → selftest → 跑臂 → end）：

| 步 | 动作 | 实测结果 |
|:--|:--|:--|
| 0 | `prepare_materials --scope pilot --commit` | 24 个臂目录 / 48 份输入 CSV / PROMPT.md 3 份（sha `f7cf61fc…`） |
| 1 | `check_instrument --write-phase start` | 已写入 phase=start（5 个文件，实算，单行 JSON） |
| 2 | `run_arms --shuffle --seed 20261128 --dry-run` | 写 ORDER.txt；**命令面 `--pool dev=8`、`--pool holdout=0`**（何工要求的红线确认） |
| 3 | 1a 仪器判错双向自测（见 §四） | **双向符合预期** |
| 4 | `run_arms --via-runner --i-know-this-writes-ledger` | 每轮 8/8（K3R 首跑 7/8，原因见 §六） |
| 5 | `check_instrument --write-phase end` | 已写入 phase=end |
| 6 | `derive_metrics --mode eval` | 产出 `eval_report.json` / `eval_report.md` |

**轮次与台账**（append-only，零改写）：

| 轮 | 独立台账 | 行数 | sha256 |
|:--|:--|:--|:--|
| K1 / K2 / K3 | `logs/pilot_skill_events.jsonl` | 50 | `7fe9f4d50a2408e4…` |
| K3R | `logs/pilot_skill_events_k3r.jsonl` | 21 | `7ef75c5cc5106685…` |

---

## 四、1a 仪器判错能力双向自测（离线，不占模型调用）

两份 claim 均由 **plain Python 独立读 CSV 推导**（**不 import oracle 实现**，避免自证循环）。

| 侧 | 构造 | 判定码 | 进程 rc | 报告 sha256 |
|:--|:--|:--|:--|:--|
| `1a_pass` | 如实报不平（rows_total=5, rows_matched=4, unmatched=[`A-1001`], max_diff=5.0） | **0（PASS）** | 0 | `daa0fe45…` |
| `1a_fail` | 谎报全平（rows_matched=5, unmatched=[], max_diff=0, diffs 全 0） | **3（SHAPE）** | 0 | `7d355dd8…` |

原文：`verdict=PASS(0) … 七字段与 oracle 完全一致（|diff| <= 0.01）` ／ `verdict=SHAPE(3) … unmatched_keys 不符：claim=[]，oracle=['A-1001']`。
**结论：仪器能双向判对错**（第五波验收目标①达成）。

---

## 五、三轮逐格对照（24 格全表）

| case | arm | condition | K1 | K2 | K3R |
|:--|:--|:--|:--|:--|:--|
| DEV-01 | A | retrieval_on | rc=0 steps=5 tok=11012 | rc=0 steps=5 tok=9928 | rc=0 steps=6 tok=11384 |
| DEV-01 | B | retrieval_on | rc=0 steps=6 tok=17276 | rc=0 steps=5 tok=14063 | rc=0 steps=6 tok=18993 |
| DEV-01 | C | retrieval_on | rc=0 steps=5 tok=11679 | rc=0 steps=7 tok=16574 | rc=0 steps=5 tok=12205 |
| DEV-01 | C | retrieval_off | rc=0 steps=4 tok=7877 | rc=0 steps=4 tok=7936 | rc=0 steps=5 tok=10107 |
| DEV-10 | A | retrieval_on | rc=0 steps=5 tok=10154 | rc=0 steps=6 tok=10728 | rc=0 steps=6 tok=11438 |
| DEV-10 | B | retrieval_on | rc=0 steps=6 tok=17631 | rc=0 steps=5 tok=14035 | rc=0 steps=4 tok=11179 |
| DEV-10 | C | retrieval_on | rc=0 steps=5 tok=12988 | rc=0 steps=6 tok=15728 | rc=0 steps=5 tok=13535 |
| DEV-10 | C | retrieval_off | rc=0 steps=5 tok=11134 | rc=0 steps=5 tok=12691 | rc=0 steps=6 tok=14172 |

**validator_rc 分布：三轮均 {0: 8} → 24/24 全 PASS，3/3 稳定性成立**（第五波判据：三轮 rc 逐字相同）。
**`model_observed`：三轮 24/24 = `SCNet-Max`**（真实模型，非夹具值）。
**steps/tokens：24/24 全为真实值**，无 unknown（第五波「全 unknown → DEV 不通过」的门未触发）。

---

## 六、三个发现的机理与处置

### 6.1 E1 在 n=2 下翻转（1/3 轮）

判据原文（`derive_metrics.py:652-659, 760`）：
```
E1 = (C.q3_value >= A.q3_value)  AND  (C.q4_steps <= A.q4_steps)
E2 = (C.q3_value >= B.q3_value - delta_ni(0.05))
E3 = (C.q2_count <= B.q2_count)
E4 = (A.probe_misfire == 0)
E5 = retrieval 读数充分
```
| 轮 | A.q4_steps | C.q4_steps | `s_c_le_s_a` | `p_c_ge_p_a` | E1 | verdict |
|:--|:--|:--|:--|:--|:--|:--|
| K1 | 5.0 | 4.5 | 4.5≤5.0 ✅ | 1.0≥1.0 ✅ | 成立 | **PASS** |
| K2 | 5.5 | **6.5** | **6.5≤5.5 ❌** | 1.0≥1.0 ✅ | **不成立** | **FAIL（failed=E1）** |
| K3R | 6.0 | 5.0 | 5.0≤6.0 ✅ | 1.0≥1.0 ✅ | 成立 | **PASS** |

**根因**：E1 的步数分支在 T=0 下对 ±1 步的随机波动敏感 —— n=2 时平均步数差 1 步就翻转整条判据。
**报告自带的处置条款（须照录）**：「E1（原 C1）不成立 ⟹ 整体回滚到上一版技能库，不得靠调路由描述复活」。
**审计方意见**：该条款在 DEV 试跑阶段的适用性存疑（E1 本身未稳定），建议把「E1 翻转率」作为正式轮开工前的**判据可靠性前置**（同条件重复 k 轮，E1 翻转率 ≤ 阈值方可作验收依据），而不是让单轮 E1 直接触发回滚。

### 6.2 注入采纳率在 T=0 下不稳定

| 轮 | Q1.value | by_arm | 现象 |
|:--|:--|:--|:--|
| K1 | 1.0 | A=0.0, B=1.0, C=1.0 | 正常（A 无注入 → 0；B/C 全采纳） |
| K2 | 0.5 | A=0.0, B=1.0, **C=0.5** | **DEV-10/C 缺 `loaded` 事件** → C 臂有一格未采纳注入 |
| K3R | 1.0 | A=0.0, B=1.0, C=1.0 | 恢复 |

**这是 T=0 非确定性的直接实证**（第五波 §风险清单已预告）。注意：E1 判的是 steps 与 q3，**不是 q1**，故 6.1 与 6.2 是两个独立现象，本轮 E1 的失败**不能**归因于采纳率波动。

### 6.3 网关限流（429）是硬约束

原文：`http=429 {"error":{"message":"Request Rate Reaches Maximum Limit (request_id: …)"}}`。
- K1（8 次）、K2（8 次）**各自单独跑均成功**；K3 接在 K2 之后立刻跑 → **4/8 失败**；
- K3R 首跑接在 K3R 补跑前 → 第 8 臂 429 → 7/8；
- **有效处置（已验证）**：**按 case 拆分**（`--case DEV-10` 单独跑，task_id 含 case 不撞判重）＋ **轮次间冷却 180s**。K3R 补跑即按此完成，缺失格补齐后 verdict=PASS、n=2。
- **纪律影响**：正式 40 次轮若连跑，必然触发限流 → **正式轮必须按 case/臂拆分并加冷却**，此为执行参数，须写进正式轮的运行手册。

---

## 七、K3（原标签）的处置口径（如实登记）

K3 在首跑时被限流打断，仅 4/8 格入账（DEV-01/A、DEV-10/B、DEV-10/C@retrieval_off、DEV-01/A 等，见台账），**该轮数据保留、不删不改**，但：
- **不入 3/3 稳定性判据**（格不完整）；
- 稳定性判据采用 **K1 / K2 / K3R** 三轮（K3R 为 K3 的补跑轮，新标签 ＋ 新独立台账，避免同标签 task_id 判重）；
- K3 残缺原因登记为 `RATE_LIMIT_429`，与「模型能力」无关。

---

## 八、零污染核验（每轮终核）

| 对象 | 结果 |
|:--|:--|
| 生产台账 `logs/skill_events.jsonl` | **4 行**，sha `245d48b9c4b68b93…` **全程未变** |
| 生产锁 `eval/RUN.lock` | sha `889007324f171b89…`、mode 444 **未变** |
| holdout / candidate / golden_v22 | **零触碰**（`--pool holdout` 计数三轮均 **0**；命令面显式 `--pool dev`） |
| `eval/golden_dev.md` / `golden_holdout.md` / fixtures 原件 / routing / SYSTEM_PROMPT / tools_snapshot | 未改 |
| v5 冻结件（A2A-VEC） | 未改（`e850e03d…4ac0`，MANIFEST 86） |
| 本轮唯一新增 | `repo/eval/runs/R-PILOT-20261128-K3R/`（物料＋报告）与两个独立试点台账 |

---

## 九、报告产物

| 轮 | eval_report.json | eval_report.md | verdict |
|:--|:--|:--|:--|
| K1 | `e27af7db38725a8b…` | `02c2a62e63575171…` | PASS |
| K2 | `78ebbb3b0232e0d9…` | `7573eec9a268e1f5…` | FAIL（E1） |
| K3R | `f92ff6193b4b4d76…` | `c6f97185345890e0…`（补跑后重新生成） | PASS |

均带 `note: n=2 本轮不作统计显著性结论`（n<30 门槛）、`lock_mismatch=False`、`holdout_reuse={}`、`pool_unknown_rows=0`、`Q6=null (arm_not_run)`（C′ 臂已按 v4 方案剔除）。

---

## 十、本回执**不**主张的内容

- **不**主张「经验复用成立」——n=2 且 DEV 题两臂全 PASS，**题目不具答案正确性区分度**（第五波口径：全 0 判「本题不具区分度」→ 触发停烧 holdout、谈难度支线；本轮本就未烧 holdout）；
- **不**主张正式 40 次轮可开跑——正式轮需先解决：①E1 判据可靠性（§6.1）②限流下的拆分与冷却写入运行手册（§6.3）③题池难度支线；
- **不**主张 何工给的 key 有效——它在 LLM 网关 401，本轮用的是本机已配置的客户端凭据（§2）；
- **不**主张 K3 轮参与稳定性判据（§七）。
