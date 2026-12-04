# math_exp 预注册封板回执（SEALED v0.5）

> 封板时间：2026-12-03T16:03:00+08:00 ｜ 封板人：WorkBuddy（汇总/产物级验收）
> 第三方裁决：Qoder 终审 **PASS（可转 SEALED）**，2026-12-03
> 证据基准：**送审方（WorkBuddy）本机实算回灌**；Qoder 工作区无实体产物，其裁决为基于回灌证据的产物级裁决，非独立复算——此基准如实登记

---

## 1. 封板对象（正文逐字节冻结）

| 角色 | 文件 | SHA-256（全文） |
|:--|:--|:--|
| **被封预注册正文** | `PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.5.md` | `8eded2e9f37d6ac2a703044f1294bd8cdbb1813c4a026d975ee1741be2a9d1d2` |
| **复审包** | `PREREG_SEAL_CANDIDATE_v0.5_BUNDLE.zip`（15 成员） | `60897c23705d602ab2e9979b9f052111cce359d07ab6362b8b1392556d705585` |

> **正文逐字节冻结，不修改任何状态字段**（Qoder 推荐方案：被裁对象与被封对象同一，审计链最干净）。状态转档与裁决写入本回执，正文 sha 保持有效。若日后需改状态字段，须走新版本 + 双 sha 登记 + diff 证明。

## 2. 状态转档

```text
PREREG_STATUS      = SEAL_CANDIDATE v0.5  →  SEALED v0.5
SEAL_STATUS        = PENDING_QODER         →  SEALED
QODER_V0_3         = NOT_SEALED_HOLD       （历史留痕）
QODER_V0_4         = CONDITIONAL_PASS      （历史留痕）
QODER_V0_5         = PENDING_SHA_REVIEW    →  PASS
BRANCH_ATTESTATION = BRANCH_A
RUN_AUTHORIZED     = false                 ← 不变
```

**SEALED 与 RUN_AUTHORIZED 是两个独立动作。** 本次仅执行 SEALED；`run_authorized` 保持 false，理由见 §5。

## 3. 封板内容（Qoder PASS 的两条前置）

**条件(a) 行级指认 —— 满足**。`grep -nE 'check-all|check_all|allowlist|subprocess|importlib' isolation_gate.py` 零命中；断言1/3 走 `tree_manifest→diff_manifest`（:46-62 / :65-71 / :74-78 / :94-98 / :321）；断言4（:107-180）覆盖三类盲区（删除 / 共有文件内容改动 / 白名单三方比对）且不读 allowlist 快照。**BRANCH_A 确认 → B6 关闭有效**，定性为证据卫生缺陷（非门禁正确性缺陷），无需重跑自测。

**条件(b) 排除治理 —— 满足**。正文 280/288/289 行逐字落地：①3 条排除项冻结（`~/.codebuddy/local_storage`、`~/.codebuddy/logs`、`~/.workbuddy/user-d617c12a-…-personal/memory`，均 `invariant_required=false`）+ v3 全量 sha 锚定 + 跑批后禁追加 + 变更走 CR+复审；②逐 `(problem,arm,session)` 记 `before_sha256`/`after_sha256`/`changed`/`recorded_at`，落 `raw/exclusion_trace/<run_id>.json`，sha 回填 `run_manifest.rows[].exclusion_trace_sha256`，缺记录即 `EXCLUSION_TRACE_MISSING` 不得豁免；③第271行明确 `--check-all` 失败为设计预期、不作封板门。

**三条冻结措辞**（Qoder 逐字冻结）：裁1 单轮主跑不估运行级方差 / 禁显著性声明 / 禁差=噪声或差=信号归因；裁2 含平局的观察性方向 + ≥1 人工审确认 C 独过真复用案例 + 禁模型自报 + 最终确认以第二阶段为准；裁3 重跑缓冲 0.256M/1.8h + 一切辅助调用计入总上限 + 不得豁免 + 台账四项 + 如实报告实际 n。占位 `QODER-PENDING-01/02/03` 已清零。

## 4. 证据链（全部本机实算，全 64 位）

