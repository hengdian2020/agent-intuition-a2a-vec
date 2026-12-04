#!/usr/bin/env python3
"""EPG run_arms pool_kind 传参回归（红线：dev 不得落成 holdout）。"""
from pathlib import Path

import run_arms

REPO = Path(__file__).resolve().parents[3]


def _cmd_lines(out):
    return [ln for ln in out.splitlines() if ln.strip()[:1].isdigit() and ". " in ln]


def test_build_command_defaults_to_dev():
    entry = {"case_id": "DEV-01", "task_class": "monthly_close"}
    cmd = run_arms.build_command(
        REPO, "R-POOL-DEFAULT", entry, "A", "retrieval_on",
        Path("/tmp/ledger.jsonl"), Path("/tmp/runs"), "python3",
    )
    assert cmd[cmd.index("--pool") + 1] == "dev"


def test_run_arms_propagates_explicit_dev_and_holdout(tmp_path, capsys):
    dev = run_arms.main([
        "--round", "R-POOL-DEV", "--pool", str(REPO / "eval" / "golden_dev.md"),
        "--pool-kind", "dev", "--case", "DEV-01",
        "--workdir", str(tmp_path / "dev"), "--dry-run", "--repo", str(REPO),
    ])
    dev_out = capsys.readouterr().out
    assert dev == 0
    lines = _cmd_lines(dev_out)
    assert len(lines) == 4
    assert all("--pool dev" in ln for ln in lines)
    assert not any("--pool holdout" in ln for ln in lines)

    holdout = run_arms.main([
        "--round", "R-POOL-HOLDOUT", "--pool", str(REPO / "eval" / "golden_holdout.md"),
        "--pool-kind", "holdout", "--case", "HLD-01",
        "--workdir", str(tmp_path / "holdout"), "--dry-run", "--repo", str(REPO),
    ])
    holdout_out = capsys.readouterr().out
    assert holdout == 0
    hlines = _cmd_lines(holdout_out)
    assert len(hlines) == 4
    assert all("--pool holdout" in ln for ln in hlines)
