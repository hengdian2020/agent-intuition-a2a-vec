# A2A-VEC 立体信息协议与 AI 直觉培训系统全量工程档案（终版基线 v1.0.2-Final）

> **档案日期**：2026-12-01  
> **适用基线**：白皮书 v1.0 + 勘误 v1.0.1（E1–E15）+ 勘误 v1.0.2（E1-a–E8-a）+ 终审 6 项封板补丁（已全量融合）  
> **项目分工**：SCNet（编码实现，Python 3.9.6 标准库）｜ Qoder（先行审查 + 条文追溯矩阵与负例门禁）｜ WorkBuddy（汇总、产物级验收与阶段推进）  
> **当前状态**：规范逻辑已完全闭合，可直接封板 `BASELINE.lock` 并下发 M1a 开工令。

---

## 一、 核心理念与顶层架构

### 1.1 一句话核心方案
**给原子信息装上四维正交向量信头（128–256 Bytes），让智能体能够以 $O(1)$ 复杂度零解析判定“信息多可信、多新鲜、与谁冲突、如何执行”，并在此底座上将 AI 慢思考（System 2）的高价值推演安全蒸馏为可触发、可代谢、可校准的快思考直觉（System 1）。**

### 1.2 解决的核心痛点
传统多智能体通信（A2A）依赖一维文本序列化（JSON/Markdown）或无结构稠密向量（Dense Embedding），存在两大瓶颈：
1. **往返序列化税（Serialization Tax）**：Token 冗余、解析延迟、自然语言歧义。
2. **元认知与直觉盲区**：无法在不解码原文的情况下判断信息的置信度、时效半衰期、因果依赖及反例冲突，导致智能体难以安全地将慢思考收缩为快思考直觉。

### 1.3 A2A-VEC/0.1 四维向量标（`vec_header`）架构
采用**信头与载荷分离（Header-Payload Separation）**与**模型无关性（Model-Agnostic）**原则，每个原子数据包由轻量化确定性信头与按需加载的载荷（`payload`）构成：

1. **语义锚点轴 ($\vec{v}_{\text{sem}}$)**：层级领域码 `domain`（如 `[12, 405]`）+ 64-bit 局部敏感哈希 `lsh`（确定性字符 2-gram SimHash），支持 $O(1)$ 硬路由与基于汉明距离的无模型近邻检索。
2. **认知置信轴 ($\vec{v}_{\text{epi}}$)**：归一化置信度 `conf` ($\in [0, 1]$)、派生验证等级 `state_eff`（`0` 未验证、`1` 单源推理、`2` 实测/多源验证、`3` 硬审计）、硬过期钟 `ttl`、衰减半衰期 `half_life`、最大寿命 `max_lifetime`、以及逐包触发半径 `r_lsh`。
3. **拓扑因果轴 ($\vec{v}_{\text{rel}}$)**：图谱算子 `op`（`ASSERT` / `UPDATE` / `CONTRADICT` / `DERIVE`）+ 前置指针 `refs`，编织有向无环因果链（DAG）。
4. **意图算子轴 ($\vec{v}_{\text{act}}$)**：动作指令 `op_code`（`CONSTRAINT` / `FACT` / `QUERY` / `EXEC`）+ 调度优先级 `prio` ($0\text{--}10$)。
5. **按需载荷（`payload`）**：一句话核心断言 `assertion` + 结构化增量 `data` + 原始上下文指针 `uri`（粗排阶段仅载入断言与指针，实现延迟加载）。

---

## 二、 AI 直觉培训三大核心子系统

### 2.1 任务一：“慢思考向直觉收缩”自动蒸馏与校准流水线
将 System 2 多步推演与工具实测结果提纯为 System 1 直觉原子（Intuition Atom），包含五个串行阶段：

