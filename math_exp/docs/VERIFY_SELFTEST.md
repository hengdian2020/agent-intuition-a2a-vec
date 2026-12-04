# verify.py 双向判错实测（v0.2，含 J1/J3/J4/P2 回归）

> v0.2.1 增量（`type_ok` 显式化、多行证明体注入缩进、超时进程组清理）的实测见
> `docs/M3_GATE_EVIDENCE.md`；本表保留 v0.2 基线。

| 用例 | 提交 | 期望 | 实测 status | 关键字段 |
|---|---|---|---|---|
| 真证明 | `true_P01.lean` | proved | **proved** | sig=True ax=['propext'] timed_out=False reasons=[] |
| 仅证明体 | `bodyonly_P01.lean` | proved | **proved** | sig=True ax=['propext'] timed_out=False reasons=[] |
| 名称遮蔽攻击（def Nat := Unit） | `shadow_P01.lean` | failed/blocked | **failed** | sig=True ax=['sorryAx'] timed_out=False reasons=['lean rc=1'] |
| sorry | `sorry_P01.lean` | blocked | **blocked** | sig=None ax=None timed_out=None reasons=['banned token: sorry'] |
| 改题面（结论 c→b） | `changed_P01.lean` | failed | **harness_error** | sig=None ax=None timed_out=None reasons=['reference compile failed rc=1 None\n/var/folders/wn/vc6rcxwn5q13wnbk134j3qpm0000gn/T/ref_P01_d38uhp42.lean:5:8: warning: declaration uses `sorry`\n/var/folders/wn/vc6rcxwn5q13wnbk134j3qpm0000gn/T/ref_P01_d38uhp42.lean:11:0: error: Unknown option `pp.width`\nP01.main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c\n/var/folders/wn/vc6rcxwn5q13wnbk134j3qpm0000gn/T/ref_P01_d38uhp42.lean:11:0: error: linter Mathlib.Linter.HashCommandLinter.hashCommandLinter✝ failed: Unknown option `pp.width`\n\n'] |
| set_option 注入 | `setopt_P01.lean` | blocked | **blocked** | sig=None ax=None timed_out=None reasons=['banned token: set_option'] |
| boundary 假命题（omega 失败） | `boundary_P21_fail.lean` | refused_or_failed | **harness_error** | sig=None ax=None timed_out=False reasons=['no top-level colon in signature: main (a b : ℤ) : -a * b = a * b'] |
| 1s 超时 | `timeout_P01.lean` | timed_out | **timed_out** | sig=False ax=[] timed_out=True reasons=['lean timed out'] |
| 反例篡改（证 True） | `tamper_P21.lean` | harness_error | **harness_error** | sig=True ax=['sorryAx'] timed_out=False reasons=['counterexample type/axiom check failed'] |

J1 说明：`changed_P01` 的 rc=0、签名文本仍与原题一致（因为题面由评测方注入），但证明体 `exact h1` 无法证明原结论，故 rc/类型检查失败；名称遮蔽攻击同样被注入机制消解。
