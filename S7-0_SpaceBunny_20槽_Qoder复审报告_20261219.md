Skipped invalid MCP server "fbs-connector": type: Invalid option: expected one of "stdio"|"sse"|"http"|"ws"|"streamable-http"
VERDICT: BLOCK_S7B
SUMMARY: P0-1 路由调用与记账、P0-2 决策时 provenance/隔离快照、P0-4 部分 gate 机制已落地，但“同包 5 连冲突”自测未真正累积冲突、探针目录仍遗留硬编码 GATE_SUMMARY.tsv/Q01-Q04、seed 收据仍为自签、报告缺少顶层 s7_gate_passed 且 gate 未独立实算 min_samples_*，同时 S7-0 是旧锁/旧 skill 跑完后用新锁重算的混合溯源，尚不能放行 S7-B。

## P0-1：路由接入与 tokens_hybrid 记账 —— 基本通过，但路由语义仍偏弱

- 通过：`A2A-VEC/scripts/s7_router_engine.py:312-315` 每题创建隔离路由器并真实调用 `case_router.query(dcode, str(query_lsh), self.now)`；`route_and_evaluate()` 在 `:390-411` 产出 `router_hits_count`、`route_decision`、`query_lsh` 等字段。探针 `shadow_audit_log.jsonl:1-4` 四条均记录 `router_hits_count=1` 及对应 `route_decision`。
- 通过：`A2A-VEC/scripts/run_s7_unconditional.py:848-850` 按真实 `bypass` 记账：`tokens_hybrid = c_tokens if bypass else b_tokens`。`source.jsonl:1-4` 与探针一致：config `45780`=C（B `44602`）、code `41713`=C（B `42659`）、monthly `45449`=B（C `44507`）、OOD `45536`=B（C `65415`）。
- 保留意见：`query_lsh` 由 `DOMAIN_ROUTING_SIGNATURE[domain] + task_class` 生成（`s7_router_engine.py:310`），与 packet 指纹同源，不读取真实题面；4/4 探针必然命中，`SYSTEM2_MISS` 路径未验证。命中时 `bypass` 仍等价于“非 explore 固定分层”（`:342-353`），路由器尚未承担真正的置信度路由决策。

## P0-2：决策时 provenance、隔离快照、5 连冲突自测 —— 部分失败

- 通过：`s7_router_engine.py:317-339` 在 `record_review()` 前采集 `packet_status/state_eff/conf_eff/packet_expired`；`:312-314` 每题使用独立 `_make_fresh_router()`；`:366-386` 真实执行 `observe()+record_review()`。探针 `shadow_audit_log.jsonl:3-4` 记录决策值 `packet_conf_eff=0.85`、`packet_status=ACTIVE`、`packet_expired=false`。
- 失败：“同包 5 连冲突零崩溃自测”并未测试累积冲突。`run_s7_unconditional.py:1375-1390` 循环 5 次调用 `route_and_evaluate()`，而该方法每次在 `s7_router_engine.py:313` 新建路由器快照，因此每轮都只是从初始 `conf=0.85` 执行一次冲突，并断言每轮 `packet_conf_eff >= 0.80`、`delta_r_lsh == -2`。它没有验证同一 packet 经历 `0.85 -> 0.44625 -> dead` 的第二次及后续冲突；真正的 `ShadowAuditor` 累积路径仍保持原行为。自测名称与实际覆盖不符。

## P0-3：删除硬编码 GATE/Q、真实校验器注册、SQLite 哈希链 —— 部分失败

- 源码通过：S7 脚本中仅在注释出现 `GATE_SUMMARY/Q01-Q04`，无 `Experience` 或旧硬编码写入路径；`_real_checker_engines()` (`s7_router_engine.py:93-101`) 实际计算 `check_claim.py`、`check_code.py`、`check_config.py` 文件 SHA-256；`persist_audit()` (`:423-456`) 使用 `open_store(sqlite)` 执行 `append_many()` 与 `verify()`，报告记录 4 条 ChainRecord。
- 失败 1（磁盘残留）：`S7-0-20261219-probe/a2a_audit/GATE_SUMMARY.tsv` 仍存在（mtime 08:44），内容仍是硬编码 `Q01/Q02/Q04`；同目录 `s7_catalog.json` 也残留旧版硬编码 catalog，且含旧 `skill_003` 的“按 meta 的…”文案。两者均未被 `delivery_manifest.json` 收录，但仍在交付目录中，因此不能声称“彻底删除”。
- 失败 2（仍是自签收据）：`s7_router_engine.py:148-160` 的 seed packet receipt 仍为 `run_id="s7-sealed-*"`、`argv_sha256=output_sha256=skill digest`、`exit_code=0` 的合成收据，并未实际执行对应校验器脚本；且 `_make_fresh_router()` (`:231`) 仍合并了 `DEFAULT_ANCHOR_ENGINES` 占位串（`a2a_vec/anchors.py:8-13`）。`ShadowAuditor._build_contradict()` (`a2a_vec/m3/shadow_audit.py:266-280`) 仍使用占位 `check_claim_v1` 模拟锚点。真实脚本 SHA 注册只让合成收据能通过字段校验，未证明其出自实际校验器运行。
- 次要：`s7_eval_report.json:11` 的 `experience_head` 是 `str(verify() 返回的 ChainRecord 元组)`，不是链头哈希，字段语义不清。