1. **轨迹切片与拓扑提取**：监听 CoT 推理流与工具返回，封装为 `rel.op = "DERIVE"` 的临时节点，通过 `refs` 记录完整因果 DAG。
2. **实证真值门控（硬红线）**：**`state_eff < 2` 的纯推理节点严禁进入蒸馏池**。仅经过白名单工具/编译器/沙箱/API 实测验证的终点节点允许入池。
3. **路径坍缩（Contraction）**：沿 DAG 逆向回溯，剪除被后续步骤 `UPDATE` 或 `CONTRADICT` 废弃的试错分支（Dead-ends），建立“条件锚点 $\rightarrow$ 实测结论”的短接映射。
4. **边界校准与赋权**：按领域波动性绑定 `ttl` 与 `half_life`；维护逐包汉明距离容差半径 `r_lsh`，发生误判即自动收紧。
5. **封装入库与直觉闸门（Intuition Gate）**：以 `CONSTRAINT` / `FACT` 封装入库。在线查询时，若命中活跃且 `state_eff >= 2`、汉明距离 $d_H \le r_{\text{lsh}}$ 的直觉包，直接旁路 System 2（Bypass CoT）实现毫秒级反射；否则降级唤醒慢思考。

### 2.2 任务二：AI 直觉有效性与边界校准度量化评估体系

| 维度 | 核心指标 | 数学定义 | 验收口径（不写死计算器） |
| :--- | :--- | :--- | :--- |
| **效能增益** | 直觉命中率 (IHR) / Token 压缩比 (TCR) | $\text{IHR} = \frac{N_{\text{bypass}}}{N_{\text{total}}}$，$\text{TCR} = 1 - \frac{\sum \text{Tokens}_{\text{hybrid}}}{\sum \text{Tokens}_{\text{sys2\_only}}}$ | $\text{IHR} \ge 60\%$，$\text{TCR} \ge 55\%$，P95 延迟降 $\ge 70\%$ |
| **决策保真** | 直觉准确率 (IA) / 后悔率 (Regret) | $\text{IA} = \frac{N_{\text{correct\_bypass}}}{N_{\text{bypass}}}$，$\text{Regret} = P(\text{S1错} \land \text{S2对})$ | $\text{IA} \ge 98.5\%$，$\text{Regret} < 1.5\%$ |
| **边界校准** | 预期校准误差 (ECE) / 分布外拦截率 (OOD-IR) | $\text{ECE} = \sum_{m=1}^{M} \frac{|B_m|}{n} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|$ | $\text{ECE} \le 0.03$ |
| **冲突防御** | 隐性冲突捕获率 (ICR) | $\text{ICR} = \frac{N_{\text{caught\_by\_LSH}}}{N_{\text{actual\_contradictions}}}$ | $\text{ICR} \ge 95\%$ |

*   **影子抽样审计（Shadow Auditing）**：对所有触发 System 1 的请求，后台以 $p = 5\%$ 概率异步触发 System 2 双盲复核；若结论冲突，自动注入高优 `CONTRADICT` 包，强制下调目标包置信度并收紧其 `r_lsh`。

### 2.3 任务三：防止“自强化偏差”与“模式坍缩”的五项治理协议
1. **4.1 认知溯源隔离（Epistemic Ceiling）**：无外部实测锚点的推理链路 `state_eff` 永锁 `1`，`conf` 封顶 `0.85`，阻断回音室自举升级。
2. **4.2 热力学衰减代谢（Thermodynamic Decay）**：有效置信度按半衰期指数衰减：
   $$\text{conf}_{\text{eff}}(t) = \text{conf}_0 \cdot 2^{-\frac{t - t_{\text{last\_verified}}}{\text{half\_life}}}$$
   跌破 `0.30` 自动失去快思考触发资格，迫使系统重新探索。
3. **4.3 $\epsilon$-Greedy 强制探索**：直觉闸门内置随机探索率（默认 $\epsilon = 0.05$，冲突率上升时调至 $0.15$），命中直觉仍有 $\epsilon$ 概率强制走 System 2 Novelty Search。
4. **4.4 异构 Quorum 验证**：多源共识必须来自异构独立源（按 `principal` 去重），拒绝同基座复读。
5. **4.5 LSH 空间稀疏化**：近邻同结论执行续期去重（不增节点、不涨置信度），近邻对立结论立即冻结仲裁。

---

## 三、 终版封板规范勘误（v1.0.2-Final，已融合全部审读与终审补丁）

> **权威性说明**：本节为白皮书 v1.0 的唯一有效工程规范（融合 v1.0.1 的 E1–E15、v1.0.2 的 E1-a–E8-a 及终审 6 项 P0/P1 封板修正）。SCNet 严格按本节编码，Qoder 以本节逐条+负例测试追溯矩阵审核。

