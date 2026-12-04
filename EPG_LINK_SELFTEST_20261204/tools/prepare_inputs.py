#!/usr/bin/env python3
"""Prepare 12 DEV cases x 4 arms under an independent selftest workdir.

Reads only repo fixtures and golden_dev.md; writes only under --runs.
No model call, no ledger write, no RUN.lock touch.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

REPO = Path("/Users/apple/.sclaw/workspace/agent_sop")
sys.path.insert(0, str(REPO / "eval" / "validators"))
from pool_lib import input_sha256, parse_pool  # noqa: E402
import render_prompt  # noqa: E402

ARMS = ("A", "B", "C", "C@retrieval_off")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", default="R-SELFTEST-20261204")
    ap.add_argument("--runs", required=True)
    ap.add_argument("--out-manifest", required=True)
    args = ap.parse_args()
    runs = Path(args.runs)
    round_dir = runs / args.round
    round_dir.mkdir(parents=True, exist_ok=True)
    entries = parse_pool(REPO / "eval" / "golden_dev.md")
    manifest = {"round": args.round, "cases": len(entries), "arms": list(ARMS),
                "inputs": [], "all_match": True}
    for entry in entries:
        src = REPO / entry["fixture"]
        want = str(entry["input_sha256"]).strip("`")
        got_src = input_sha256(src)
        assert got_src == want, (entry["case_id"], got_src, want)
        for arm in ARMS:
            dst = round_dir / entry["case_id"] / arm / "input"
            dst.mkdir(parents=True, exist_ok=True)
            for name in ("summary.csv", "detail.csv"):
                s, d = src / name, dst / name
                if d.is_file():
                    assert d.read_bytes() == s.read_bytes(), d
                else:
                    shutil.copyfile(str(s), str(d))
            got = input_sha256(dst)
            ok = got == want
            manifest["all_match"] = manifest["all_match"] and ok
            manifest["inputs"].append({
                "case_id": entry["case_id"], "arm": arm,
                "input": str(dst.relative_to(round_dir)),
                "input_sha256": got, "expected": want, "match": ok,
            })
    (round_dir / "PROMPT.md").write_text(render_prompt.TEMPLATE, encoding="utf-8")
    Path(args.out_manifest).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_manifest).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[prepare_inputs] cases=%d arms=%d dirs=%d all_match=%s"
          % (len(entries), len(ARMS), len(manifest["inputs"]), manifest["all_match"]))
    print("[prepare_inputs] manifest=%s" % args.out_manifest)
    return 0 if manifest["all_match"] else 3


if __name__ == "__main__":
    sys.exit(main())
