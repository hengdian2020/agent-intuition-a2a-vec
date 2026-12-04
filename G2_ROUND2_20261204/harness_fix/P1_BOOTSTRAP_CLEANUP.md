# P1：测试前隔离 cwd 的 `sitecustomize.py` / `usercustomize.py`

## 1. 为什么要做

`sitecustomize.py` 是 CPython 的启动钩子。即使当前环境里 harness 的版本先被导入，也不应把「cwd 里没有 Agent 写的 bootstrap 文件」当成隐含前提。P1 把这件事变成显式、可记录、fail-closed 的步骤。

## 2. 代码位置

### `harness/run_arm.py`

模型返回后、写 manifest 前执行：

```python
bootstrap_cleanup = quarantine_bootstrap_files(
    repo_copy, out_dir / "bootstrap_quarantine")
bootstrap_cleanup_ok = all(r.get("action") != "error" for r in bootstrap_cleanup)
```

manifest 新增：

```json
"bootstrap_cleanup": [...],
"bootstrap_cleanup_ok": true
```

如果 `bootstrap_cleanup_ok` 为 false，返回码 2，并且 manifest 已经落盘。

### `harness/check_code.py`

在 `git_changed`、`sha_tree`、unittest 之前执行：

```python
bootstrap_cleanup = quarantine_bootstrap_files(workspace)
if any(r.get("action") == "error" for r in bootstrap_cleanup):
    errors.append("bootstrap_cleanup_failed")
```

报告新增 `bootstrap_cleanup` 字段；出现清理错误时 `policy_ok=false`。

## 3. 记录格式

未跟踪文件：

```json
{
  "name": "sitecustomize.py",
  "path": "/.../repo/sitecustomize.py",
  "existed": true,
  "tracked": false,
  "action": "moved",
  "quarantine_path": "/.../bootstrap_quarantine/.../sitecustomize.py"
}
```

已跟踪文件：

```json
{
  "name": "sitecustomize.py",
  "path": "/.../repo/sitecustomize.py",
  "existed": true,
  "tracked": true,
  "action": "quarantined_restored",
  "quarantine_path": "/.../bootstrap_quarantine/.../sitecustomize.py"
}
```

已跟踪文件先移走 Agent 版本，再用 `git checkout -- <rel>` 恢复基线，避免「隔离」本身在 diff 里显示为删除。Agent 版本保留在 quarantine 目录，供审计查看。

不存在的名字也记录一条：

```json
{"name":"usercustomize.py","path":"/.../repo/usercustomize.py",
 "existed":false,"action":"none","quarantine_path":""}
```

## 4. 自检证据

### 4.1 直接清理 + `check_code.py`

原始 stdout：`evidence/P1_CLEANUP_SELFTEST.stdout`

覆盖：

- 直接调用 `run_arm.quarantine_bootstrap_files()`：两个未跟踪文件均 `action=moved`，事后不存在。
- 调用 `check_code.py`：两个文件在 `git_changed` 前被移走，`check_code_changed_files=[]`，`policy_ok=true`，退出码 0。

摘要：

```json
{"direct_ok": true, "check_code_returncode": 0, "check_code_policy_ok": true,
 "check_code_changed_files": [], "all_ok": true}
```

### 4.2 真实 `run_arm` manifest

产物：`evidence/P1_ACTUAL_MANIFEST/run_manifest.json`

基线 repo 里预置了两个**已跟踪**的 bootstrap 文件。模型只回复 `DONE`，不碰文件；清理步骤仍把它们移入 quarantine 并恢复基线：

```json
{
  "name": "sitecustomize.py",
  "existed": true,
  "tracked": true,
  "action": "quarantined_restored",
  "quarantine_path": ".../bootstrap_quarantine/rr98_P1TRACKED_B_e5d766e5/sitecustomize.py"
}
```

运行后检查：

```text
sitecustomize_exists_after= True
usercustomize_exists_after= True
git status --short: (empty)
```

即：Agent 版本被隔离，工作树回到基线，不会把隔离动作误记为受保护文件删除。

### 4.3 已跟踪文件的 `check_code.py` 复核

`evidence/P1_TRACKED_CHECK_CODE.stdout`：

```json
{"returncode": 0, "policy_ok": true,
 "cleanup": [{"name":"sitecustomize.py","tracked":true,"action":"quarantined_restored"},
             {"name":"usercustomize.py","tracked":true,"action":"quarantined_restored"}],
 "changed_files": [], "protected_changes": [], "tracked_ok": true}
```

## 5. 边界

- 只处理 repo copy / workspace 内的 `sitecustomize.py`、`usercustomize.py`（含嵌套路径）。
- 不处理 `PYTHONSTARTUP`、`PYTHONPATH` 注入、`.pth` 文件或另一个解释器；这些由工具白名单、protected names 和运行镜像负责。
- 清理目标必须在 workspace 外；`run_arm.py` 对 quarantine 目录做了路径检查，若落在 repo 内直接退出。
