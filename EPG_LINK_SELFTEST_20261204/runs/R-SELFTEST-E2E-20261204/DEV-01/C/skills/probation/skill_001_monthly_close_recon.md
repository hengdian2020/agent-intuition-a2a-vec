---
skill_id: "skill_001_monthly_close_recon"
skill_version: 2
status: "probation"
created_at: "2026-11-24"
requires_tools: ["read_file", "run_python"]
writes_global: false
conflicts_with: []
freq: normal
---

# Skill 名称：财务月报交叉勾稽检查

## 1. 路由触发条件
- 当任务包含以下特征时加载：
  - 输入包含多张财务/运营 CSV 或 Excel 表格
  - 需要输出汇总表或同比环比分析

## 2. 反向边界 / 禁止触发
- 仅做纯文本润色时禁止加载
- 原始数据缺失关键主键字段时直接报错

## 3. 核心规程步骤
1. 先做边界检查：核对总行数、币种、空值率
2. 执行动作：对多表做交叉勾稽，标记不平项
3. 兜底校验：交付前核对借贷平衡

## 4. 确定性校验器
- 校验脚本：`eval/validators/check_recon.py`——**本 Skill 的专用验收器 + 样板**，仅服务 `probe/P-01`，不是全局护栏；其他 Skill 不得直接复用其判定码。
- 验收标准：`--input probe/P-01/input --expect rc0` → 判定 `PASS(0)` 且进程退出码 0；反例 `--expect rc1` → 判定 `TOLERANCE(4)` 且 `expect_satisfied=true`。
- 自报边界：验收器只返回退出码 + `recon_report.json`；**`validator` 事件由外部 runner 写入**，Skill 自身不写台账（红线 5）。
