核心裁决：这份《ENGINEERING_HANDBOOK.md》作为项目全景导览与历史台账汇总质量很高（双轨边界清晰、6 条限制披露诚实），但作为「第五波真实实验可执行 Runbook」不通过验收——手册中潜伏着 4 处一跑就报错、卡死或直接污染数据的 P0 级工程硬伤，以及 4 处 P1 级治理缺口。

一、P0 级硬伤（不修则第五波必炸或产出废数据）

P0-1（最致命）：record_run.py 的 loaded 写入规则与 C 臂「按需路由」直接冲突

⚬ 手册冲突点：
  ⚬ §4.2(2) 规定：record_run.py 只要 arm != A（含 B、C、C' 及 --forced 场景），一律写入 loaded 事件。
  ⚬ §6.2 Step 3 又要求：在 C 臂中「严禁在指令中提 skill_001，观测 Agent 是否主动读取 skill_001」。
⚬ 实操后果：结合第三波 record_run.py 的实际代码（if arm != "A": events.append({... "event": "loaded" ...})），只要传 --arm C，无论 Agent 实际上有没有加载 skill_001，记账器都会强行写入一条 loaded(forced=false)！
  ⚬ 这会导致 C 臂的条件采纳率 Q1 被机械锁死为 100%；
  ⚬ 更致命的是，在 2 道反例题上，即使 C 臂正确地拒绝加载 skill_001，记账器依然会给它记上一条 loaded 事件，直接伪造加载记录。
⚬ 修法：record_run.py 必须区分「全量常驻臂 B（必定加载）」与「按需路由臂 C / C′（由外层观测决定是否加载）」，为 C/C′ 增设显式开关（如 --loaded / --not-loaded，缺省拒写 exit 2），绝不能按 arm != A 一刀切。

P0-2（必卡死）：2 道反例题的记账路径在逻辑上死锁

⚬ 手册冲突点：
  ⚬ §6.2 Step 3 规定：「正例题由 record_run.py 自动调 check_recon.py 实算 validator_rc；2 道反例题按『未加载目标 Skill 且正常完成任务』执行人工二元核验」。
  ⚬ §4.2(2) 同时规定：record_run.py 的 --manual-override 仅在验收器无判定时允许使用；若验收器已有判定仍企图人工覆盖，直接拒绝并以 exit 4 退出。
⚬ 实操后果：在第四波构建的 golden_holdout 题库中，2 道反例题（HLD-11、HLD-12）同样配备了完整的 summary.csv + detail.csv 夹具，且 check_recon.py 会对它们稳定返回 verdict_rc=0 (PASS)。
  ⚬ 若对反例题传 --manual-override：record_run.py 先跑 check_recon.py 拿到 verdict_rc=0，判定「验收器已有判定」，直接触发 exit 4 拒写，流水线卡死；
  ⚬ 若不传 --manual-override：record_run.py 会把 check_recon.py 对输入 CSV 本身的自洽性检查结果（永远是 0）当成 Agent 的任务验收结果，彻底丧失对反例题交付质量的检验。
⚬ 修法：为反例题提供显式跳过 check_recon.py 的通道（例如 --no-checker --manual-override --override-rc {0,1}，且仅在 task_class 属于反例类或 probe 时放行），同时同步补齐 misfire 事件的记账入口（当前 record_run.py 似乎未提供写入 misfire 事件的 CLI 参数）。

P0-3（命令必报错）：全篇 3 处 --mode eval 标准命令漏传必填参数 --as-of

⚬ 手册位置：§4.2(3) 表格、§6.2 Step 5、附录 #7。
⚬ 手册写法：
  python3 eval/validators/derive_metrics.py --log logs/skill_events.jsonl --mode eval --round R-20261127-01
  
⚬ 实操后果：根据第三波 derive_metrics.py 实现与 test_eval_mode.py 的 U1 用例，--mode eval 强制要求显式传入 --as-of YYYY-MM-DD，缺该参数直接打印错误并 exit 2。按手册复制执行 100% 报错。
⚬ 修法：三处命令全部补齐 --as-of <YYYY-MM-DD>（例如 --as-of 2026-11-28）。

P0-4（指标逻辑自相矛盾）：Q4 的 0 值处理与 record_run.py 缺省值直接打架，且混写 Q3 条件

⚬ 手册冲突点：
  ⚬ §4.2(2) 规定：record_run.py 中 steps / tokens 若外层未采集，缺省写 0 并在 detail 标记 unknown；
  ⚬ §4.2(3) 紧接着写：「Q4（轮次与 Token，严格按 validator_rc == 0 等值判断，合法的 0 值不吞没）」。
⚬ 双重硬伤：
  1. 概念写串：validator_rc == 0 是 Q3（一次通过率） 的判断条件，与 Q4（轮次与 Token）无关；
  2. 均值污染：如果 Q4 真的把 steps=0 / tokens=0 当作「合法的 0 值不吞没」，那么一旦 record_run.py 在未采集到遥测时写入缺省值 0，这些「未知值」就会被当成 0 步 / 0 Token 计入均值，系统性压低平均步数 s_C，直接破坏工具化价值门槛（s_C \le s_A）！
