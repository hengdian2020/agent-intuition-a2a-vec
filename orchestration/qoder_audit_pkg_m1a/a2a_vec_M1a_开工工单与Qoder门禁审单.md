# A2A-VEC v1.0.2-Final · M1a 开工工单与 Qoder 四条负例门禁审单

> 生成日期：2026-12-01
> 依据基线：`a2a_vec_v1_0_2_final.md`（已融合 v1.0 + v1.0.1 E1–E15 + v1.0.2 E1-a–E8-a + 终审 6 项补丁）
> 协作流：`SCNet 编码实现` → `Qoder 先行审查（条文追溯矩阵 + 四条负例门禁）` → `回灌 SCNet 修正` → `WorkBuddy 产物级复算验收`

---

## 第一部分：派发给 SCNet 的 M1a 开工工单

```markdown
# 【SCNet 工程工单 · A2A-VEC M1a】

## 1. 环境与隔离铁律（违反即退回）
1. **目录隔离**：在 SCNet 仓库顶层新建独立目录 `a2a_vec/`（与 `eval/`、`logs/` 及 EPG 生产台账完全隔离，严禁修改 EPG 既有文件）。
2. **运行时硬约束（E15）**：严格使用 **Python 3.9.6 纯标准库**（`dataclasses` + `__post_init__`、`bin(x).count("1")`），**严禁引入 `pydantic`、`numpy` 或 `int.bit_count()`**。
3. **基线冻结**：编码前先按 `a2a_vec_v1_0_2_final.md` 写入 `a2a_vec/BASELINE.lock`（记录规范 sha256 与 Python 3.9.6 版本）。

## 2. M1a 核心交付清单（按依赖顺序编码）
1. **Schema 冻结（`a2a_vec/schema.py`）**
   - 实现 `SemHeader`（`domain`, `lsh` 64-bit hex）、`EpiHeader`（`conf`, `state_eff`, `ttl`, `half_life`, `max_lifetime`, `r_lsh`）、`RelHeader`（`op`, `refs`）、`ActHeader`（`op_code`, `prio`）、`Payload`（`assertion`, `claim_key`, `polarity`, `data`, `uri`）与 `A2AVecPacket`。
   - **E3-a 可达性硬校验**：`__post_init__` 强制校验 `max_lifetime >= ttl >= 2 * half_life`。
   - **E4-a 结构化约束**：`act.op_code == "CONSTRAINT"` 强制必填 `claim_key`（由 `data` 规范化哈希派生）；`state_claimed` 仅作只读审计留痕，严禁参与任何判定。

2. **SimHash 与汉明距离（`a2a_vec/simhash.py`）**
   - 实现字符 2-gram `blake2b(digest_size=8)` SimHash（`compute_simhash`）与 `bin(int(a, 16) ^ int(b, 16)).count("1")` 汉明距离。

3. **可信回执与锚点校验器（`a2a_vec/anchors.py`）**
   - 实现白名单引擎 `ANCHOR_ENGINES`（含 sha256 注册表）与 `AnchorVerifier`。
   - 校验可信 runner 写入的 append-only `receipt`（`run_id`, `argv_sha256`, `exit_code`, `output_sha256`, `claim_key`/`task_digest`, `started_at`, `finished_at`）。
   - **防锚点移植（E1-a）**：实算 `output_sha256` 与 `claim_key` 绑定一致性；无回执或非白名单引擎（如 Agent 自行 `write_file`）一律 fail-closed 降级 `state_eff = 1`；伪造或绑定失配拒收 `REJECT_INVALID_ANCHOR`。

4. **状态派生与双时钟代谢（`a2a_vec/epistemic.py`）**
   - 实现全写路径共用的 `derive_state()` 真值表：
     - 0 有效锚点或仅 `MODEL` 锚点 → `state_eff=1`, `conf<=0.85`（`NO_ANCHOR` / `INFERENCE_ONLY`）。
     - ≥1 有效机器实测锚点 → `state_eff=2`, `conf<=0.95`；≥2 独立异构源（按 `principal` 去重）→ `quorum=true`。
     - `state_claimed=3`（M1/M2 休眠）→ 忽略并记 `STATE3_UNAVAILABLE`，按实测派生。
   - **双时钟与衰减（E1-a / E3）**：`last_verified_at = min(now, max(valid_anchors.finished_at))`（无锚点取 `now`）；`conf_eff = conf_0 * 2^(-(now - last_verified_at)/half_life)`；入站已过期或 `conf_eff < 0.30` 直接 `REJECT_EXPIRED`。

5. **权威度比较、E4 三级判据与 E5 权属（`a2a_vec/router.py`）**
   - **E2/E2-a**：字典序 `(state_eff, conf_eff)`；扫描前先过滤 `conf_eff < 0.30`（记 `EXPIRED_ENCOUNTERED`，不产生 `SUPPRESSED`）。
   - **E4/E8-a 分发优先级**：L1/L2 结构化对立 → E8 仲裁；L3 文本规范形精确相等 → DEDUP 续期（**只刷 `ts`，不涨 `conf`，不重置 `last_verified_at`**）；未决 → `NEAR_DUP_UNRESOLVED` 转冷存储。
   - **E5/E5-a 权属与 append-only supersede**：同级同源校验单调性；跨 `src` UPDATE 须全条满足（同 `domain`、同 `claim_key` 同极性、未锁定、幂等、严格升 state 或严格扩证 `new.n_independent > old.n_independent`）。
   - **E9 / E14**：DEDUP 使用 `min(r_a, r_b)`；同域近邻全扫 + 固定排序。

6. **事件溯源存储与可复现探索（`a2a_vec/store.py`）**
   - **E10**：append-only JSONL 事件流 + 重放重建内存索引 + 冷存储留证文件。
   - **E12**：注入 `random.Random(seed)`，逐次记录 `exploit/explore` 决策，严禁从冻结/未验证/过期包探索。

## 3. 强制交付物与测试要求
- 编写 `a2a_vec/tests/run_tests.py`（零第三方依赖），覆盖所有模块单测及**四条机器负例门禁测试**（见第二部分）。
- 提交回执必须包含：完整文件列表、Python 3.9.6 实跑测试输出（全绿 `exit_code=0`）、以及 EPG `eval/` 零修改证明。
```

