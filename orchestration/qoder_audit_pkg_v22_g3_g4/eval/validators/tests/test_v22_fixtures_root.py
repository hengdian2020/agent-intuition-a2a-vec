#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2 收口：run_arms → outer_runner 的 --fixtures-root 透传。

判据：
  1 --via-runner 且给 --fixtures-root 时，每条 outer_runner 命令都带同一个绝对路径；
  2 未给时不得凭空加参数（保持旧行为）；
  3 相对路径按 --repo 解析，避免 cwd 漂移；
  4 ORDER.txt 记录 fixtures_root，供事后复核“这批题用的是哪套 meta”；
  5 非 --via-runner 路径（record_run）不被本改动波及。
"""
import re
from pathlib import Path

import run_arms

REPO = Path(__file__).resolve().parents[3]
FIX = REPO / "eval" / "v2_2_fixtures"


def cmd_lines(out):
    return [ln for ln in out.splitlines() if re.match(r"^\s*\d+\.\s", ln)]


def test_fixtures_root_is_passed_to_every_outer_runner(tmp_path, capsys):
    rc = run_arms.main(["--round", "R-FX", "--case", "HLD-01", "--via-runner",
                        "--fixtures-root", str(FIX),
                        "--workdir", str(tmp_path / "runs"), "--dry-run",
                        "--repo", str(REPO)])
    assert rc == 0
    lines = cmd_lines(capsys.readouterr().out)
    assert len(lines) == 4
    assert all("--fixtures-root %s" % FIX in ln for ln in lines)


def test_without_fixtures_root_keeps_old_command_shape(tmp_path, capsys):
    run_arms.main(["--round", "R-FX2", "--case", "HLD-01", "--via-runner",
                   "--workdir", str(tmp_path / "runs"), "--dry-run",
                   "--repo", str(REPO)])
    lines = cmd_lines(capsys.readouterr().out)
    assert lines and all("--fixtures-root" not in ln for ln in lines)


def test_relative_fixtures_root_is_repo_relative(tmp_path, capsys):
    run_arms.main(["--round", "R-FX3", "--case", "HLD-01", "--via-runner",
                   "--fixtures-root", "eval/v2_2_fixtures",
                   "--workdir", str(tmp_path / "runs"), "--dry-run",
                   "--repo", str(REPO)])
    line = cmd_lines(capsys.readouterr().out)[0]
    assert "--fixtures-root %s" % (REPO / "eval" / "v2_2_fixtures") in line


def test_build_runner_command_places_flag_before_inject_mode():
    entry = {"case_id": "V22-D1", "task_class": "monthly_close"}
    cmd = run_arms.build_runner_command(REPO, "R-FX4", entry, "B", "retrieval_on",
                                        REPO / "logs" / "pilot.jsonl", "python",
                                        "dev", FIX)
    assert cmd[cmd.index("--fixtures-root") + 1] == str(FIX)
    assert "--inject-mode" in cmd


def test_order_text_records_fixtures_root(tmp_path):
    plan = [({"case_id": "V22-D1", "task_class": "monthly_close"},
             "A", "retrieval_on")]
    text, _ = run_arms.order_text("R-FX5", "golden_dev.md", None, plan,
                                  fixtures_root=FIX)
    assert "fixtures_root: %s" % FIX in text


def test_record_run_path_is_not_affected(tmp_path, capsys):
    run_arms.main(["--round", "R-FX6", "--case", "HLD-01",
                   "--fixtures-root", str(FIX),
                   "--workdir", str(tmp_path / "runs"), "--dry-run",
                   "--repo", str(REPO)])
    lines = cmd_lines(capsys.readouterr().out)
    assert all("record_run.py" in ln for ln in lines)
    assert all("--fixtures-root" not in ln for ln in lines)