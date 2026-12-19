Skipped invalid MCP server "fbs-connector": type: Invalid option: expected one of "stdio"|"sse"|"http"|"ws"|"streamable-http"
VERDICT: BLOCK_S7B
SUMMARY: S7-1 卫生项、校准集隔离与 S7-0 探针产物基本真实一致，但“真实两阶段 S1/S2 路由”未实际接入路由器且存在硬编码证据，ShadowAuditor 冲突闭环在 S7-B 多分歧场景下会崩溃或被 M3 拒收，必须先修复后再开跑 600 槽。

## P0（阻塞）

1. **S1/S2 路由并非真实路由，`bypass` 来自固定种子分层而非路由器命中**
   - `A2A-VEC/scripts/s7_router_engine.py:158-168` 只对 3 个 seed packet 调用 `router.ingest()`；全仓检索未发现 S7 路径调用 `A2AVecRouter.query()` / `query_many()`。
   - `A2A-VEC/scripts/run_s7_unconditional.py:828-829` 中 `mode = strata_map[cid]`、`bypass = True if mode == "exploit" else False`，`mode` 仅由 `assign_strata()` 的固定种子抽样决定，与题面 SimHash、`domain` 路由查询、packet 命中无关。
   - 因此所谓“两阶段 S1/S2”实际是事后把 C 臂称为 S1、B 臂称为 S2；`tokens_hybrid` 恒取 C、`tokens_sys2_only` 恒取 B，也不是按路由结果执行 S1 或 S1+S2 的实际 token 账。S7-B 即使跑完 600 槽，也不是对真实路由器的验证。

2. **ShadowAuditor 冲突闭环在 S7-B 同包多分歧时会直接破坏探针**
   - seed packet 初始 `conf=0.85`、`r_lsh=16`。`a2a_vec/contradict.py:283-295` 中 CONTRADICT 的 factor 为 `1 - 0.5*1.0*0.95 = 0.525`：
     - 第 1 次 explore 分歧：`conf 0.85 -> 0.44625`，`r_lsh 16 -> 14`；
     - 第 2 次同包 explore 分歧：`conf 0.44625 -> 0.23428 < 0.30`，packet 死亡。
   - 第 2 条分歧记录在 `record_review()` 之后才采集 `packet_conf_eff`，因此记录为 `0.234 < 0.30`，会被 `a2a_vec/m3/metrics.py:247-265,348-365` 以 `EXPLORE_SOURCE_VIOLATION` 拒绝，`finalize` 失败。
   - 之后同包任一 explore 请求会在 `a2a_vec/m3/shadow_audit.py:154-158` 抛出未捕获的 `REVIEW_WITHOUT_SHADOW_SAMPLE`（`observe()` 因 packet 已 dead 返回 `sampled=False`）。
   - `config_audit` 与 `cross_domain_ood` 共用 `s7-pkt-skill-003`（`s7_router_engine.py:59-64`），S7-B 中该包对应 16 条 explore（两域各 8 条），月结/代码包各 8 条。只要同一包域出现 ≥2 次 explore 分歧，S7-B `finalize` 就会失败。S7-0 4 题全部分歧为 0，未覆盖此路径。

3. **Experience 的 gate/catalog 证据是自写硬编码，不是真实 paired 证据**
   - `A2A-VEC/scripts/s7_router_engine.py:329-335` 直接把 `Q01/Q02/Q04` 写成固定 `1 0 1 0`，随后用自写内容的 sha 作为 `gate_sha256`、自写 catalog 的 sha 作为 `cat_pin`，再交给 `Experience`（`a2a_vec/api.py:71-90`）校验通过。
   - seed packet 的 receipt（`s7_router_engine.py:81-99`）也是 `run_id="s7-seed-*"`、`output_sha256=digest` 的自签收据，`DEFAULT_ANCHOR_ENGINES` 值为占位串 `sha256_check_claim_v1_registered`。
   - 这不是运行时真实执行 base/ref 测试产生的 gate 证据，属于“自签自验 + 硬编码通过行”，不满足“无硬编码伪造”。