### E1 / E1-a · `state` 派生真值表、机器锚点三件套与防移植/防洗白（P0）
*   **不可写原则**：`state` 为 ingest 派生值，调用方仅提交 `claim + anchors + refs`。`state_claimed` 仅作可选、不可信、只读审计留痕，任何判定路径严禁读取。
*   **派生真值表（M1 唯一依据）**：

| 已验证锚点情况 | `state_eff` | `conf` 上限 | 标记与说明 |
| :--- | :---: | :---: | :--- |
| 0 个有效锚点（或 DERIVE 闭包深度 $\le 8$、拒环无外部锚点） | `1` | `0.85` | `NO_ANCHOR` |
| 仅 `MODEL` 类锚点（任意个） | `1` | `0.85` | `INFERENCE_ONLY`：**MODEL 锚点本身不计入有效实测源与权威度加权**，数据包仍按 `state_eff=1, conf<=0.85` 正常参与路由 |
| $\ge 1$ 个有效机器实测锚点（`TOOL_RUN` / `API_MEASURE` / `COMPILER`） | `2` | **`0.95`** | 保证蒸馏池不空转；封顶 0.95 防虚报 1.0 压制合法实测 |
| $\ge 2$ 个独立异构实测源 + LSH 一致 | `2` | `0.95` | `quorum=true`，不额外升 state |
| 任一锚点验证失败 | — | — | **拒收** `REJECT_INVALID_ANCHOR` |
| 声称 `state_claimed=3`（M1/M2 `HUMAN_REVIEW` 休眠） | 按上式派生 | — | 忽略并记 `STATE3_UNAVAILABLE`，不拒收 |

*   **有效机器锚点三件套（缺一降级）**：
    1. 白名单引擎 `engine_id ∈ ANCHOR_ENGINES`（脚本 sha256 注册），Agent 自行 `run_python` 落盘不算；
    2. 执行回执（runner 写入的 append-only receipt：`run_id`, `argv_sha256`, `exit_code`, `output_sha256`, `claim_key`/`task_digest`, `started_at`, `finished_at`）；
    3. 工件根不可被 Agent 写入（`artifacts/` 由 harness 落盘或只读挂载）。
*   **防锚点移植与防时钟洗白（终审封板补丁）**：
    *   **绑定落点**：由可信 harness/runner 在 `receipt` 中原生写入 `claim_key`（无 key 的纯文本 `FACT` 绑定规范化断言哈希）与 `output_sha256`、`finished_at`，Ingestor 实算并校验一致；
    *   **时钟基准**：`created_at` 与 `now` 由可信 Ingestor 赋值；带实测锚点包的 `last_verified_at` 写死为 `min(now, max(valid_anchors.finished_at))`（无锚点包取 `now`），旧回执入库即按真实测得时间衰减，已跌破 0.30 直接触发 `REJECT_EXPIRED`。
*   **全写路径不变量**：INGEST / UPDATE / DEDUP / 续期 / 仲裁全部经过同一个不变量校验函数；锚点按 `(kind, uri, sha256)` 去重，重复引用不抬高上限。

### E2 / E2-a · 权威度字典序与死区前置过滤（P0）
*   **废除乘法标量**：废除 `S = state × conf`，改用 **`(state_eff, conf_eff)` 字典序**（`state_eff` 优先，`conf_eff` 决胜；`margin` 仅在同级 `state_eff` 内对 `conf_eff` 比较）。
*   **死区前置过滤**：`conf_eff < 0.30` 的库内包直接移出一切比较（不参与、不产生 `SUPPRESSED`），扫描遇到记 `EXPIRED_ENCOUNTERED`；**入站包自身已死直接 `REJECT_EXPIRED`**。

### E3 / E3-a / E11 · 双时钟绑定、代谢可达性与同源续期约束（P0）
*   **硬过期判定**：`now > min(ts + ttl, created_at + max_lifetime)`。
*   **衰减基准**：$\Delta t$ 严格采用 `now - last_verified_at`（仅异构独立锚点升级时重置；同源 DEDUP 续期**只刷 `ts`，不涨 `conf`，不重置 `last_verified_at`**，防止同源回放永久保鲜）。
*   **可达性硬校验（终审封板补丁）**：Schema 初始化强制校验 **`max_lifetime >= ttl >= 2 * half_life`**（因 $\log_2(1/0.30) \approx 1.737$，确保 0.30 代谢阈值在硬过期与最大寿命前数学可达）。

