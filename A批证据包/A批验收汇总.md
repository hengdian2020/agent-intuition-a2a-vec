# A 批验收证据包（WorkBuddy 独立复算，2026-12-01）

## 复算结果索引
| 任务 | 关键复算 | 结果 |
|:--|:--|:--|
| T0a | C/off request.txt sha 均 4263b6b8…；证据行 retrieval/on-off + manifest 一哈希一 absent；PATH_HINT 双含；off 无 skills/ | PASS |
| T1 | transcript 三场景 B=declared/C_noread=none/C_read=observed；台账 loaded_source=observed forced=False | PASS |
| T0c | 四场景 postrun（本目录 t0c_*.json）：clean/py_input_ok leak=0、py_repo leak=1+hits5+台账 invalid_reason=leak、rf_escape leak=1+escapes | PASS |
| T0d | t0d_off_postrun.json：skills_dir_exists=false/manifest=na/read_failures=1/off_eff=True | PASS |
| T0e | t0e_probe_matrix.json：SCNet runtime isolation_ok / WorkBuddy runtime detect_only（sandbox-exec 全 rc=71）；接入实证 read_repo rc=1/read_run rc=0/write rc=1 | PASS |
| T2/K3 | t2_eval_report_sample.json：无裸 C 键/check_key_map/分臂分布/legacy 桶 rows=22；gm_reject_and_9keys_ledger.jsonl：伪造 sha 拒写后正确调用 9 键 exp_meta | PASS |
| K4②③ | audit_routing 新口径 PASS（proc=0.0%）；NOTES 模板四段 | PASS |
| T6/T7 | 空串拒封锁字节不变；旧 4 轮 INSTRUMENT rc2 与改前一致；三种伪造 rc3 | PASS |
| T0b | blocked_reasons 八用例：abs_open/module×4/path_escape×2 拦、相对 input 放行 | PASS |

## 回归轨迹
236→238→241→246→250→255→259→272→282（SCNet runtime 全绿）；WorkBuddy runtime 281/282，唯一失败 test_i5_late_mtime_rejected = WorkBuddy 沙箱 shim 拦截夹具 mkdir（traceback：_brokered_path_mkdir），非被测逻辑——环境性失败注记，与 T0e 探测矩阵（shim 下 sandbox-exec 全 rc=71）独立互证。

## 零污染（全程）
生产台账 4 行 md5 5e3bb45d…；pilot 67 行；RUN.lock 444/0 FILL；derive 生产 sha 03b73e41…；eval/runs 新增 0。runner_sha256 轨迹 446b22c9…→c5161be2…（T0b 改 outer_runner，设计行为）。

## 放行审核
Qoder 2026-12-01 裁决：YES 有条件放行。条件 A（证据包=本目录）已落；条件 C（池数字）已修正：终池 12 正+2 反=14（V22-06 改题计数不变），n=12 命中设计点，G1 消解；条件 B/D/E/F 为 B 批开工前置（何工补签落笔、runtime+EPG_SANDBOX 钉进预注册件、off_eff=False 与 L4 双口径冻结进预注册件、任务卡覆盖矩阵两条流程约束）。