4. **`acceptance_thresholds_applied_in_s7_gate: true` 是硬编码声明，S7 gate 未实际计算**
   - `run_s7_unconditional.py:1051-1052` 直接写死 `acceptance_thresholds_applied_in_s7_gate: True`；但 `finalize()` 不检查 `S7_RUN.lock` 的 `pre_registered_s7_gate` 条件（`tcr_c_vs_b_gt=0.0`、`negative_migration_monthly_floor_pp=-2.0`、`m3_graduation_eligible_required` 等），返回码只取决于 `scan_records` 扫描结果 (`delivery_verify_rc`)。
   - 因此即使 TCR<=0 或负迁移不达标，`finalize` 仍可能返回 0 且报告宣称 S7 gate 已应用阈值。需要把预注册条件实际编码为 gate 判定并在不满足时返回非零；若阈值由外部人工 gate 执行，应把该字段置为 `false`/`external_only`。

## P1（重要）

1. **校准头接近退化，真实负样本为 0**
   - `fit_s7_calibration.py:149-185` 使用 S6-A-v3 非 `config_audit` 的 30 条真实样本，但 `empirical_acc=1.0`，即 30 条全是正样本；仅加 3 条手工合成先验负样本（注释仍写“2 条”，第 178 行），且不做特征标准化。
   - `s7_calibration.json` 训练集预测区间仅 `0.949613–0.952497`、`std_pred=0.000791`，S7-0 的 4 个 `s1_conf`（0.885511–0.952812）虽数值不同，但模型对错误样本的区分/校准能力未被真实负例验证。S7-B 上 ECE 很可能主要由约 0.95 的常数基线支配；需要补充真实失败样本或明确的校准局限声明。

2. **运行时 SimHash LSH 检测器虽真实计算，但语义不是路由矛盾检测**
   - `s7_router_engine.py:260-265` 直接对 C/B 产物全文（或 fallback 文本）做 SimHash，以 `hamming_distance > 16` 当作 `lsh_caught`；它没有对 packet 的 `sem.lsh` 做 E9 查询，也不检验 claim_key/polarity 关系。
   - 对小型 JSON/Python 文件，全文 64-bit SimHash 距离 >16 容易由普通格式/内容差异触发，而 `actual_contradiction` 又只是 `c_rc == 0` 与 `b_rc == 0` 的布尔差异；ICR 分子分母的语义效度不足。建议改为基于 packet/claim 层的 LSH 或结构化裁决差异，并补充固定向量测试。

3. **`packet_expired` 字段硬编码为 `False` 且 OOD 共用配置包域码不一致**
   - `s7_router_engine.py:287` 固定 `packet_expired: False`，未按 `is_dead()`/`is_hard_expired()` 依据 TTL、half_life、`last_verified_at` 实算。虽然 TTL 60 天使当前同日探针结果碰巧为 false，但 resume/长跑后会成为伪 provenance。
   - `cross_domain_ood` 的 `DOMAIN_CODES` 是 `(30,302)`，但 `DOMAIN_TO_PACKET_ID` 指向域码为 `(30,301)` 的 `s7-pkt-skill-003`，域码不一致。

4. **5% shadow 采样契约与实现不一致**
   - 模块文档声称 5% shadow auditing，但 `S7RouterEngine` 以 `p_shadow=1.0` 运行 (`s7_router_engine.py:170-177`)，且 explore 分支由 `assign_strata()` 固定抽 25%（S7-B 每域 8/30，共 32/120=26.7%）；`rand_val` 只是被记录，实际对 explore 请求恒采样。若设计就是固定 25% explore 分层审计，应同步修改文档与字段口径；否则应实现真正的 5% 概率抽样。

5. **S7-B 的 ICR 分母与 self-test 无法证明可毕业**
   - 样本量结构本身满足要求：S7-B 规划 `explore=32/30`、`exploit=88/30`，每域 30、每问题类 30。
   - 但 ICR 真实分母仍取决于 120 题中 `s1_correct != s2_correct` 的实际出现次数；若为 0，ICR 诚实为 null 且 M3 以 `ZERO_DENOMINATOR:overall:ICR` 阻塞，S7-B 无法毕业。
   - `self_test()` 仅在 `i % 47 == 0` 时人为把 C 臂 rc 置 1，既不能代表真实分歧率，也因槽位排列/explore 分层可能完全没有覆盖 ShadowAuditor 冲突分支；它断言 `graduation_eligible=True` 只证明合成流水线可跑通，不是 S7-B 风险证明。开跑前应用真实历史分歧统计或小规模 dry-run 验证冲突路径和 ICR 分母分布。

