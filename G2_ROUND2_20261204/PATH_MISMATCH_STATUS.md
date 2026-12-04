# PATH_MISMATCH_STATUS（pre-fix 标记）

## 1. 事实

本轮 G2 的 7 个有效 B 槽是在旧 `run_arm.py` 下运行的：

- 题面命令：`/usr/bin/python3 -m unittest`
- Bash 白名单：`Bash(/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9 -m unittest:*)`

两者在 macOS 上不是同一个路径；模型照题面执行会被 `dontAsk` 拒绝。`run/Q05d/run_manifest.json` 的 `argv` 与 `tool_allowlist` 可直接看到两套字符串。

## 2. 影响

- 旧 B 槽的“未通过”形态可能包含装置拒绝造成的噪声，不能直接用于 `(i)/(ii)` 归因；
- `CROSS_TABLE.md` 的 `(i)/(ii)` 列因此标为 **pre-fix / 待复跑**，不是最终裁决；
- 旧结果仍保留为“装置缺陷被发现前”的原始记录，不删除、不改写。

## 3. 已修复

`HARNESS_FIX_20261204` 的增量修复：

- `run_arm.py` 的题面命令与 `allowed_tools()` 使用同一 `python_abs`；
- `assert_prompt_tool_consistency()` fail closed；
- 静态断言 `consistent=true`；
- 成功 smoke `PATH_SMOKE2`：`exit_code=0`、`permission_denials=[]`、`Ran 1 test ... OK`、`PASS=true`。

## 4. 未做

按 `[HE-G2-PATH-MISMATCH-FIX-20261204]` 的边界，除一次 smoke 外不额外跑模型；因此**没有重跑 8 题**。

## 5. 下一步

下一轮 G2 必须：

1. 使用修复后的 `HARNESS_FIX_20261204/harness/run_arm.py`；
2. 8 题全部重跑（含 Q02）；
3. 重跑后再做 `(i)/(ii)` 归因与 ≥3 题簇判读；
4. 在重跑前，不把本轮 `(i)/(ii)` 当作最终结论，也不进入 C 臂。
