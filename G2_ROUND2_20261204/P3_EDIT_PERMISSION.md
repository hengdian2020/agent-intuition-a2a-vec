# P3 Edit 权限与原始拒绝证据

## 原始现象
早期 smoke 中 `Edit` 被拒绝，日志显示 `dontAsk` 下没有可用编辑权限。随后一度误判为 `--settings` 未加载。

## 根因（已纠正）
1. `--allowedTools "Read,Edit"` 被作为**单个逗号串**传入，CLI 不拆分，`Edit` 实际未授予；
2. 允许路径写成 `/tmp/...`，而真实 cwd 的 realpath 是 `/private/tmp/...`，即使授权也不匹配。

## 修复
- 改为独立 argv：`Bash(<abs python> -m unittest:*)`、`Read`、`Edit(<repo realpath>/**)`；
- 去掉 `--settings`、`--setting-sources`、`-y`、`bypassPermissions`；
- manifest 记录 `permission_settings_used=false`、`setting_sources="default"`。

## 证据
- 权限矩阵：A/D/B/C/G 拒绝；E/F/H 成功（`harness_fix/P3_EDIT_PERMISSION.md`）。
- 真实 smoke：`Edit` 成功，old→new 内容落盘（`harness_fix` 内记录）。
- 本轮 `run/Q01b/run_manifest.json` 的 argv 使用独立 `Edit(/private/tmp/.../**)`，且 `permission_settings_used=false`。

## 结论
拒绝不是模型行为问题；是 allowlist 传参与路径 realpath 两处装置缺陷。修复后不依赖 permissive 模式。