6. **S7-0 中 S1/S2 实测与报告只覆盖“无冲突”路径**
   - S7-0 的 4 条记录 `actual_contradiction=false`、`lsh_caught=false`，ShadowAuditor 只走了 `agree=True` 的 `AGREE_NO_MUTATION` 分支，CONTRADICT 闭环从未在真实探针中触发；当前 probe 通过不能代表冲突闭环可用。

## P2（建议）

1. C′ 占位文件虽逐字节等长，但 `cprime_placeholder.md` 出现重复标题段并截断在 `cross-platform ou`，其余占位也截断在词中（`separato`、`temporary s`）；建议在保持等字节前提下修正为自然完整的等长文本。
2. `fit_s7_calibration.py:178` 注释写“2 条受控弱信号先验样本”，实际 `prior_xs`/`prior_ys` 为 3 条，修正注释。
3. `skill_003_config_audit.md` 第 2-3 条写“按 meta 的 ...”，尽管题面不含 `meta.json` 路径且实际无文件读取，仍可能误导模型寻找 meta 来源，可改为“按题面口径”。
4. 工作区存在 126 字节的未跟踪文件 `S7-0_SpaceBunny_20槽_Qoder仪器专项盲审报告_20261219.md`，内容实际是一行 MCP 错误 `Skipped invalid MCP server "fbs-connector"...`，不是审计报告；建议清理或覆盖，避免误认作交付物（本次只读未改动）。
5. `ShadowAuditor.record_review()` 的同意分支 `before = _snapshot(...); after = _snapshot(...)` 连续取两次，属于平凡自比，建议改为跨调用保存基线或至少验证时间/哈希无变化，使“零变更”证据更可审计。
6. 审计环境限制了 `shasum/python3` 执行，未能独立二次重算 lock/calibration/script 的 SHA-256；已直接核对文件内容、mode 444、原 `eval/RUN.lock` 内容未篡改，并交叉检查 `S7_RUN.lock`/`delivery_manifest`/ledger 中记录的哈希字段自洽。

## 已核验通过项

- **S7-1 卫生**：`A2A-VEC/skills_s7/` 无 `meta.json`；`skill_002_code_repair.md` 无 Bash/隐藏单测冲突；三组 C′ 占位字节数严格相等：月结 1371/1371、代码 624/624、配置 630/630；20 槽所有 requests/stdout 零 `meta.json`；B 臂请求无 `skills/` 悬空指引；config/OOD 请求显式包含 `violations: string[]`；`boundary_id` 实测为动态生成的 `S7-golden_s6b-20261219`。
- **锁定与原始锁**：`A2A-VEC/S7_RUN.lock` mode 444；`/Users/apple/.sclaw/workspace/agent_sop/eval/RUN.lock` 仍为 mode 444 且内容保持 S6-B graduation 锁未改。
- **校准集隔离**：`fit_s7_calibration.py` 只读取 `S6-A-v3-20261218-crossdomain`，排除 `config_audit`，使用 30 条 ID 为 `S6C/S6M/S6O-01..10`，与 `golden_s6b` 120 条 ID 前缀零重叠；`validator_rc` 仅作为训练标签 `ys`，未进入特征向量。
- **S7-0 探针**：20/20 个 `run_manifest.json` 均为 `exit_code=0`、`timed_out=false`、`isolation_ok=true`、`escape_ok=true`、`bounds_ok=true`，无 `escapes`/`bounds_violations`；20 条 validator 全为 `validator_rc=0`，`config_audit` 无 rc2；exploit=2、explore=2 均真实非空；`s1_conf` 为四个非退化值（0.885511、0.951114、0.951289、0.952812）；ECE 为实际计算值 0.0648185；ICR 因 4 题 `actual_contradiction=false` 而诚实为 null，且 M3 正确给出 `ZERO_DENOMINATOR:overall:ICR` 阻塞；`shadow_audit_log.jsonl` 2 条 explore 记录带真实 `observe/review` 回执，`a2a_audit` SQLite 头与 1 条哈希链台账存在且与报告一致。

结论：当前证据足以证明 S7-0 20 槽探针跑通、S7-1 卫生清零完成和校准集来源干净，但不足以支持启动 S7-B；需先关闭上述 P0（特别是真实路由接入、ShadowAuditor 多冲突稳定性、去除自签硬编码 evidence 与真实 S7 gate 判定）后再复跑审计。 (只读审计，未修改任何文件。)