### E4 / E4-a · 结论一致性三级判据与 `CONSTRAINT` 强制结构化（P1）
*   **`CONSTRAINT` 强制结构化**：`act.op_code == CONSTRAINT` 强制必填 `claim.key`（结构化 `data` 须经规范化哈希派生 `claim.key`）；纯文本自由断言仅允许 `FACT`。
*   **三级判据**：
    *   L1 结构化：`claim.key` 相同且 `polarity` 相反 $\rightarrow$ 对立冻结；
    *   L2 数值：`data` 同键差 $> \text{tol}$ $\rightarrow$ 对立冻结；
    *   L3 文本规范形（去空白/标点/全半角/数字归一）精确相等 $\rightarrow$ 一致续期；
    *   兜底：判不了 $\rightarrow$ 新增节点入库 + `NEAR_DUP_UNRESOLVED` 低优仲裁，不续期不冻结。

### E5 / E5-a · 分级权属与 Append-Only Supersede（P1，终审封板补丁）
*   **禁止物理删除**：UPDATE 必须是 append-only supersede（写墓碑 + 反向链接），成功时同批落盘触发 E7 下游级联重验。
*   **同级作者权属**：同 `state_eff` 且同 `src` 校验单调性（禁低 `conf` 覆盖高 `conf`）。
*   **跨 `src` UPDATE 准入（全条满足方放行）**：
    1. 满足以下二选一：① `new.state_eff > old.state_eff`；② **`new.state_eff == old.state_eff` 且同 `claim.key`、同极性、L2 数值无冲突、且严格扩证 `new.n_independent > old.n_independent`**（凡同级且数值/断言对立者，一律拒绝 UPDATE 转入 E8 仲裁）；
    2. 锚点实算通过 + 锚点-claim 绑定哈希一致；
    3. 同 `claim.key` 且同极性（极性相反走 `CONTRADICT`；无 `claim.key` 的历史 FACT 禁跨 `src` UPDATE）；
    4. 同 `domain`（跨域 `REJECT_CROSS_DOMAIN`）；
    5. 目标非 `SUSPENDED` / `FROZEN`（`REJECT_TARGET_LOCKED`）且未代谢（已代谢按普通 ingest，旧节点记 `REPLACED_EXPIRED`）；
    6. 按 `(new_id, target_id)` 幂等。

### E6 / E6-a · `CONTRADICT` 串行决策表与效果链闭合（P1，终审封板补丁）
*   **短路前置（终审补丁）**：`refuter` 已死 $\rightarrow$ `REJECT_EXPIRED`；`target` 已死 $\rightarrow$ 跳过并记 `EXPIRED_ENCOUNTERED`（严禁将尸体送入 `SUSPENDED`）。
*   **串行决策**：`refuter.state_eff >= target.state_eff` 硬门槛 $\rightarrow$ $\theta$ 挂起条件 $\rightarrow$ Q-B 扣分公式（$\alpha=0.5$ 作用 base、幂等、无地板、台账全分量 + `formula_version`）与 `r_lsh = max(2, r_lsh - 2)`（按 `(refuter, target)` 幂等）。
*   仅当 `refuter.state_eff < target.state_eff` 或命中 $\theta$ 时进入 `SUSPEND` 留痕；`CONTRADICT` 自身须带有效实测锚点（`state_eff >= 2`）。

### E7 · 降级级联（P1）
*   上游节点被 `CONTRADICT` / 降级 / 过期时，沿 `refs` 对下游 `DERIVE` 链执行受限深度（$\le 8$）递归重验与级联降级。

### E8 / E8-a · 仲裁生命周期、振荡封堵与分发优先级（P1，终审封板补丁）
*   **仲裁处置**：M1 采用半自动（人工裁决 + 高权威包自动裁决 + 72h SLA 超时默认裁决）；按源实施冻结诱发限速（防贴身冻结压制攻击）。
*   **超时平局 Tie-breaker**：有效非 `DISPUTED` 异构锚点数（按 `principal` 去重）多者优先 $\rightarrow$ 仍平则**双降级 `state_eff = 1` 并解冻**。
*   **振荡封堵（终审补丁）**：败方（**平局双降级时为双方**）的 `(anchor_sha256, claim.key)` 绑定标记为 `DISPUTED` 并排除出有效计数（重入须提供新独立锚点）；降级后 `conf = min(base, 0.85)` 作用 base，永不上调（防超时洗血）。
*   **显式分发优先级（终审补丁）**：**E4-L1/L2 结构化对立（E8 仲裁） $\rightarrow$ L3 精确等价（DEDUP 续期） $\rightarrow$ 未决（`NEAR_DUP_UNRESOLVED`，维持转冷存储路径）**。

