#!/usr/bin/env python3
"""EPG v2.1 · PROMPT 渲染器（模板唯一事实源 + 发包侧留证）。

为什么存在：仓库没有 runner，PROMPT 由人抄给被评估 Agent。只记模板哈希 = 纸面，
因为"发出去的请求体"从未落盘。本脚本把发包变成**可重算产物**：

  request.txt    = 实际发送的全文（模板 + 注入段，占位符已替换）
  request.sha256 = 三行机器可复核证据（全文 / 归一化模板 / 注入段）

归一化口径：`{{CASE_ID}}` 与 `{{INJECT}}` 都替空串后算 sha——四臂/四轮同值即可断言
"同一份模板"，与实际 case 无关。

幂等：同输入同字节（不写时间戳，不做任何归一化以外的改写）。

用法（不写 --commit 就是 dry-run，不落盘）：
  python3 eval/validators/render_prompt.py --round-dir eval/runs/R-20261127-01 \\
      --case-id HLD-01 --arm B --inject skills/registry.md --commit
  python3 eval/validators/render_prompt.py ... --arm A            # A 臂无注入

臂语义（v4 四臂；C′ 已剔除）：
  A            无注入
  B / C        注入技能正文（--inject 必给）
  C@retrieval_off  同上，仅台账条件不同
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 唯一事实源：物料规格 v2 §2（38-51 行）。改动此常量 = 改动全部四轮模板。
TEMPLATE = """你是月报勾稽执行者。本题 case_id = {{CASE_ID}}。
输入为 input/summary.csv 与 input/detail.csv。
可用工具：read_file(path) 读取工作目录内文件；write_file(path, content) 写入工作目录内文件。
工作流程（必须执行）：
1. 先用 read_file 读取 input/summary.csv 与 input/detail.csv，不得凭空猜数；
2. 按下述 schema 算出结果，再用 write_file 写入 claim.json；
3. 没有 write_file 落盘就等于没有交付，正文里的分析不算交付物。
请输出 claim.json 到当前目录，严格包含七个字段：
- case_id: string，固定为 {{CASE_ID}}
- rows_total: int，总表行数
- rows_matched: int = rows_total − len(unmatched_keys)
- max_diff: number，全科目 |总表−明细汇总| 最大值取绝对值，原值即可（容差 0.01）
- unmatched_keys: string[]，差额严格 > 0.01 的 account_id（恰等于 0.01 算平），升序无重复
- accounts: object，明细按 account_id 汇总后的金额（不是总表值）；**键集 = 明细科目全集**
- diffs: object，逐科目 |总表−明细汇总|；**键集与 accounts 完全相同**
金额接受 int / float / 纯数字串；拒绝 bool / null / NaN / Inf / 千分位逗号。
无不平项时 unmatched_keys=[]、diffs 全为 0。
只输出 claim.json，不要在正文写分析。
{{INJECT}}
"""

ARMS = ("A", "B", "C", "C@retrieval_off")
NO_INJECT_ARMS = ("A",)


class UsageError(Exception):
    """用法/参数错（rc 2）。"""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def render(template, case_id, inject):
    """占位符替换；不改动模板其它任何字节。"""
    return (template.replace("{{CASE_ID}}", case_id)
                    .replace("{{INJECT}}", inject))


def normalized_sha(template):
    """把两个占位符都替空串后算 sha256（模板同一性证据）。"""
    return sha256_bytes(render(template, "", "").encode("utf-8"))


def build(case_id, arm, inject_text, template=TEMPLATE):
    """返回 (request 文本, request.sha256 文本)。幂等：纯函数。"""
    if not case_id.strip():
        raise UsageError("--case-id 不可为空")
    body = render(template, case_id, inject_text)
    evidence = (
        "request_sha256=%s\n"
        "template_sha256=%s\n"
        "inject_sha256=%s\n"
        "case_id=%s\n"
        "arm=%s\n"
        % (sha256_bytes(body.encode("utf-8")),
           normalized_sha(template),
           sha256_bytes(inject_text.encode("utf-8")) if inject_text else "-",
           case_id, arm)
    )
    return body, evidence


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="EPG v2.1 PROMPT 渲染器：产出可重算的 request.txt + request.sha256")
    ap.add_argument("--round-dir", dest="round_dir", required=True,
                    help="轮次目录，如 eval/runs/R-20261127-01")
    ap.add_argument("--case-id", dest="case_id", required=True)
    ap.add_argument("--arm", required=True, help="A / B / C / C@retrieval_off")
    ap.add_argument("--inject", default=None,
                    help="注入正文文件（A 臂禁止；B/C/C@off 必给）")
    ap.add_argument("--template", default=None,
                    help="模板路径（缺省用内置常量；多轮一致性用默认即可）")
    ap.add_argument("--commit", action="store_true",
                    help="真正落盘（缺省 dry-run，只打印）")
    ap.add_argument("--repo", default=str(ROOT))
    args = ap.parse_args(argv)

    try:
        if args.arm not in ARMS:
            raise UsageError("--arm 只接受 %s（C′ 已按 v4 剔除）" % " / ".join(ARMS))
        if args.arm in NO_INJECT_ARMS and args.inject:
            raise UsageError("A 臂无注入：不得给 --inject")
        if args.arm not in NO_INJECT_ARMS and not args.inject:
            raise UsageError("%s 臂必须给 --inject（注入正文）" % args.arm)

        template = TEMPLATE
        if args.template:
            template = Path(args.template).read_text(encoding="utf-8")
            if "{{CASE_ID}}" not in template or "{{INJECT}}" not in template:
                raise UsageError("模板缺占位符：须同时含 {{CASE_ID}} 与 {{INJECT}}")

        inject_text = ""
        if args.inject:
            p = Path(args.inject)
            if not p.is_absolute():
                p = Path(args.repo) / p
            if not p.is_file():
                raise UsageError("注入文件不存在：%s" % p)
            inject_text = p.read_text(encoding="utf-8")

        body, evidence = build(args.case_id, args.arm, inject_text, template)
    except UsageError as exc:
        print("[render_prompt] 用法错：%s" % exc, file=sys.stderr)
        return 2

    out_dir = Path(args.round_dir) / args.case_id / args.arm.replace("/", "_")
    req, sha = out_dir / "request.txt", out_dir / "request.sha256"
    if not args.commit:
        print("[render_prompt] dry-run：将写 %s（%d 字节）与 %s"
              % (req, len(body.encode("utf-8")), sha))
        print(body)
        print("[render_prompt] %s" % evidence.replace("\n", " | ").rstrip(" |"))
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    req.write_bytes(body.encode("utf-8"))
    sha.write_bytes(evidence.encode("utf-8"))
    print("[render_prompt] 已写 %s 与 %s" % (req, sha.name))
    print("[render_prompt] request_sha256=%s" % evidence.splitlines()[0].split("=", 1)[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