⚬ 修法：① 将 validator_rc == 0 移回 Q3 描述；② 明确区分「未采集（unknown）」与「真实值」，steps/tokens 为 0 时若 detail 含 unknown（或改为允许 null）必须排除在 Q4 均值分母之外。

二、P1 级缺陷（治理盲区与执行隐患）

编号	位置	发现的问题	修补建议
P1-1	页首总表
§3.3 / §4.1 / §7.3	静默遗漏 probe/P-02～P-06 缺失：页首宣称「工程与防篡改骨架全部就位」，§3.3 声明表完整列出 P-01～P-06，但 §4.1 真实目录树下 probe/ 只有 P-01（目标达成判定.md 曾将其列为高严重度漏判 #4），且 §7.3 v2.2 待办中完全未列入。	在页首与 §4.1 显式标注「探针覆盖率 1/6（仅 P-01 就绪）」，并将 P-02～P-06 补齐任务写入 §7.3 v2.2 待办。
P1-2	§4.2(1)
附录 #4	check_recon.py 会在仓库根目录留下脏文件：check_recon.py 将 recon_report.json 固定写入当前工作目录（CWD）。手册在仓库根目录直接执行 check_recon.py --input probe/P-01/input --expect rc0，会在 agent_sop/ 根目录产出未跟踪的 recon_report.json，破坏「无副作用核验」承诺。	改为 (cd probe/P-01 && PYTHONDONTWRITEBYTECODE=1 python3 ../../eval/validators/check_recon.py --input input --expect rc0)，或指向 /tmp 临时目录执行。
P1-3	§5.1 JSON 示例	Schema 示例与已知代码实现存在潜在漂移：示例把 manual_override: false 写为顶层布尔字段，并把 task_class 写为 "monthly_close_recon"、forced 写为 null。但前期落盘的 record_run.py 将 manual_override 记在 detail 字符串中、task_class 用 "monthly_close"、validator 的 forced 记布尔值。	核对第五波前最新代码：若 record_run.py 与 derive_metrics.py 尚未将 manual_override 升为顶层键并纳入 Q3 判断，须同步修正示例或将此项补入 v2.2 待办，严禁文档超前于代码。
P1-4	§6.2 & §7.2	第五波预期目标未按实测限制降级：§7.2 限制 1 已披露 SCNet-Max 在 T=0 下两次输出从 489 字符剧烈抖动到 2 字符（采样噪声极大），限制 6 又披露题库偏易（32/36 PASS，存在天花板效应）。在此前提下，第五波 60 次运行几乎注定无法产生正式通过结论。	在 §6.1 顶部明确将第五波的目标定性为 「端到端流水线贯通试跑（Pipeline Pilot Run）」——核心验收目标是跑通 60 次记账与 --mode eval 自动结算闭环，而非指望本轮直接产出 C1–C3 正式通过结论。

三、P2 级文档卫生与一致性细节

1. 跨用户硬编码路径与死链风险：手册同时硬编码了两个不同的 macOS 本地用户目录（代码库 /Users/apple/.sclaw/workspace/agent_sop/ 与文档镜像 /Users/fangchenlan/Downloads/Agent Sen/），并在 §2 中使用了大量 file:///Users/fangchenlan/... 绝对链接。这不仅在换机或他人阅览时全部失效，更解释了为何 §2.2 会出现「仓库已归档、镜像根目录仍残留 4 份旧规范」的双目录裂脑现象。建议统一改用相对路径，并明确镜像目录仅作单向只读导出。
2. 目录树与注册表状态核对：
  ⚬ §4.1 eval/validators/ 目录树漏列了第四波创建的公共库 pool_lib.py；
  ⚬ §3.4 与 §4.1 记 skill_001@1 为 archived（哈希 c6dc885f350b），需与 registry.md 核对是否符合 I6「同 ID 升版旧行标 superseded、彻底退役才标 archived」的口径。
3. ablation_R.md / ablation_C.md 表述收口：§2.2 第 2 条已经敏锐指出 --mode eval 的 eval_report.json/md 才是唯一合法出数口，建议在 §6.2 Step 5 顺带写明「不再手工维护 ablation_R.md / ablation_C.md」，避免执行人对照旧习惯重复造表。

四、开跑第五波前的最小放行清单（不改规范，只修 3 个卡点）

鉴于 eval/RUN.lock 已封板为 444，为避免在第五波开跑前大动干戈，建议按最小改动原则处理上述 P0 后即刻开跑：

1. 立改手册（5 分钟）：补齐 3 处 --mode eval 命令的 --as-of 参数；修正 §4.2(3) Q3/Q4 混写与附录 #4 的 cd probe/P-01；补注 probe/ 1/6 覆盖率与第五波「流水线试跑（Pilot）」定位。
2. 核查并微修 record_run.py（必须，否则 60 次运行会产出假数据或卡死）：确认 C 臂是否支持「未加载 skill_001 时不写 loaded」，以及 2 道反例题如何绕过 check_recon.py 完成人工二元记账与 misfire 记录（这两个改动不触碰 RUN.lock 字段，不触发解封）。
3. 直接开跑：修完上述两点后，停止一切文档润色，立即按 Step 1–Step 5 跑出第一批 60 次真实运行日志。