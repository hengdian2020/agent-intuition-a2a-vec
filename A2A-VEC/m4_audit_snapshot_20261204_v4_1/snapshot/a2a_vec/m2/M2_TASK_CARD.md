# M2 任务卡覆盖矩阵（五阶段）

| # | 阶段 | 实现 | 验收条件 | 测试 |
|---|---|---|---|---|
| 1 | state<2 门控居首 | `check_state()`：state_eff<2 → STATE_LT_2；无 TOOL_RUN/API/COMPILER 且 receipt.exit_code=0 → NO_HARD_ANCHOR；MODEL 锚点不计 | 纯推理/自证/MODEL 锚点不得入池；负例为放行硬门 | `TestM2Gate` 4 条 |
| 2 | 轨迹切片（DERIVE+refs DAG） | `slice_trajectory()`：节点、refs、环检测、roots/leaves；claim 标 temporary | 未知 ref/环 → 拒绝；确定性排序 | `test_cycle_rejected` |
| 3 | 实证真值门控 | `truth_gate()`：逐节点复核阶段 1；refs 含 fail 或 state<2 → UNVERIFIED_REF | state<2 纯推理严禁蒸馏；试错节点不得作为上游 | `test_end_to_end_atoms_and_pruning`、`test_no_state1_in_pool_negative` |
| 4 | 路径坍缩（逆向剪枝） | `collapse()`：删除 fail 节点及其后代，保留被接受节点的祖先闭包 | 试错分支被剪；保留链完整 | `test_dead_end_descendants_pruned`、`test_collapse_removes_missing_ref` |
| 5 | R_lsh/TTL 校准 + 封装 | `r_for_domain()` 读 calibration.json；`atomize()` 出 CONSTRAINT 包，state=2、ttl=86400、refs 保留 | 原子可被 schema 校验；r_lsh 与定标一致；幂等 | `test_end_to_end_atoms_and_pruning`、`test_deterministic` |

端到端：`run(trajectory)`；输入含实测 n2、推导 n3、试错 n4、state=1 的 n1/n6 → 输出 1 个原子（n3），n4/n5 被剪，n1/n6 未入池。

## Qoder 追加必补（M3 前）

| 项 | 实现 | 负例 |
|---|---|---|
| DERIVE 闭包无外部锚点 | `closure_has_external_anchor()` 走 node+祖先闭包，要求至少一个 `external=True` 的硬锚点 | 全链硬锚点但 `external=false` → `CLOSURE_NO_EXTERNAL_ANCHOR`，不入池（`test_closure_without_external_anchor_rejected`） |
| 原子性失败路径 | `run_atomic()` 任一阶段异常返回 `atoms=[]`，不半写 | 环 → `atoms=[]` + `error=ValueError`（`test_mid_pipeline_failure_writes_no_atoms`） |
| profile 单一数值源 | `r_for_domain(profile=...)` 只读 calibration.json | 未知 profile → `ValueError`；precision→10（`test_profiles_are_single_numeric_source`） |
| DEDUP min | `effective_dedup_radius()` | `min(16,10)=10`（`test_dedup_never_wider_than_min`） |
