#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B1: declaration-level target-overlap audit (read-only, no inference calls).

Only problem statements are read.  The proof body after `:= by` is discarded
before the generated Lean file is written; no proof source is read.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "problems" / "dev"
HOLDOUT = ROOT / "problems" / "holdout"
MATHLIB = ROOT / "lean" / "mathlib4"
LAKE = Path.home() / ".elan" / "bin" / "lake"
OUT_LEAN = ROOT / "audit" / "DeclOverlapGenerated.lean"
OUT_JSON = ROOT / "audit" / "DECL_OVERLAP_AUDIT.json"
OUT_MD = ROOT / "audit" / "DECL_OVERLAP_AUDIT.md"
BOUNDARY = [f"P{i:02d}" for i in range(21, 27)]
PROP_HEADS = {
    "Dvd.dvd", "Eq", "LE.le", "LT.lt", "Set.Subset", "And", "Or", "Iff",
    "Not", "Nat.ModEq", "Ne", "Membership.mem", "HasSubset.Subset",
}
FORBIDDEN_CALL_TOKENS = (
    "openai", "anthropic", "chat/completions", "api_key", "codebuddy",
    "workbuddy", "dsh", "dashscope", "deepseek",
)


def extract_statement(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    m = re.search(r"(?ms)^theorem\s+main\b(.*?):=\s*by\b", text)
    if not m:
        raise SystemExit(f"cannot parse theorem statement: {path}")
    sig = m.group(1).strip()
    # The proof body starts at `:= by`; it is deliberately never read.
    if "sorry" in sig or ":= by" in sig:
        raise SystemExit(f"statement parse leaked body: {path}")
    return sig


def build_targets() -> List[Dict[str, str]]:
    targets = []
    for group, base in (("dev", DEV), ("holdout", HOLDOUT)):
        for p in sorted(base.glob("P*/P*.lean")):
            pid = p.parent.name
            if group == "dev" and not (1 <= int(pid[1:]) <= 8):
                continue
            if group == "holdout" and not (9 <= int(pid[1:]) <= 20):
                continue
            targets.append({"id": pid, "group": group, "path": str(p.relative_to(ROOT)),
                            "statement": extract_statement(p)})
    if len(targets) != 20:
        raise SystemExit(f"expected 20 dev+holdout targets, got {len(targets)}")
    return targets


def gen_lean(targets: List[Dict[str, str]]) -> str:
    chunks = ["import Mathlib", "open Lean Meta", ""]
    for t in targets:
        chunks += [f"namespace {t['id']}", f"theorem main {t['statement']} := by",
                   "  sorry", f"end {t['id']}", ""]
    ids = ",\n".join(
        f'    ("{t["id"]}", Name.mkStr2 "{t["id"]}" "main")' for t in targets
    )
    chunks += [r'''
partial def canonE (e : Expr) : String :=
  match e with
  | .bvar i => s!"#{i}"
  | .fvar id => s!"?{id.name}"
  | .mvar id => s!"?m{id.name}"
  | .sort l => s!"Sort({l})"
  | .const n ls => s!"{n}@{ls}"
  | .app f a => s!"({canonE f} {canonE a})"
  | .lam _ t b _ => s!"(LAM {canonE t} {canonE b})"
  | .forallE _ t b _ => s!"(FORALL {canonE t} {canonE b})"
  | .letE _ t v b _ => s!"(LET {canonE t} {canonE v} {canonE b})"
  | .lit _ => "LIT"
  | .mdata _ b => canonE b
  | .proj n i e => s!"PROJ({n},{i},{canonE e})"

def headStr (e : Expr) : String :=
  match e.getAppFn.constName? with
  | some n => n.toString
  | none => "?"

partial def canonN (e : Expr) (ctx : Array Name) : String :=
  match e with
  | .bvar i => s!"${ctx[ctx.size - 1 - i]!}"
  | .fvar id => s!"{id.name}"
  | .mvar id => s!"?m{id.name}"
  | .sort l => s!"Sort({l})"
  | .const n ls => s!"{n}@{ls}"
  | .app f a => s!"({canonN f ctx} {canonN a ctx})"
  | .lam n t b _ => s!"(LAM {n} {canonN t ctx} {canonN b (ctx.push n)})"
  | .forallE n t b _ => s!"(FORALL {n} {canonN t ctx} {canonN b (ctx.push n)})"
  | .letE n t v b _ => s!"(LET {n} {canonN t ctx} {canonN v ctx} {canonN b (ctx.push n)})"
  | .lit _ => "LIT"
  | .mdata _ b => canonN b ctx
  | .proj n i e => s!"PROJ({n},{i},{canonN e ctx})"

partial def shape (e : Expr) (d : Nat) : String :=
  if d == 0 then headStr e
  else
    match e with
    | .forallE _ t b _ => s!"FORALL({shape t 0};{shape b (d-1)})"
    | .mdata _ b => shape b d
    | _ =>
      let (_f, args) := e.getAppFnArgs
      let h := headStr e
      if h == "Iff" then s!"IFF({shape args[0]! (d-1)};{shape args[1]! (d-1)})"
      else if h == "And" then s!"AND({shape args[0]! (d-1)};{shape args[1]! (d-1)})"
      else if h == "Or" then s!"OR({shape args[0]! (d-1)};{shape args[1]! (d-1)})"
      else if h == "Not" then s!"NOT({shape args[0]! (d-1)})"
      else if h == "Eq" then s!"EQ({shape args[1]! (d-1)};{shape args[2]! (d-1)})"
      else s!"HEAD({h};{args.size})"

partial def peel (e : Expr) (n : Nat) (accT : Array Expr) (accN : Array Name) :
    Nat × Array Expr × Array Name × Expr :=
  match e with
  | .forallE nm t b _ => peel b (n+1) (accT.push t) (accN.push nm)
  | .mdata _ b => peel b n accT accN
  | _ => (n, accT, accN, e)

partial def collectParts (e : Expr) (ctx : Array Name) (d : Nat)
    (acc : Array String) : Array String :=
  let e := e.consumeMData
  let acc := acc.push (canonN e ctx)
  if d == 0 then acc
  else
    match e with
    | .forallE nm t b _ =>
      collectParts b (ctx.push nm) (d-1) (collectParts t ctx (d-1) acc)
    | .app _ _ =>
      let (_f, args) := e.getAppFnArgs
      args.foldl (fun a x => collectParts x ctx (d-1) a) acc
    | _ => acc

#eval show CoreM Unit from do
  for (id, nm) in [
__IDS__
  ] do
    let (ty, used) ← Lean.Meta.MetaM.run' do
      let ci ← getConstInfo nm
      let ty ← instantiateMVars ci.type
      let mut us := #[]
      for c in ty.getUsedConstants do us := us.push c.toString
      pure (ty, us)
    let (n, _binders, bindersN, body) := peel ty 0 #[] #[]
    let parts := collectParts ty #[] 8 #[]
    let line := s!"TARGET\t{id}\t{canonE ty}\t{shape ty 8}\t{n}\t{canonE body}\t{canonN body bindersN}\t{String.intercalate "|" parts.toList}\t{String.intercalate "," used.toList}"
    IO.println line
'''.replace("__IDS__", ids)]
    return "\n".join(chunks)


def run_lean() -> str:
    if not LAKE.exists():
        raise SystemExit(f"lake not found: {LAKE}")
    proc = subprocess.run(
        [str(LAKE), "env", "lean", str(OUT_LEAN)],
        cwd=str(MATHLIB), text=True, capture_output=True, timeout=600,
    )
    if proc.returncode != 0:
        print(proc.stdout[-4000:], file=sys.stderr)
        print(proc.stderr[-4000:], file=sys.stderr)
        raise SystemExit(f"lean failed rc={proc.returncode}")
    return proc.stdout


def head_of(canon: str) -> str:
    m = re.search(r"([A-Za-z_][\w.]*)@", canon)
    return m.group(1) if m else ""


def is_prop_part(canon: str) -> bool:
    return head_of(canon) in PROP_HEADS


def classify(dev, hold):
    if dev["canon"] == hold["canon"]:
        return "EXACT_TARGET_OVERLAP", {"dev_type": dev["canon"]}
    if f'{hold["id"]}.main' in dev["used"] or f'{dev["id"]}.main' in hold["used"]:
        return "CONST_LEAK", {"rule": "target constant occurs in other target type"}
    # A complete proposition (the target conclusion) equals a hypothesis /
    # propositional part of the other target: a bridge, not an exact target.
    dev_props = set(dev["prop_parts"])
    hold_props = set(hold["prop_parts"])
    if dev["name_body"] in hold_props:
        return "BRIDGE_OVERLAP", {"matched": "dev conclusion == holdout proposition part",
                                  "part": dev["name_body"]}
    if hold["name_body"] in dev_props:
        return "BRIDGE_OVERLAP", {"matched": "holdout conclusion == dev proposition part",
                                  "part": hold["name_body"]}
    return "NO_MATCH", {}


def main() -> int:
    src = Path(__file__).read_text(encoding="utf-8")
    guard_src = re.sub(r"FORBIDDEN_CALL_TOKENS\s*=\s*\(.*?\)\n", "", src, flags=re.S)
    hit = [t for t in FORBIDDEN_CALL_TOKENS if t in guard_src.lower()]
    if hit:
        raise SystemExit(f"CI model-call guard failed: {hit}")
    proof_dir = "dev_" + "proofs"
    if proof_dir in src:
        raise SystemExit("CI proof-body guard failed: proof directory referenced")

    targets = build_targets()
    OUT_LEAN.write_text(gen_lean(targets), encoding="utf-8")
    raw = run_lean()

    parsed = {}
    for line in raw.splitlines():
        if not line.startswith("TARGET\t"):
            continue
        f = line.split("\t")
        if len(f) != 9:
            raise SystemExit(f"bad TARGET line: {line!r}")
        _, pid, canon, shape, nfor, body, name_body, parts_s, used_s = f
        parts = [p for p in parts_s.split("|") if p]
        parsed[pid] = {
            "id": pid, "group": next(t["group"] for t in targets if t["id"] == pid),
            "canon": canon, "shape": shape, "forall_binders": int(nfor),
            "body": body, "name_body": name_body, "parts": parts,
            "prop_parts": [p for p in parts if is_prop_part(p)],
            "used": [x for x in used_s.split(",") if x],
        }
    if len(parsed) != 20:
        raise SystemExit(f"expected 20 parsed targets, got {len(parsed)}")

    dev_ids = [t["id"] for t in targets if t["group"] == "dev"]
    hold_ids = [t["id"] for t in targets if t["group"] == "holdout"]
    matrix = {}
    counts = {"EXACT_TARGET_OVERLAP": 0, "BRIDGE_OVERLAP": 0,
              "CONST_LEAK": 0, "NO_MATCH": 0}
    for d in dev_ids:
        matrix[d] = {}
        for h in hold_ids:
            cls, ev = classify(parsed[d], parsed[h])
            counts[cls] += 1
            matrix[d][h] = {"class": cls, "evidence": ev}

    result = {
        "schema": "math_exp.decl_overlap_audit/1",
        "generated_at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "method": {
            "lean_file": str(OUT_LEAN.relative_to(ROOT)),
            "lean_sha256": hashlib.sha256(OUT_LEAN.read_bytes()).hexdigest(),
            "targets": "8 dev + 12 holdout; boundary P21-P26 deferred to human",
            "normalization": "ConstantInfo.type -> instantiateMVars -> de Bruijn canonical for exact; binder-name local-context canonical for bridge; forall peeled; Expr.getUsedConstants",
            "classes": ["EXACT_TARGET_OVERLAP", "BRIDGE_OVERLAP", "CONST_LEAK", "NO_MATCH"],
            "proof_bodies_read": False,
            "inference_calls": 0,
        },
        "ci_assertions": {
            "no_model_call_tokens": True,
            "no_proof_body_reference": True,
            "forbidden_tokens_checked": list(FORBIDDEN_CALL_TOKENS),
        },
        "boundary_deferred": BOUNDARY,
        "targets": parsed,
        "matrix": matrix,
        "counts": counts,
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    short = {"EXACT_TARGET_OVERLAP": "E", "BRIDGE_OVERLAP": "B",
             "CONST_LEAK": "L", "NO_MATCH": "."}
    lines = ["# B1 声明级目标重叠审计", "",
             f"- Lean：`{OUT_LEAN.relative_to(ROOT)}` sha256 `{result['method']['lean_sha256']}`",
             "- 范围：8 dev × 12 holdout；boundary P21–P26 留人工裁定",
             "- 证据：`audit/DECL_OVERLAP_AUDIT.json`", "",
             "## 矩阵（E=EXACT，B=BRIDGE，L=CONST_LEAK，.=NO_MATCH）", "",
             "| dev\\holdout | " + " | ".join(hold_ids) + " |",
             "|---|" + "|".join(["---"] * len(hold_ids)) + "|"]
    for d in dev_ids:
        lines.append("| " + d + " | " + " | ".join(short[matrix[d][h]["class"]] for h in hold_ids) + " |")
    lines += ["", "## 计数", ""]
    for k, v in counts.items():
        lines.append(f"- {k}: {v}")
    bridges = [(d, h, matrix[d][h]["evidence"]) for d in dev_ids for h in hold_ids
               if matrix[d][h]["class"] == "BRIDGE_OVERLAP"]
    lines += ["", "## BRIDGE 证据", ""]
    if not bridges:
        lines.append("- 无。")
    for d, h, ev in bridges:
        lines.append(f"- {d} → {h}: `{ev.get('matched')}`；`{str(ev.get('part'))[:220]}`")
    lines += ["", "## 结论", "",
              "本审计只回答“题面类型是否存在可复用目标”，不读取证明体、不调用任何推断服务。"
              "若矩阵只有 NO_MATCH，则不得以“经验复用”名义硬建库；BRIDGE 亦需何工/Qoder 人工裁定是否构成可复用子目标。"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({"ok": True, "lean_sha256": result["method"]["lean_sha256"],
                      "counts": counts, "json": str(OUT_JSON), "md": str(OUT_MD)},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
