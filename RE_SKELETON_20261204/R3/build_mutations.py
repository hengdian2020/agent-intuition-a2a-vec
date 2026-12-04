#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build four mutation probes and run the corresponding hidden tests."""
from __future__ import annotations
import json, shutil, subprocess, sys
from pathlib import Path

R = Path(__file__).resolve().parent
REF = R / "reference"
HID = R / "hidden"
OUT = R / "mutations"
CHECK = R / "harness" / "check_code.py"
SPECS = [
    ("M1", "Q02", "改阈值: T 2->99", "T = 2", "T = 99", "A2_D3"),
    ("M2", "Q03", "改顺序: 删除 dedupe_first 先检", '        if order == "dedupe_first":\n            if row is not None:\n                raise ContractError(self.ORDER)\n', '        pass\n', "A1_D1"),
    ("M3", "Q02", "改错误码: PacketZero_6209->PacketZero_9999", 'ZERO = "PacketZero_6209"', 'ZERO = "PacketZero_9999"', "A2_D2"),
    ("M5", "Q01", "阈值语义: c>=LIMIT -> c+1>=LIMIT", '        if c >= self.LIMIT:', '        if c + 1 >= self.LIMIT:', "A1_D3"),
    ("M4", "Q04", "去掉一次检查: 删除 quota 两处", '        if n >= self.LIMIT:\n            self.marks[key] = 0\n            raise ContractError(self.QUOTA)\n        if not reason or not evidence:\n            raise ContractError(self.PROOF)\n        slot = 2 * (self.LIMIT - n) - 1\n        if slot <= 0:\n            self.marks[key] = 0\n            raise ContractError(self.QUOTA)\n', '        if not reason or not evidence:\n            raise ContractError(self.PROOF)\n        slot = 2 * (self.LIMIT - n) - 1\n        if False:\n            self.marks[key] = 0\n            raise ContractError(self.QUOTA)\n', "A3_D2"),
]

def main() -> int:
    OUT.mkdir(exist_ok=True)
    rows=[]
    for mid, q, desc, old, new, assertion in SPECS:
        src = (REF / q / "app.py").read_text(encoding="utf-8")
        if old not in src:
            raise SystemExit(f"{mid}: pattern missing")
        dst = OUT / mid / "app.py"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.replace(old, new, 1), encoding="utf-8")
        report = OUT / mid / "check.json"
        cp = subprocess.run([sys.executable, str(CHECK), "--workspace", str((OUT/mid).resolve()),
                             "--tests", str((HID/q).resolve()), "--json-out", str(report)],
                            text=True, capture_output=True, check=False)
        one = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
        out = one.get("unittest_stdout_tail", "") + "\n" + one.get("unittest_stderr_tail", "")
        rows.append({"id":mid,"q":q,"type":desc,"mutation":old.strip().replace("\n"," | "),
                     "test":assertion,"mutant_rc":cp.returncode,"mutant_fail":assertion in out,
                     "restore": "reference_copy","restore_rc":None})
    # restore control for each mutated question
    for row in rows:
        q=row["q"]; report=OUT/("RESTORE_"+row["id"])/"check.json"; report.parent.mkdir(exist_ok=True)
        cp=subprocess.run([sys.executable,str(CHECK),"--workspace",str((REF/q).resolve()),
                           "--tests",str((HID/q).resolve()),"--json-out",str(report),"--quiet"],
                          text=True,capture_output=True,check=False)
        row["restore_rc"]=cp.returncode
    (OUT/"MUTATION_TABLE.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("MUTATIONS")
    for r in rows:
        print(r["id"],r["q"],r["type"],"mutant_rc",r["mutant_rc"],"expected_fail",r["mutant_fail"],"restore_rc",r["restore_rc"])
    return 0 if all(r["mutant_rc"]==1 and r["mutant_fail"] and r["restore_rc"]==0 for r in rows) else 1

if __name__=="__main__":
    raise SystemExit(main())
