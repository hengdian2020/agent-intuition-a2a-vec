# 根目录路径边界说明（防 a2a_vec / A2A-VEC 混淆）

> 建立于 2026-12-04，针对 P2-8「双目录同名异大小写并存」风险。
> 目的：**不重命名、不动代码**，只把两者的职责边界写死，并用脚本持续检测误用。

## 一、两者是不同性质的东西，绝不可混用

| 目录 | 性质 | 内容 | 引用量 |
|:--|:--|:--|--:|
| `a2a_vec/` | **Python 源码包**（有 `__init__.py`） | 可执行代码：`m3/`、`m2/`、`calibration/`、`tests/` | 109 处（导入路径 `from a2a_vec.… import …`） |
| `A2A-VEC/` | **文档/收口件仓**（无 `__init__.py`） | 快照 zip、`GAPS.md`、`receipts/`、`RUN_RECORD.md`、`SOURCE_HASHES.md` | 23 处 |

**关键事实**：`a2a_vec/` 是**导入路径的一部分**，改名字会直接破坏所有 `from a2a_vec.… import …`（109 处引用）以及 v5 快照的 MANIFEST 校验。
⇒ **本项不采用「重命名」方案**。改名不是止血，是制造新事故。

## 二、真正的风险是什么

不是「同名」，而是**看起来同名** ⇒ 人工/脚本可能把二者搞混，产生两类具体故障：

| 故障模式 | 表现 | 已发生过的实例 |
|:--|:--|:--|
| **误把文档仓当源码仓** | 在 `A2A-VEC/` 里找 `record_loader.py` 找不到 ⇒ 误判「loader 不存在」 | **P0-1 的发现路径**：审计方一度需要确认 loader 到底在哪个目录 |
| **误把源码仓当快照** | 在 `a2a_vec/` 里找 `GAPS.md` / `receipts/` 找不到 ⇒ 误判「收口件缺失」 | P0-1 排查期的同类困扰 |
| **大小写不敏感 ⇒ 路径写错不报错** | macOS APFS 默认大小写不敏感，`cd a2a-vec` 与 `cd A2A-VEC` 可能命中同一目录，**shell 不报错、结果却指向另一处** | 由 `check_path_confusion.py` 持续检测 |

## 三、约定（自本文件起生效）

1. **源码只在 `a2a_vec/`**；**收口件、快照、receipts 只在 `A2A-VEC/`**。
2. **引用快照时必须带版本目录**，不得写 `A2A-VEC/snapshot/…` 这种裸路径 ⇒ 唯一合法形态是 `A2A-VEC/m4_audit_snapshot_<日期>_<版本>/snapshot/a2a_vec/…`。
3. **M4 开工代码基线 = `a2a_vec/`**（已与 v5 快照同步，84/84，见 §四）。
4. 任何「某文件不存在」的结论，**必须先跑 `check_path_confusion.py`** 排除路径混淆，再下判断。

## 四、当前同步状态（2026-12-04 已闭合 P0-1）

主目录 `a2a_vec/` 已从 v5 快照同步 4 个文件，**84/84 OK**，`diff -rq` 零差异：

| 文件 | 状态 |
|:--|:--|
| `a2a_vec/m3/record_loader.py` | ✅ 新增（HG-4 唯一执行侧加载入口） |
| `a2a_vec/tests/test_m4_hg4.py` | ✅ 新增（4 条负例） |
| `a2a_vec/m3/__init__.py` | ✅ 对齐（补 `load_eval_records` 导出） |
| `a2a_vec/tests/run_tests.py` | ✅ 对齐（纳入 `TestM4Hg4Loader`） |

**HG-4 R3 静态证据（主目录侧，2026-12-04 实测）**：

```text
$ grep -rn "EvalRecord(" a2a_vec --include='*.py' | grep -v tests
a2a_vec/m3/record_loader.py:141:        loaded.append(EvalRecord(**kwargs))

$ grep -rn "load_eval_records" a2a_vec --include='*.py' | grep -v tests
a2a_vec/m3/record_loader.py:104:def load_eval_records(records_path: str, pairs_path: str) -> List[EvalRecord]:
a2a_vec/m3/record_loader.py:151:        loaded = load_eval_records(args.records, args.pairs)
a2a_vec/m3/__init__.py:8:from a2a_vec.m3.record_loader import RecordLoadError, load_eval_records  # noqa: F401
a2a_vec/m3/__init__.py:22:    "load_eval_records",
```

⇒ 第一条计数 **1**（唯一构造点成立）；第二条计数 **4**（loader/CLI/导出；**跑批模块尚未建立** ⇒ R3 仍为 `PARTIAL`，须待 M4 交付时勾选，**不因本次同步而改判**）。

## 五、持续检测

```bash
python3 check_path_confusion.py          # 在项目根执行
```

检测三件事：① 两个目录是否仍并存；② 是否出现新的「裸快照路径」引用；③ 主目录 `a2a_vec/` 与 v5 快照是否仍零差异。
退出码 0 = 通过；1 = 发现漂移。