| 文件 | SHA-256 |
|:--|:--|
| `PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.5.md` | `8eded2e9f37d6ac2a703044f1294bd8cdbb1813c4a026d975ee1741be2a9d1d2` |
| `PREREG_SEAL_CANDIDATE_v0.5_BUNDLE.zip` | `60897c23705d602ab2e9979b9f052111cce359d07ab6362b8b1392556d705585` |
| `V05_BRANCH_A_ATTESTATION_20261203.md` | `493c8f253cc0e2ea1d149ede4edb4b2a39fd83399f064611f19dc06ab351ed90` |
| `EXCLUSION_MANIFEST_20261203.json` | `aac43b2c538ec31b3b432961953a42d17e193167a96a3629eb265361dcaef168` |
| `PUBLIC_PATH_ALLOWLIST_20261203.json`（v3） | `5a4112de2b7ba9c63afe62892666c3e8c90b1b03e05db0f29cd3e6bb0b71c80b` |
| `PUBLIC_PATH_ALLOWLIST_20261203_v3.json`（同 v3 副本） | `5a4112de2b7ba9c63afe62892666c3e8c90b1b03e05db0f29cd3e6bb0b71c80b` |
| `PUBLIC_PATH_ALLOWLIST_20261203_v2.json`（**RETRACTED**，证据不可复现，留证不改） | `8413fc5c94b625c882b2e11adc63fa3b99143320106a032ca44d6e2238342a66` |
| `PUBLIC_PATH_ALLOWLIST_20261203_v1.json`（**RETRACTED**，7 处 dir_sha256=null，留证不改） | `f46115ea795c14cab820507cf7cf8d1752d48bb5265072c207e91049100543b3` |
| `isolation_gate.py` | `077c1e68c3dd4b81b45cf5e785812a97bfceef2da000930e8776ea8d45b7bb49` |
| `allowlist_hash.py` | `cceae286f6a74808705f43b56b8e91005c8cc153124b6b5d10b375b3aac4f892` |
| `ISOLATION_GATE_SELFTEST.json`（18/18） | `8ba8fc29b6edc51c191533bdb41d91e3242aa5161b0dbe4a613dac0bcb2526dd` |
| `AUTH_GATE_PROBE_20261203_v2.json`（schema 合规版） | `3264a951c6effd2c400a718429afd2758e6f2d6bfed5e3cade25568fd7eb9e9d` |
| `AUTH_GATE_PROBE_20261203.json`（首版，schema 前缀误用，留证不改） | `6e0acccc32856d851326d4553cb5fcc306bddcfb4f6986197378949c51a3e181` |
| `预算裁决_方案B_20261203.md` | `71492c36bc547b94f94058b234daeda4daf94d1f6391a44e430c62c150bb5b54` |
| `changelog/CHANGELOG.md`（含 CR-20261203-002） | `369b80475198ba3daf885e8d3f8019dbbfd3b58ce0a5972b8ef827529ae264cb` |

复审包自校验：`shasum -a 256 -c SHA256SUMS` → **14/14 OK**（15 成员中 SHA256SUMS 自身不自校验，口径正确）。

## 5. run_authorized 保持 false 的理由（跑批授权前置未满足）

Qoder 裁定：**M3 逐文件清单不阻断封板、阻断跑批**。它是 `RUN_AUTHORIZED=true` 的前置，须由同一 `allowlist_hash.py` 产出（同源、不得手工补列或反向重建），落盘后回灌 `run_manifest.m3_file_manifest_sha256`。

- 生成命令：`python3 allowlist_hash.py --input PUBLIC_PATH_ALLOWLIST_20261203.json --file-manifest-out PUBLIC_PATH_FILE_MANIFEST_M3.json`
- 当前状态：**M3 清单未产出**（本件封板时 `run_authorized=false`，未预生成）。
- 故本回执按 Qoder 口径**不预留 M3 sha 字段**（避免制造"待补哈希"的悬置状态），仅注明「M3 未产出、授权前置未满足」。

**因此：pilot 一题仍不得跑。** 授权前置全部满足后（另需 P1 第3步引理提取 + kernel 泄漏探针完成并留证），方可另行授权 `run_authorized=true`。

## 6. 边界

