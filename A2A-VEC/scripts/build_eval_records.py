#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4 前置：把 S4 原始记录 + source pair 转成 a2a_vec.eval_record/1。

纪律：
- 只读输入；默认输出到隔离目录 A2A-VEC/S4_前置_接线输出_20261215/。
- 本脚本**不构造** EvalRecord；构造/校验只经
  a2a_vec.m3.record_loader.load_eval_records。
- pair_sha256 一律用 a2a_vec.m3.pair_provenance.canonical_pair_json 的
  四字段（question/reference_answer/domain/problem_class）实算。
- 源缺 `mode` 时拒绝（NO_SOURCE_MODE），不从 arm/validator_rc 猜测。
- 输出 records.jsonl + pairs.jsonl，按 request_id 排序；临时文件 + os.replace。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from a2a_vec.m3.pair_provenance import PAIR_CONTENT_FIELDS
from a2a_vec.m3.record_loader import (
    RECORD_FIELDS, RECORD_SCHEMA, RecordLoadError as ConversionError, load_eval_records, read_joined,
)

DEFAULT_OUT_DIR = PROJECT_ROOT / "A2A-VEC" / "S4_前置_接线输出_20261215"


def _build_rows(source_path: Path, pairs_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    records, pairs = [], []
    for src, pair in read_joined(source_path, pairs_path, raw=True):
        mode = src["mode"]
        if not isinstance(mode, str) or mode.strip().lower() not in ("exploit", "explore"):
            raise ConversionError("MODE_INVALID", "%s:%r" % (src["request_id"], mode))
        record = {k: v for k, v in src.items() if k in RECORD_FIELDS}
        record.update(record_schema=RECORD_SCHEMA, mode=mode.strip().lower())
        records.append(record)
        pairs.append(dict({k: pair[k] for k in PAIR_CONTENT_FIELDS},
                          request_id=src["request_id"], pair_sha256=src["pair_sha256"]))
    return records, pairs


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        with staged.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False) + "\n")
        os.replace(staged, path)


def convert(source_path: Path, pairs_path: Path, out_dir: Path) -> Tuple[int, int]:
    """Validate both staged files first. Never publish half of a rejected batch."""
    targets = [out_dir / name for name in ("records.jsonl", "pairs.jsonl")]
    inputs = {source_path.resolve(), pairs_path.resolve()}
    if any(p.resolve() in inputs or p.is_symlink() for p in targets):
        raise ConversionError("OUTPUT_PATH_CONFLICT", str(out_dir))
    records, pairs = _build_rows(source_path, pairs_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        rp, pp = [Path(tmp) / p.name for p in targets]
        _write_jsonl(rp, records)
        _write_jsonl(pp, pairs)
        loaded = load_eval_records(str(rp), str(pp))
        if len(loaded) != len(records):
            raise ConversionError("LOADER_COUNT_MISMATCH", "%d != %d" % (len(loaded), len(records)))
        # Serialize cooperating writers. Roll back the first rename on I/O failure.
        lock = out_dir / ".publish.lock"
        lock.touch(exist_ok=False)
        try:
            backup = Path(tmp) / "previous"
            if targets[0].exists():
                shutil.copy2(targets[0], backup)
            os.replace(rp, targets[0])
            try:
                os.replace(pp, targets[1])
            except OSError:
                if backup.exists():
                    os.replace(backup, targets[0])
                else:
                    targets[0].unlink()
                raise
        finally:
            lock.unlink()
    return len(records), len(pairs)


def _sample() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    common = {
        "packet_state_eff": 2, "packet_status": "ACTIVE",
        "packet_conf_eff": 0.9, "packet_expired": False,
        "s1_conf": 0.9, "tokens_hybrid": 100, "tokens_sys2_only": 300,
        "latency_hybrid_ms": 10.0, "latency_sys2_ms": 100.0,
        "domain": "math", "problem_class": "algebra", "synthetic": True,
    }
    source = [
        dict(common, request_id="S4-SAMPLE-EXPLOIT", mode="exploit",
             packet_id="p_e", s1_correct=True, s2_correct=True),
        dict(common, request_id="S4-SAMPLE-EXPLORE", mode="explore", bypass=False,
             packet_id="p_x", s1_correct=False, s2_correct=True),
    ]
    pairs = [
        {"request_id": "S4-SAMPLE-EXPLOIT", "question": "q-exploit",
         "reference_answer": "r-exploit", "domain": "math", "problem_class": "algebra"},
        {"request_id": "S4-SAMPLE-EXPLORE", "question": "q-explore",
         "reference_answer": "r-explore", "domain": "math", "problem_class": "algebra"},
    ]
    return source, pairs


def _write_sample_inputs(root: Path) -> Tuple[Path, Path]:
    source, pairs = _sample()
    src_path, pair_path = root / "source.jsonl", root / "pairs.jsonl"
    _write_jsonl(src_path, source)
    _write_jsonl(pair_path, pairs)
    return src_path, pair_path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build a2a_vec.eval_record/1 from S4 products")
    ap.add_argument("--source", default=None, help="S4 raw records JSONL")
    ap.add_argument("--pairs", default=None, help="source pair JSONL")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                    help="隔离输出目录（records.jsonl/pairs.jsonl）")
    ap.add_argument("--self-check", action="store_true", help="用内置样本转换并回调 load_eval_records")
    ap.add_argument("--emit-sample", default=None, help="把内置样本写到指定目录（供 R2 负例）")
    args = ap.parse_args(argv)

    try:
        if args.self_check:
            with tempfile.TemporaryDirectory(prefix="s4_eval_records_") as tmp:
                src, pr = _write_sample_inputs(Path(tmp))
                n, _ = convert(src, pr, Path(tmp) / "out")
                print("[self-check] loaded=%d (load_eval_records zero errors)" % n)
            return 0
        if args.emit_sample:
            root = Path(args.emit_sample)
            root.mkdir(parents=True, exist_ok=True)
            src, pr = _write_sample_inputs(root)
            n, _ = convert(src, pr, root / "out")
            print("[emit-sample] source=%s pairs=%s records=%s pairs=%s loaded=%d"
                  % (src, pr, root / "out" / "records.jsonl",
                     root / "out" / "pairs.jsonl", n))
            return 0
        if not args.source or not args.pairs:
            print("需要 --source 与 --pairs，或 --self-check / --emit-sample", file=sys.stderr)
            return 2
        n, m = convert(Path(args.source), Path(args.pairs), Path(args.out_dir))
        print("[build] records=%d pairs=%d out=%s" % (n, m, args.out_dir))
        return 0
    except (ValueError, OSError) as exc:
        print("[build] REJECT %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
