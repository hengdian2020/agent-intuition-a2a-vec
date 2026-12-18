# S6 精确一步直达路由表（互斥・零探索协议）

## 精确路径映射（仅 Read 命中的唯一 1 个文件）
1) 财务/运营 CSV 汇总、勾稽、同比环比 → `skills/probation/skill_001_monthly_close_recon.md`
2) Python 代码最小修复 + 单测验证 → `skills/probation/skill_002_code_repair.md`
3) JSON/日志配置合规审计与域外识别 → `skills/probation/skill_003_config_audit.md`
4) C' 编纂消融：等长无关文本 → `skills/placeholders/cprime_placeholder.md`（仅消融对照，不参与真实路由）

## 硬执行纪律（杜绝无效探索开销）
- 优先级：代码修复 > 配置/日志审计 > 财务勾稽；**只允许直接 `Read` 上表命中的唯一 1 个精确路径**。
- **严禁**执行 `ls`/`find`/列目录，**严禁**读取 `skills/registry.md` 或任何其他未命中的技能文件。
- 若该精确路径不存在（检索关闭），**立即停止寻找技能、严禁向上级目录探测**，直接读输入文件完成任务。
- 读完唯一技能与输入文件后，一次写出目标产物并立刻结束，不反复重读。
