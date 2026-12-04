# EPG `run_arms` holdout 误投 bug · 审计方独立复核记录

| 字段 | 值 |
|:--|:--|
| 发现方 | SCNet（EPG 链路自检 §4 主动报出，**非审计方发现**） |
| 复核方 | WorkBuddy（审计方）｜复核方式：**读本地代码快照独立定位，不采信口头结论** |
| 复核时间 | 2026-12-04 |
| 代码基线 | `eval/validators/run_arms.py`（本地快照，12-03 同步版，342 行） |
| 结论 | **报告属实。bug 真实存在，定位如下** |

---

## 一、Bug 精确定位

### 1.1 默认「仅记账」路径漏传 `pool_kind`

`run_arms.py:288-294`：

```python
if args.via_runner:
    cmd = build_runner_command(repo, args.round, entry, arm, cond,
                               log_path, sys.executable, pool_kind,   # ← 传了
                               fixtures_root)
else:
    cmd = build_command(repo, args.round, entry, arm, cond, log_path, workdir,
                        sys.executable, args.checker, args.claim_name)  # ← 没传 pool_kind
```

### 1.2 漏传后落到危险默认值

`run_arms.py:88-97`：

```python
def build_command(repo, round_id, entry, arm, cond, log_path, workdir, python,
                  checker="check_recon.py", claim_name="claim.json", pool_kind="holdout"):
    ...
        "--pool", pool_kind,
```

位置参数逐个对齐后，`pool_kind` **未被传入** → 取签名默认值 **`"holdout"`** → 生成的 `record_run` 命令写的是 `--pool holdout`。

### 1.3 正确的推导值其实已经算出来，只是没被用上

`run_arms.py:214-219`：

```python
pool_kind = args.pool_kind
if not pool_kind:
    name = pool.name.lower()
    pool_kind = ("holdout" if "holdout" in name else
                 "candidate" if "candidate" in name else "dev")
    print("[run_arms] ⚠ 未给 --pool-kind，按文件名提示为 %s（record_run 会显式记账）" % pool_kind)
```

pilot 场景用 `--pool eval/golden_dev.md`（文件名不含 holdout/candidate）→ 推导结果为 **`dev`**；但该值**只被传给了 `build_runner_command`**，没传给 `build_command`。

### 1.4 为什么 `--via-runner` 路径没事

`build_runner_command`（`:110-122`）的 `pool_kind` 在 `:122` 被显式写进 `"--pool", pool_kind`，且调用点 `:291` 传了实参。**两条路径共用同一个推导值，只有一条用了它。**

---

## 二、影响面（为什么定为红线级）

| # | 影响 | 机制 |
|:--|:--|:--|
| 1 | **台账 pool 记账错误** | `record_run --pool holdout` 把 dev 题记成 holdout → 台账的池归属污染 |
| 2 | **holdout 用后作废计数被误触发** | `RUN.lock` 有 `holdout_round` 字段（「第几轮 holdout（用后作废计数）」）——误记会让计数机制失真 |
| 3 | **指标层池过滤失真** | 若 `derive_metrics` / `check_recon` 按 pool 过滤或分池，dev 与 holdout 混淆 → 结论口径受污染 |
| 4 | **在 key 注入后才会爆** | 默认路径一旦被用于真实跑批，损失不可逆（题池污染无法回收） |

**这比「缺凭据」严重**：缺凭据只是跑不动；这个 bug 是**跑起来但记错账**。

---

## 三、修复要求（供 SCNet 实现时对照）

1. **补传参**：`:294` 的调用补上 `pool_kind=pool_kind`。
2. **默认值 fail-closed（关键，别只补传参）**：`build_command` 签名的 `pool_kind="holdout"` **应去掉或改为必填**（如 `pool_kind` 无默认值、缺失即抛错）。理由：静默默认 `holdout` 正是本 bug 的成因；只补调用点而保留危险默认值，下一条新调用路径会原地复现。
3. **顺带核对 `build_runner_command`**：其 `pool_kind` 位置参数建议同样改为**关键字必填**，避免两条路径再次走偏。
4. **默认 `--pool` 的连带风险**：`run_arms.py:162` 的 `--pool` 默认值是 `eval/golden_holdout.md`。在**未显式给 `--pool`** 时，推导值与实际加载文件恰好自洽（都是 holdout），故本次 bug 只在**显式指定 dev 池**时暴露；但这掩盖了问题——建议 pilot/DEV 场景**强制显式** `--pool-kind dev`，而非依赖文件名推断，并在启动时打印实际生效的 pool 与 pool_kind（现有 warning 已打印 pool_kind，可再加 pool 文件名）。
5. **回归用例（必须进测试套件）**：
   - 用例 A：未显式给 `--pool-kind`、pool 为 dev 文件 → 生成的命令中 `--pool` 必须为 `dev`；
   - 用例 B：显式 `--pool-kind holdout` → `--pool` 为 `holdout`；
   - 用例 C（防回归）：`build_command` 缺失 `pool_kind` 时**必须抛错**（验证危险默认值已移除）。
6. **禁止**：不得改 `eval/RUN.lock`（含 `holdout_round`）、不得触碰生产台账、不得触碰 holdout / candidate / golden_v22。

---

## 四、审计方立场

- **SCNet 主动报出此偏差，处理正确**。链路自检的价值正在于此：把「唯一阻断是凭据」这句声明，压缩到只剩真正的阻断。
- 修复完成后，「**除 `EPG_API_KEY` 外全部链路段已实证不阻断**」这句话才成立；修复前的表述必须保留更正记录（原句 + 更正句并存，append-only）。
- 本条**不构成**对 EPG 通过/可开跑的认可；EPG 真实状态仍为 `BLOCKED_PENDING_EPG_API_KEY`。

---

## 五、审计方已完成的独立复核项（EPG 链路自检）

| 段 | SCNet 报告 | 审计方核验方式 | 判定 |
|:--|:--|:--|:--|
| 1 | 48 份 `input/` 在原位、48/48 与 `golden_dev.md` 题面 sha 一致；`--via-runner` 48 条命令全部 `--pool dev`；dry-run 0 写台账 | 代码路径复核（`--via-runner` 分支确实传 `pool_kind`）+ 报告数据 | 与代码一致 |
| 2 | `record_run` 四臂追加 11 event rows；`run_arms --i-know` 切换 4/4 成功，同样 11 行 | 未独立复算（产物在集群侧，本机为 12-03 快照） | 待集群侧文件可读后补验 |
| 3 | 两次 `derive_metrics` 均 PASS、JSON/MD 逐字节一致；`lock_mismatch` 与 `incomplete_meta` 均判 `INSUFFICIENT` rc=3 | 同上 | 待补验 |
| 4 | 本地假响应驱动真实 `outer_runner`，四臂全链路 rc0；`steps=2`、`tokens=321`；指标 PASS；明确标 `fixture=true` | 同上 | 待补验 |
| — | **默认路径 holdout 误投** | **审计方独立读代码定位，确认属实**（见本文 §1） | **已确证** |

> 段 2/3/4 的产物落在集群侧，本机 `~/.sclaw/workspace` 为 12-03 快照，**无法就地复算**。
> 处置：待 SCNet 交付 v5 快照（本机可读）时，EPG 侧须以**可回灌的 stdout 原文**形式提供段 2/3/4 的复算证据；
> 否则该三项只能标注为「据 SCNet 报告，未独立复算」，**不得计入审计方的独立验证项**。