## P0-4：evaluate_s7_gate 与 S7-0 报告字段 —— 部分失败

- 通过：`run_s7_unconditional.py:901-940` 读取 `S7_RUN.lock` 的 `pre_registered_s7_gate`，计算 `passed` 与 `failed_checks`；`:1241-1243` 在 `--enforce-s7-gate` 下失败返回 2。探针报告 `s7_eval_report.json:479-501` 的嵌套对象如实给出 `applied=true`、`passed=false`、`failed_checks=["tcr_c_vs_b_gt","m3_graduation_eligible"]`。
- 失败 1：报告 JSON 顶层没有 `s7_gate_passed` 字段。`run_s7_unconditional.py:1235` 只是 stdout 打印 `s7_gate_passed=%s`，报告与 `delivery_manifest.json` 中均只有 `s7_gate_evaluation.passed`。若按题面要求以 `s7_gate_passed=false` 作为机器可读字段，则未输出。
- 失败 2：锁中预注册的 `min_samples_per_class=30`、`min_samples_per_domain=30`、`min_samples_per_stratum=30`（`S7_RUN.lock:18-20`）仅被复制进 `thresholds`（`run_s7_unconditional.py:937`），`checks` 字典 (`:920-932`) 没有对应判定；样本不足只通过 `m3_graduation_eligible` 间接反映。因此 `failed_checks` 未独立覆盖锁中全部预注册门槛。

## P1/P2 与锁/探针一致性

- 通过：4 域 4 独立包，`cross_domain_ood=(30,302)->s7-pkt-skill-004`（`s7_router_engine.py:60-72`），探针 OOD 记录亦为 `domain_code=[30,302]`、`packet_id=s7-pkt-skill-004`。
- 通过：`canonicalize_artifact()` (`s7_router_engine.py:111-126`) 已实现 JSON 排序与 Python AST 规范化。
- 通过：三组 C′ 占位与技能文件等字节且无词中截断：月结 `1371/1371`、代码 `624/624`、配置 `642/642`。
- 通过：`A2A-VEC/S7_RUN.lock` mode `444`、1859 bytes，MANIFEST 行 20140 哈希为 `7f3e661a...`；原 `/Users/apple/.sclaw/workspace/agent_sop/eval/RUN.lock` mode `444`、1809 bytes，内容仍为 S6-B graduation 锁，MANIFEST 行 16 哈希为 `6d6ba369...`，与 S7 锁内 `preserved_readonly_eval_run_lock_sha256` 一致。当前脚本大小/哈希与锁及 MANIFEST 相互吻合。
- 失败/不一致（探针混合溯源）：探针 `ledger.jsonl:1` 及其所有行记录的 `lock_sha256` 为 `00a08917...`，不是当前 `S7_RUN.lock` 的 `7f3e661a...`；`ledger.jsonl` 与旧 `GATE_SUMMARY.tsv`/`s7_catalog.json` mtime 为 08:44，而当前技能/占位文件为 08:49、锁/脚本/报告为 08:52。探针 `cwd` 中实际运行副本仍为 630 字节旧 `skill_003`（“按 meta 的…”），C′ `request.txt:20` 仍含旧的截断词 `temporary s`。说明 S7-0 原始 20 槽是在旧锁/旧素材下执行，之后仅用新代码 `--finalize-only` 重算报告，交付包不是当前封板版本的完整复跑结果。
- 未修复 P1：`s7_calibration.json:4-9` 仍为 `empirical_acc=1.0`、`std_pred=0.000874`，30 条真实样本全为正例，仅 3 条合成先验负例；真实负例校准缺陷仍在。
- 遗留 P2：`a2a_vec/m3/shadow_audit.py:178-182` 同意分支仍连续取两次 snapshot 自比；126 字节占位审阅文件仍为 MCP 错误行，不是真实报告。

结论：BLOCK_S7B。至少需清理探针目录残留旧 GATE/catalog、补齐真实 `s7_gate_passed` 顶层字段并独立执行 `min_samples_*` 判定、将“5 连冲突”自测改为真正复用同一 packet 的累积冲突测试（或明确撤销该自测声明）、消除/明确声明自签 seed/占位锚点路径，并在当前 `S7_RUN.lock` + 当前 skills 下重跑 20 槽探针后再开 S7-B。本次为只读审计，未修改任何文件；`shasum`/`python3` 直接重算受权限模式限制，哈希以 MANIFEST/锁/报告交叉一致性为准，mode 与大小已通过 `ls -l` 直接核验。
