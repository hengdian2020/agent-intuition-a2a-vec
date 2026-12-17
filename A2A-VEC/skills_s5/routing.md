# S5 路由

触发：输入含 `input/summary.csv` 与 `input/detail.csv` 对账任务 → 仅读一次 `skills/probation/skill_001_monthly_close_recon.md`（若不存在则直接按标准口径做）。
硬约束：禁止执行 `ls` 或搜索 `meta.json`（口径已在题面给出）；并行读完所需文件后一次 `Write claim.json` 立即结束，禁止写后再 `Read claim.json`。