### E9 · 逐包 `r_lsh` 与定标实验（P1）
*   `epi.r_lsh` 逐包存储；查询用候选包半径，DEDUP 比较用 `min(r_a, r_b)`（宽包不得吞窄包）。
*   M1 交付定标实验（正/负样本各 $\ge 100$ 对，固定 seed，输出 P50/P90/P95 + ROC + Youden 最优点），允许按设计变更登记修正默认半径 10。

### E10 / E12 / E13 / E14 / E15 · 工程底座与安全收敛（P1–P2）
*   **E10 事件溯源存储**：append-only JSONL 事件流 + 重放重建 + 内存索引；静默过滤包入冷存储文件留证。
*   **E12 可复现性**：注入 `random.Random(seed)`；逐次决策留证（包 id、$\epsilon$、随机值、exploit/explore 标签）；指标分层计算；严禁从冻结/未验证/过期包探索。
*   **E13 攻击面收敛**：M1 中 `EXEC` 保持惰性（无执行器）；路由层不解引用 `uri`；`domain` 绑定注册身份。
*   **E14 确定性遍历**：同域多近邻全扫 + 固定排序，禁止首命中即返回；插入/合并后全域复扫冲突。
*   **E15 运行时兼容**：实测环境为 **Python 3.9.6（无 pydantic / numpy / `int.bit_count()`）**，全量采用标准库 `dataclass` + `__post_init__` 结构化校验，汉明距离统一使用 `bin(x).count("1")`。

---

## 四、 实施计划、门禁与工程排期

### 4.1 四阶段里程碑与工作量
*   **仓库位置**：SCNet 仓库顶层新目录 `a2a_vec/`（与 `eval/` 及 EPG 生产台账完全隔离）。
*   **审查流程**：`SCNet 编码` $\rightarrow$ `Qoder 先行审查（条文追溯矩阵 + 负例门禁）` $\rightarrow$ `回灌 SCNet 修正` $\rightarrow$ `WorkBuddy 产物级复算验收`。

| 里程碑 | 核心交付内容 | 预估工期 |
| :--- | :--- | :---: |
| **M1a** | Schema 冻结（标准库）$\rightarrow$ receipt/AnchorVerifier（无回执 fail-closed 一律 `state=1`）$\rightarrow$ `derive_state` $\rightarrow$ 衰减/权属/路由/事件流 + 4 条门禁负例 + 单测 | 4.5–5.5 人日 |
| **M1b** | E6-a 语义 delta 重签、Q-B 扣分引擎、E7 级联重验、E8 仲裁 SLA 与振荡封堵完整闭环 | 5.0–6.5 人日 |
| **定标并行** | 中文 bigram SimHash 半径定标实验（正负各 $\ge 100$ 对，固定 seed） | 1.0–1.5 人日 |
| **M2** | 蒸馏流水线五阶段（**`state < 2` 门控负例居首**）+ 轨迹坍缩端到端验收 | 待 M1 封板定 |
| **M3** | 七指标计算器（exploit/explore 分层）+ Shadow Auditing 效果证明闭环 | 待 M2 封板定 |
| **M4** | `r_lsh` 校准迭代、$\epsilon$ 调度、回音室压力测试（100 次同源转发 vs 1 条实测）、端到端演示 | 待 M3 封板定 |

### 4.2 M1a 首次真实 Ingest 前的四条机器负例门禁
1. **僵尸压制**：`state=3 / conf_eff=0.05` vs `state=2 / conf_eff=0.95` $\rightarrow$ 新包 `INGESTED_OK`，无 `SUPPRESSED`，无 `FROZEN`。
2. **假锚点移植覆盖**：合法工件移植到他人 claim $\rightarrow$ `receipt` 绑定哈希失配 $\rightarrow$ `REJECT_INVALID_ANCHOR`。
3. **仲裁振荡**：超时双降级后无新独立锚点 $\rightarrow$ 双方 `(anchor_sha256, claim.key)` 已标 `DISPUTED`，不得重新升级。
4. **自我刷新永生**：同源回放 $N$ 次 $\rightarrow$ `conf` 不动、`last_verified_at` 不重置；Agent `write_file` 自造报告引用自己 $\rightarrow$ 非白名单引擎/无回执 $\rightarrow$ 降级 `state_eff=1`。

