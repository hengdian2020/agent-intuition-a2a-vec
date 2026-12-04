#!/usr/bin/env python3
"""v4.1-compatible wrapper for the generic M4-HG-5 reconciler.

Keeps the old 80-row entry point while delegating all logic and exit-code
semantics to ``PAIR_SHA_RECON.py``.  The fixture remains audit-only.
"""
import sys
from pathlib import Path

from PAIR_SHA_RECON import main as recon_main

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    extra = list(argv or [])
    return recon_main([
        "--records", str(ROOT / "records" / "EVAL_RECORDS.jsonl"),
        "--pairs", str(ROOT / "records" / "PAIRS_FIXTURE_80.jsonl"),
    ] + extra)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