- 本次仅转 SEALED，**未跑任何一题**、未跑 pilot、未改 prompts/verify、未重冻结、未碰 EPG 生产（`RUN.lock` 88900732… 444、台账 4 行不变）、未改 M3/M4 源码。
- 封板后任何对已封正文的改动 = 新版本 + 双 sha 登记 + diff 证明 + Qoder 复审。
- 本回执登记的证据基准为**送审方本机实算**；Qoder 未做独立复算，后续若需独立复核，以复审包为准（生成器随包交付，第三方持包即可复算）。

---

## 7. 补记（2026-12-03 17:15，append-only 不覆写）

### 7.1 复审包归档（原缺位，已补）

审核方核出：§1/§4/§6 均把 `PREREG_SEAL_CANDIDATE_v0.5_BUNDLE.zip` 列为独立复核权威依据，但该文件当时**仅存于 SCNet 私有目录**，主仓库 `math_exp/` 下只有 v0.2 与 v0.3 的 zip——私有工作区一旦清理即审计包丢失。

处置：已复制归档至 `math_exp/PREREG_SEAL_CANDIDATE_v0.5_BUNDLE.zip`，**归档副本 SHA-256 复算 = `60897c23705d602ab2e9979b9f052111cce359d07ab6362b8b1392556d705585`，与 §1 所记逐字一致**；独立解包自校验 `shasum -a 256 -c SHA256SUMS` → **14/14 OK**。主仓库现有 v0.2/v0.3/v0.5 三个复审包。

### 7.2 run_authorized 放行前置（漏列项补全，实际为 5 条非 2 条）

审核方核出 §5 仅列 2 条前置，漏记同样阻断首题开跑的项。经本机产物级核验，**漏列项属实**：

| # | 前置 | 核验现状（2026-12-03 17:15） |
|:--:|:--|:--|
| 1 | M3 逐文件清单 `PUBLIC_PATH_FILE_MANIFEST_M3.json` | 未产出（由同一 `allowlist_hash.py` 产出） |
| 2 | P1 第3步：引理提取 + 18 题 kernel 泄漏探针 | 未启动（无 `lemma_lib/` 目录） |
| **3** | **P1 重冻结链路：prompts 改写 + FREEZE.json 61→61+N 重钉 + verify.py 拆分 `disproved_verified`** | **未启动——FREEZE 仍 61 项（mtime 12-02 17:11）、`verify.py` 中 `disproved_verified`/`failed_to_prove` 零命中、`prompts/` 仍是 A/B/C 三件套（B=CoT 规划、C=对抗自检的旧版）** |
| **4** | **codebuddy 登录态** | **已具备**（15:21 `auth_success: mercyhe`，userId `d617c12a…`；无头模式须经 `~/.local/bin/codebuddy-tui` 启动脚本，禁裸调） |
| 5 | 有效留出对 ≥10（`<10` 时不出方向性结论，仅出数据并停机报批） | 由跑批数据决定 |

**口径澄清**：第 4 项（登录态）**已满足**，列此仅为开跑核查表完整性，不构成阻断；真正阻断首题的是 1、2、3、5。

**这一条正是 P1「重冻结链路」——被封预注册封的是「怎么跑」，但 C 组要注入 `{{LEMMAS}}` 就必须改 prompts/packet/verify 并重钉 FREEZE，二者不可拆开跑。** 原 §5 只列 2 条会让人误以为只差 M3 清单与引理库，实则题目本身的改造尚未开始。

**修订后开跑核查表（一次列全，替代 §5 的两条）**：
1. M3 逐文件清单已产出并回灌 `run_manifest.m3_file_manifest_sha256`；
2. P1 第3步完成：中间引理库建成 + 18 题 kernel 泄漏探针矩阵通过；
3. P1 重冻结完成：prompts/packet/verify 改造 + `verify.py` 拆分 `disproved_verified`/`failed_to_prove` + FREEZE.json 重钉（61→61+N）+ B/C 字节级 diff 断言唯一差异为 `{{LEMMAS}}`；
4. codebuddy 登录态可用（经启动脚本调用，preflight 每批次重跑）；
5. 跑批后有效留出对 ≥10，方可出方向性结论；<10 仅出数据报告并停机报批。

**第 1–3 项任一未闭合，`run_authorized` 保持 false，一题不得跑。**