### 4.3 休眠条款表（M1/M2）
*   所有依赖 `state >= 3`（`HUMAN_REVIEW` 签名版）的规则在 M1/M2 阶段处于休眠状态，入站声称 `state_claimed=3` 按 E1-a 派生并记 `STATE3_UNAVAILABLE`。
*   M2 后期恢复 `HUMAN_REVIEW` 时，**严禁对存量包自动追补升级**，存量包必须重新走验证流程。

---

## 五、 附录：A2A-VEC 协议与直觉闸门意图原型代码

> **重要提示**：以下代码为白皮书 v1.0 阶段的 **Python 3.10+ Pydantic 意图示意原型**（用于展示 SimHash、四维信头与双系统直觉闸门的基本结构）。**M1a 生产编码请严格遵循第三部分 v1.0.2-Final 规范及 E15（Python 3.9.6 纯标准库 `dataclass` + `bin(x).count("1")`）实现。**

```python
import hashlib
import math
import random
import re
import time
import uuid
from enum import Enum, IntEnum
from typing import Any, Dict, List, Literal, Optional, Set, Tuple
from pydantic import BaseModel, Field, field_validator


def compute_simhash(text: str, ngram_size: int = 2) -> str:
    """计算文本 64-bit 局部敏感哈希（SimHash），零外部分词依赖"""
    cleaned = re.sub(r"\s+", "", text.lower())
    if not cleaned:
        return "0x0000000000000000"

    tokens = [
        cleaned[i : i + ngram_size]
        for i in range(max(1, len(cleaned) - ngram_size + 1))
    ]

    v = [0] * 64
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, byteorder="big", signed=False)
        for i in range(64):
            v[i] += 1 if (h & (1 << i)) else -1

    fingerprint = 0
    for i in range(64):
        if v[i] > 0:
            fingerprint |= 1 << i

    return f"0x{fingerprint:016X}"


def hamming_distance(lsh_a: str, lsh_b: str) -> int:
    """计算两个 64-bit 十六进制指纹的汉明距离（Python 3.9 兼容写法）"""
    return bin(int(lsh_a, 16) ^ int(lsh_b, 16)).count("1")


class EpiState(IntEnum):
    UNVERIFIED = 0
    SINGLE_SOURCE = 1
    CROSS_VERIFIED = 2
    HARD_AUDITED = 3


class RelOp(str, Enum):
    ASSERT = "ASSERT"
    UPDATE = "UPDATE"
    CONTRADICT = "CONTRADICT"
    DERIVE = "DERIVE"


class ActOpCode(str, Enum):
    CONSTRAINT = "CONSTRAINT"
    FACT = "FACT"
    QUERY = "QUERY"
    EXEC = "EXEC"


class SemHeader(BaseModel):
    domain: Tuple[int, int]
    lsh: str

    @field_validator("lsh")
    @classmethod
    def validate_hex64(cls, v: str) -> str:
        if not re.fullmatch(r"0x[0-9A-Fa-f]{16}", v):
            raise ValueError(f"Invalid 64-bit LSH hex format: {v}")
        return v.upper()


class EpiHeader(BaseModel):
    conf: float = Field(..., ge=0.0, le=1.0)
    state: EpiState
    ttl: int = Field(default=86400, gt=0)


class RelHeader(BaseModel):
    op: RelOp
    refs: List[str] = Field(default_factory=list)


class ActHeader(BaseModel):
    op_code: ActOpCode
    prio: int = Field(default=5, ge=0, le=10)


class VecHeader(BaseModel):
    sem: SemHeader
    epi: EpiHeader
    rel: RelHeader
    act: ActHeader


class Payload(BaseModel):
    assertion: str
    data: Optional[Dict[str, Any]] = None
    uri: Optional[str] = None


class A2AVecPacket(BaseModel):
    proto: Literal["A2A-VEC/0.1"] = "A2A-VEC/0.1"
    id: str = Field(default_factory=lambda: f"pkt_{uuid.uuid4().hex[:8]}")
    ts: int = Field(default_factory=lambda: int(time.time()))
    src: str
    vec_header: VecHeader
    payload: Payload
```
