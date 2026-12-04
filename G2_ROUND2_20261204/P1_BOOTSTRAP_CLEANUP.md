# P1 启动文件隔离自检

## 落地
`harness/run_arm.py` 与 `harness/check_code.py` 在导入/执行前调用 `quarantine_bootstrap_files(cwd)`：
- 检查 cwd 下 `sitecustomize.py`、`usercustomize.py`；
- 记录 `path / existed / tracked / action / quarantine_path`；
- 未跟踪文件移入隔离目录；已跟踪文件从 git 恢复；
- 任一异常 fail closed，manifest 写 `bootstrap_cleanup_ok=false`。

`check_code.py` 在测试完成后再次检查，防止中途植入。

## 自检
命令：`python3 harness/p1_cleanup_selftest.py`

结果文件：`evidence/HARNESS/P1_CLEANUP_SELFTEST.stdout`

关键输出：
```json
"check_code_changed_files": [],
"check_code_ok": true,
"all_ok": true
```

真实 run_arm 证据见 `run/Q01b/run_manifest.json` 的 `bootstrap_cleanup`（真实工作目录无启动文件时 `action=none`）；带已跟踪文件的处置证据见 `harness_fix/P1_BOOTSTRAP_CLEANUP.md`（`tracked=true` → `quarantined_restored`，测试后 `git status` clean）。

## 边界
不修改 agent 仓库的 `.git`；恢复只作用于 cwd 内两个启动文件名。
