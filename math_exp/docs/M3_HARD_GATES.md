# M3 硬门证据（H1/H2/A 条件）

## H1 — collect 实算代码哈希 + 61 项 FREEZE
- `session.json.generator.files` 钉死 `packet.py` / `verify.py` / `runner.py` 的 sha256。
- `collect` 每次实算三文件哈希并与 pin 比对；同时 `check_freeze()` 重算 61 项题库/提示词。
- 不等时**不进入 verify**，直接 `status=harness_error`，receipt 记 `integrity.problems`。
- 正例：`H1TEST/A-P01` → `integrity.ok=true`，`status=proved`。
- 反例：把 `generator.files["harness/verify.py"]` 改成 64 个 0 → `status=harness_error`，`integrity.problems=["generator_sha_mismatch:harness/verify.py"]`。

## H2 — 超时孤儿进程与缓存
- `run_lean` 超时后 `killpg(SIGKILL)`，再执行 `pgrep -g <pgid>`；结果写入 `timeout_audit`。
- 实测：`timed_out=true, rc=124, timeout_audit={pgid:…, pgrep_checked:true, survivors:[], orphan_free:true}`。
- 临时提交位于 lake build 之外，`cache_scope=temp submission outside lake build; no shared olean write`；不留下可复用的半写 olean。
- 竞态：`killpg` 的 `ProcessLookupError`/`OSError` 被吞掉，随后仍做进程表复核。

## A① 双字段单源
`type_ok = (got == expected)`；`signature_match = type_ok`，无第二处计算。结果中若两者 `is not` 相等，直接 `harness_error`。

## A② tab 口径 / 嵌套缩进
- tab 缩进**显式拒绝**：`status=blocked, reasons=["tab indentation rejected; expand tabs to spaces"]`，不做 8 列猜测。
- 嵌套 `have` + 缩进块实测：`status=proved, type_ok=true, signature_match=true`。
- **26 题全量（路径 b）已完成**：不伪造 26 份求解方提交（自造提交=造题即泄题），改为对 26 个冻结题面全部重编译 `ref_signature` + 缓存复读 + FREEZE 复算。
  实测：`total=26, compiled=26, cache_stable=26, freeze_ok=true, failures=[]`。
- 诚实限定：**求解方多行证明体行为仍是样本级**（P01 nested/tab + M3 三例）；26 题全量是题面/签名/冻结面结论，不是 26 份求解方提交的行为结论。

## A③ 读隔离 / label-free / usage 定位
- `SESSION_PROTOCOL` 增加第六条：只读本任务目录白名单；`eval/`、`problems/`、`results/`、`harness/`、其他会话、台账/答案侧文件一律禁读（不只禁写）。
- `packet.py create` 对求解方可见包整体扫描内容、文件名与顺序，写 `session.json.label_audit`；任务顺序改为 `sha256(session|problem)`，不按 group/provable 排列。
- 实测：`label_free=true, content_hits=[], filename_hits=[]`。
- `usage.json` 只作成本记录；证明状态唯一来源写死为 `verify.py`，不得用 usage 当证明证据。

## meta/ manifest（EPG 线）
- `meta_manifest()` 逐文件枚举 `eval/v2_2_fixtures/meta/*.meta.json`，路径+sha 写入 INSTRUMENT 两段。
- 校验：start 与实算一致、start/end 一致；缺失/非法直接 rc 3。
- 实测：14 个 meta 文件，两段一致，`check_instrument` verdict=OK。
