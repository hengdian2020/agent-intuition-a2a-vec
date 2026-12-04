# 预注册正式封板完成（SEALED v0.5，2026-12-03 16:03）

## 一、结果

**math_exp 预注册已正式封板**：Qoder 终审 **PASS（可转 SEALED）** → WorkBuddy 核 sha 后执行转档 → `SEALED v0.5`。

| 项 | 值 |
|:--|:--|
| 被封正文 | `PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.5.md` sha `8eded2e9f37d6ac2a703044f1294bd8cdbb1813c4a026d975ee1741be2a9d1d2` |
| 复审包 | `PREREG_SEAL_CANDIDATE_v0.5_BUNDLE.zip`（15 成员）sha `60897c23705d602ab2e9979b9f052111cce359d07ab6362b8b1392556d705585` |
| 封板回执 | `math_exp/prereg/SEAL_RECEIPT_20261203.md` sha `87ad179edf9e04ffb8d7e5a965a4b3145868533de288499cac31e3546f7eda5a` |
| 状态转档 | `PREREG_STATUS=SEALED v0.5` / `SEAL_STATUS=SEALED` / `QODER_V0_5=PASS` / `BRANCH_ATTESTATION=BRANCH_A` |
| **`RUN_AUTHORIZED`** | **仍 false** —— 与 SEALED 是两个独立动作 |

**正文逐字节冻结未改**（Qoder 推荐方案：被裁对象与被封对象同一，审计链最干净）；状态转档与裁决只写独立回执，正文 sha 保持有效、已复核未被擅改。若日后改状态字段须走新版本 + 双 sha 登记 + diff 证明。

## 二、封板依据（Qoder PASS 的两条前置）

- **条件(a) 行级指认**：`grep -nE 'check-all|check_all|allowlist|subprocess|importlib' isolation_gate.py` **零命中**；断言1/3 走 `tree_manifest→diff_manifest`；断言4 覆盖三类盲区（删除 / 共有文件内容改动 / 白名单三方比对）且不读 allowlist 快照 → **BRANCH_A 确认，B6 关闭有效**（定性：证据卫生缺陷，非门禁正确性缺陷）。
- **条件(b) 排除治理**：正文 280/288/289 行逐字落地（3 条排除项冻结 + v3 sha 锚定 + 跑批后禁追加 + CR+复审；逐 `(problem,arm,session)` 四字段痕迹 + sha 回填 + `EXCLUSION_TRACE_MISSING` 不得豁免；`--check-all` 失败为设计预期不作门）。
- 三条冻结措辞逐字落地，`QODER-PENDING-01/02/03` 清零。
- 复审包自校验 14/14 OK（SHA256SUMS 自身不自校验，口径正确）。

## 三、证据链（全部本机实算，全 64 位，15 项）

正文 8eded2e9… / 复审包 60897c23… / 分支指认 493c8f25… / 排除清单 aac43b2c… / allowlist v3 5a4112de… / v2 RETRACTED 8413fc5c… / v1 RETRACTED f46115ea… / isolation_gate 077c1e68… / allowlist_hash cceae286… / SELFTEST 18/18 8ba8fc29… / probe v2 3264a951… / probe v1 6e0acccc…（留证不改）/ 预算裁决 71492c36… / CHANGELOG 369b8047…。

**证据基准如实登记**：Qoder 工作区无实体产物，其裁决为**基于本机实算回灌证据的产物级裁决，非独立复算**；但生成器随包交付，任何第三方持包即可复算。

## 四、跑批仍未授权（前置未满足）

- **M3 逐文件清单未产出**（Qoder 裁：不阻断封板、阻断跑批）。须由同一 `allowlist_hash.py` 产出（同源、不得手工补列或反向重建），落盘后回灌 `run_manifest.m3_file_manifest_sha256`。
  命令：`python3 allowlist_hash.py --input PUBLIC_PATH_ALLOWLIST_20261203.json --file-manifest-out PUBLIC_PATH_FILE_MANIFEST_M3.json`
- 另需 P1 第 3 步（引理提取 + 18 题 kernel 泄漏探针）完成并留证。
- 两者齐备后方可另行授权 `run_authorized=true`。**在此之前 pilot 一题不得跑。**

## 五、本轮的三条可复用教训

1. **诚实占位 ≠ 落地**：v0.3 把 Qoder 的逐字冻结措辞留成 `QODER-PENDING` 占位，Qoder 裁 HOLD 并逐句点名缺什么。逐字冻结的意义在防缩略删句——下轮下发给 SCNet 的指令应直接给冻结全文，让它做**文本替换**而非"按意思实现"。
2. **声明的算法 ≠ 实际的生成过程**：allowlist v2 的 `hash_alg` 字段描述的算法复现不出自己的值（穷举 10 种口径 + 读隔离门实际实现全部不命中），Qoder 定性 B6「证据生成缺陷」。**哈希/算法类元数据必须由脚本产出且随产物交付脚本本体**，否则声明与实物的背离本身就是缺陷。
3. **转档会改 sha**：改正文状态字段即使已审 sha 失效。解法是正文逐字节冻结、状态转档写独立回执（被裁对象 = 被封对象）。
