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

from a2a_vec.m3.pair_provenance import PAIR_CONTENT_FIELDS, compute_pair_sha256
from a2a_vec.m3.record_loader import RecordLoadError, load_eval_records

RECORD_SCHEMA = "a2a_vec.eval_record/1"
DEFAULT_OUT_DIR = PROJECT_ROOT / "A2A-VEC" / "S4_前置_接线输出_20261215"

# EvalRecord 可搬运字段（不包含 request_id/pair_sha256/record_schema）
_FIELDS = (
    "mode", "packet_id", "bypass", "s1_correct", "s2_correct", "s1_conf",
    "tokens_hybrid", "tokens_sys2_only", "latency_hybrid_ms", "latency_sys2_ms",
    "ood", "ood_intercepted", "actual_contradiction", "lsh_caught",
    "packet_state_eff", "packet_status", "packet_conf_eff", "packet_expired",
    "domain", "problem_class", "synthetic",
)
_REQUIRED_SOURCE = ("request_id", "mode")
_PAIR_ONLY = ("request_id",) + PAIR_CONTENT_FIELDS


class ConversionError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__("%s: %s" % (code, detail) if detail else code)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        raise ConversionError("FILE_NOT_FOUND", str(path))
    rows = []
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ConversionError("JSON_INVALID", "%s:%d: %s" % (path, lineno, exc))
            if not isinstance(obj, dict):
                raise ConversionError("JSON_NOT_OBJECT", "%s:%d" % (path, lineno))
            rows.append(obj)
    if not rows:
        raise ConversionError("FILE_EMPTY", str(path))
    return rows


def _index(rows: List[Dict[str, Any]], kind: str) -> Dict[str, Dict[str, Any]]:
    out = {}
    for row in rows:
        rid = row.get("request_id")
        if not isinstance(rid, str) or not rid.strip():
            raise ConversionError("REQUEST_ID_MISSING", kind)
        if rid in out:
            raise ConversionError("DUPLICATE_REQUEST_ID", "%s:%s" % (kind, rid))
        out[rid] = row
    return out


def _build_rows(source_path: Path, pairs_path: Path) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    source = _index(_read_jsonl(source_path), "source")
    pairs = _index(_read_jsonl(pairs_path), "pairs")
    missing = sorted(set(source) - set(pairs))
    extra = sorted(set(pairs) - set(source))
    if missing:
        raise ConversionError("PAIR_MISSING", ",".join(missing[:5]))
    if extra:
        raise ConversionError("PAIR_EXTRA", ",".join(extra[:5]))

    records: List[Dict[str, Any]] = []
    out_pairs: List[Dict[str, Any]] = []
    for rid in sorted(source):
        src = source[rid]
        pair = pairs[rid]
        absent = [key for key in _REQUIRED_SOURCE if key not in src]
        if absent:
            raise ConversionError("NO_SOURCE_" + absent[0].upper(), rid)
        mode = src.get("mode")
        if not isinstance(mode, str) or mode.strip().lower() not in ("exploit", "explore"):
            raise ConversionError("MODE_INVALID", "%s:%r" % (rid, mode))

        missing_pair = [key for key in PAIR_CONTENT_FIELDS if key not in pair]
        if missing_pair:
            raise ConversionError("PAIR_FIELDS_MISSING", "%s:%s" % (rid, ",".join(missing_pair)))
        pair_sha = compute_pair_sha256(pair)
        declared = pair.get("pair_sha256")
        if declared is not None and str(declared).strip().lower() != pair_sha:
            raise ConversionError("PAIR_SHA_DECLARATION_MISMATCH", rid)

        record: Dict[str, Any] = {
            "record_schema": RECORD_SCHEMA,
            "request_id": rid,
            "pair_sha256": pair_sha,
            "mode": mode.strip().lower(),
        }
        for field in _FIELDS:
            if field in src and field != "mode":
                record[field] = src[field]
        # domain/problem_class 是 pair 的维度；源缺省时取 pair，二者必须一致。
        for field in ("domain", "problem_class"):
            if field not in record:
                record[field] = pair[field]
            if record[field] != pair[field]:
                raise ConversionError("PAIR_DIMENSION_MISMATCH", "%s:%s" % (rid, field))
        if "synthetic" not in record:
            record["synthetic"] = False
        if type(record["synthetic"]) is not bool:
            raise ConversionError("SYNTHETIC_NOT_BOOL", rid)

        records.append(record)
        out_pairs.append({
            "request_id": rid,
            "question": pair["question"],
            "reference_answer": pair["reference_answer"],
            "domain": pair["domain"],
            "problem_class": pair["problem_class"],
            "pair_sha256": pair_sha,
        })
    return records, out_pairs


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    os.replace(tmp, path)


def convert(source_path: Path, pairs_path: Path, out_dir: Path) -> Tuple[int, int]:
    records, pairs = _build_rows(source_path, pairs_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    records_path = out_dir / "records.jsonl"
    pairs_out_path = out_dir / "pairs.jsonl"
    _write_jsonl(records_path, records)
    _write_jsonl(pairs_out_path, pairs)
    # 唯一构造/校验路径：loader。任何 schema/哈希/维度错误都在这里失败。
    loaded = load_eval_records(str(records_path), str(pairs_out_path))
    if len(loaded) != len(records):
        raise ConversionError("LOADER_COUNT_MISMATCH", "%d != %d" % (len(loaded), len(records)))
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
    except (ConversionError, RecordLoadError, ValueError, OSError) as exc:
        print("[build] REJECT %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