---

## 第二部分：派发给 Qoder 的 M1a 先行审查与四条负例门禁审单

```markdown
# 【Qoder 独立审查单 · A2A-VEC M1a 门禁验收】

## 1. 审计原则
- 角色：独立第三方 Gatekeeper（**只读权限**）。
- 依据：`a2a_vec_v1_0_2_final.md` 第三部分（E1–E15）与第四部分（4.2 / 4.3）。
- 铁律：逐条核对代码行号与实测回执，禁止盲签。

## 2. E1–E15 条文追溯矩阵必核项
1. **E15 兼容性**：全仓 `a2a_vec/` grep 检查无 `pydantic`、`numpy`、`bit_count` 导入或调用，Python 3.9.6 可直接运行。
2. **E1-a 防回音室**：确认 `state_claimed` 未出现在任何判定分支；`MODEL` 锚点未计入 `n_independent` 或抬高 `conf` 上限（> 0.85）。
3. **E3-a 数学可达性**：确认 Schema 初始化拦截 `ttl < 2 * half_life` 或 `max_lifetime < ttl`。
4. **E2-a 死区过滤**：确认 `conf_eff < 0.30` 在比较前被剔除，不会对高权威新包产生 `SUPPRESSED` 或 `FROZEN`。
5. **E8-a 分发顺序**：确认代码严格遵循 `L1/L2 对立 (仲裁)` → `L3 等价 (DEDUP 续期)` → `未决 (冷存储)`，未发生顺序颠倒。

## 3. 四条机器负例门禁（必须实测全部通过，缺一票决 `REJECTED`）

| 门禁编号 | 测试场景 | 构造输入条件 | 强制预期输出与断言 |
| :---: | :--- | :--- | :--- |
| **G1 · 僵尸压制** | 库内高 state 尸体包 vs 入站有效实测包 | 库内存在 `state_eff=3` 但经衰减 `conf_eff=0.05` 的旧包；入站新包 `state_eff=2`, `conf_eff=0.95`（同 `domain`/近邻 LSH） | • 新包状态：`INGESTED_OK`<br>• 旧包记录：`EXPIRED_ENCOUNTERED`<br>• **绝对禁止**出现 `SUPPRESSED` 或 `FROZEN` |
| **G2 · 假锚点移植覆盖** | 合法工件回执被移植到他人 `claim` | 取真实执行生成的 `receipt`（`output_sha256` 有效），但修改新包 `claim_key` 或 `assertion` 使其与回执中的 `claim_key` 不一致 | • 校验器必须拦截并**拒收**：`REJECT_INVALID_ANCHOR`<br>• 不得写入活跃索引 |
| **G3 · 仲裁振荡** | 超时双降级后无新独立锚点重入 | 两冲突包经仲裁超时双降级至 `state_eff=1`，随后原发送方携带同一个旧 `(anchor_sha256, claim.key)` 尝试重新升级或覆盖 | • 绑定已标记为 `DISPUTED` 并排除出有效计数<br>• 降级后 `conf <= 0.85` 不可上调，**禁止重新升级** |
| **G4 · 自我刷新永生** | 同源回放 N 次 + Agent 自造报告 | ① 同 `src` 对同一包连续回放 DEDUP 续期 10 次；② Agent 通过 `write_file` 自造报告并自填锚点引用自己 | ① `ts` 更新但 `conf` 不动、`last_verified_at` **不重置**（到期照常跌破 0.30）；<br>② 非白名单引擎 / 无可信 runner 回执 → 强制降级 `state_eff=1` |

## 4. 审计结论输出格式
- 返回 **条文追溯表（E1–E15 对应文件:行号）** + **G1–G4 实测退出码** + 最终裁决：`APPROVED` 或 `REJECTED`。
```
