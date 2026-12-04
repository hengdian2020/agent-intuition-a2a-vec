# P1-4 修复回执：EPG pool-kind 双向交叉校验（2026-12-04）

**缺陷编号**：EPG-DEF-20261204-02（承接 EPG_RESIDUAL_POOL_DEFAULT）
**修复位置**：`/Users/apple/.sclaw/workspace/agent_sop/eval/validators/run_arms.py`
**备份位置**：`archive/run_arms_backup_20261204/run_arms.py.orig`
**性质**：审计方直接修复（SCNet 侧 coding 资源当时处于 G2 交付后的空闲态；改动仅 42 行、纯校验逻辑、不触模型调用）

---

## 一、缺口（审计方本机双向复现，非推测）

修复前 `run_arms.py` 只校验「**未声明** `--pool-kind` 时不得静默落 holdout」，**未校验显式声明与题库实际内容是否一致** ⇒ 两条方向都能绕过：

| # | 命令（修复前） | 旧版行为 | 危害 |
|:--|:--|:--|:--|
| A | `--pool golden_holdout.md --pool-kind dev` | ✅ **放行**，生成 `--pool dev` 的记账命令 | 🔴 **holdout 题被记成 dev** ⇒ 污染 dev 池统计；holdout 被「偷用」而不计入 holdout 消耗 |
| B | `--pool golden_dev.md --pool-kind holdout` | ✅ **放行**，生成 `--pool holdout` 的记账命令 | 🔴 **dev 题被记成 holdout** ⇒ 虚假消耗 holdout 名额，破坏「一题一生只用一次」 |

**审计方实测留证**：修复前两条命令均正常输出 4 条 `record_run.py … --pool dev/holdout` 记账命令、`dry-run 结束：4 条命令`，**无任何警告**。

---

## 二、修复方案（内容侧 + 文件名侧 + 声明侧三方交叉，fail-closed）

按 **case_id 前缀**做**内容侧**判定（比文件名更硬，因文件名可随意改）：

| 前缀 | 判定池 kind |
|:--|:--|
| `HLD-` | `holdout` |
| `DEV-` | `dev` |
| `CAND-` | `candidate` |
| `V22-` | （独立池，不参与本题校验，避免误伤 P4 探针题库） |

**规则**：
1. 题库内出现**多个**池前缀 ⇒ 无法判定归属 ⇒ **直接拒绝**（fail-closed）。
2. 内容侧判定 ≠ 显式声明 ⇒ **直接拒绝**。
3. 内容侧无法判定（无标准前缀）时，退化为**文件名侧** vs 声明侧比对，不一致同样拒绝。
4. **dry-run 与 commit 同等拒绝** —— 避免 dry-run 预览给出错误的记账命令（这是旧版最隐蔽的问题面：预览通过 ⇒ 后续加 `--i-know-this-writes-ledger` 即真实落账）。

**关键设计取舍**：校验放在**解析题库之后、执行之前**，因此失败时**不写台账、不建目录**（实测 `/tmp/x.jsonl` 未创建）。

---

## 三、回归结果（11/11 全通过，审计方本机实测）

### 应拒绝（不一致）——4/4 全部 `rc=2`

| 场景 | 结果 |
|:--|:--|
| holdout 池 ＋ 声明 `dev` | ✅ 拒绝：`声明=dev，题库内容（HOLD- 前缀）=holdout` |
| dev 池 ＋ 声明 `holdout` | ✅ 拒绝：`声明=holdout，题库内容（DEV- 前缀）=dev` |
| dev 池 ＋ 声明 `candidate` | ✅ 拒绝：`声明=candidate，题库内容（DEV- 前缀）=dev` |
| candidate 池 ＋ 声明 `dev` | ✅ 拒绝：`声明=dev，题库内容（CAND- 前缀）=candidate` |

### 应放行（一致）——3/3 全部 `rc=0`

| 场景 | 结果 |
|:--|:--|
| holdout 池 ＋ 声明 `holdout` | ✅ 放行，4 条命令 |
| dev 池 ＋ 声明 `dev` | ✅ 放行，4 条命令 |
| candidate 池 ＋ 声明 `candidate` | ✅ 放行，4 条命令 |

### 边界与不误伤——4/4

| 场景 | 结果 | 说明 |
|:--|:--|:--|
| dev 池 不声明 | ✅ `rc=0` | 保持原「按文件名推断」行为（仅提示，不拒绝） |
| candidate 池 不声明 | ✅ `rc=0` | 同上 |
| **v22 池 不声明** | ✅ `rc=0` | **不误伤**（`V22-` 前缀不参与校验） |
| v22 池 声明 `dev` | ✅ `rc=0` | **不误伤**（P4 探针题库仍可用） |
| 空/不存在题库 | ✅ `rc=2` | 「题库解析失败（pool-kind 交叉校验）」 |

---

## 四、边界终核（修复后，审计方实测）

| 项 | 值 | 判定 |
|:--|:--|:--|
| 生产台账 `logs/skill_events.jsonl` sha | `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671` | ✅ **未变**（4 行） |
| `eval/RUN.lock` sha | `889007324f171b89d17e3612…` / mode `-r--r--r--`（444） | ✅ **未变** |
| 生产台账 holdout 计数 | **0** | ✅ 零消耗 |
| dry-run 是否写台账 | `/tmp/x.jsonl` **未创建** | ✅ 零写入 |

**修复前后 sha**：
- 前：`b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992`
- 后：`438405c513a46493fe4ab32e72b2499366f7bb5aaabb7a095ae9352faacf015d`
- 差异：42 行（纯新增校验逻辑，原有逻辑一行未删改）

---

## 五、对既有结论的影响

| 结论 | 是否受影响 |
|:--|:--|
| EPG DEV pilot 24/24 真实调用全过 | ✅ **不受影响**（该批用 `--pool golden_dev.md --pool-kind dev`，一致 ⇒ 新校验放行） |
| EPG 各轮台账的池归属 | ✅ 不受影响（历史台账未受本次校验回溯影响） |
| holdout 零消耗结论 | ✅ **加强**（新增内容侧交叉校验 ⇒ 更难误投） |
| EPG 扩样 8/40 格（已记账） | ✅ 不受影响（`dev_pilot_4arm_ledger.jsonl` 为独立日志） |

---

## 六、遗留（须与 EPG 装置缺陷 #01 一并处置）

| 项 | 状态 |
|:--|:--|
| `sandbox-exec` 全局失效（EPG-DEF-20261204-01） | ⏳ **待何工裁定 B**（倾向：只修不重跑） |
| `ESCAPE_ABS_OPEN` 假阳性（`open('/tmp/…','w')` 误判越界） | ⏳ 同上 |
| **本项（pool-kind 交叉校验）** | ✅ **已修并回归通过** |
