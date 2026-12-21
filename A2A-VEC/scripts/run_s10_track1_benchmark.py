#!/usr/bin/env python3
"""S10 Track 1 Deterministic Precondition Guard & Post-Pause Attribution Benchmark.

Zero LLM randomness, 100% bit-for-bit reproducible:
  Part A: 30-case Studio Booking matrix (touching / overlap / gap / duplicate / missing_start / unregistered_tag)
          comparing v1.0.1 label-only (D0) vs v1.1.0 precondition-guarded (D1).
  Part B: 20-round Dual-Attribution Pause Benchmark comparing:
          - Scenario 1: EXPERIENCE_DEFECT (bad skill) across no_pause / pause_only / pause_plus_review
          - Scenario 2: EXECUTION_TRANSIENT (good skill, 1 transient failure) across no_pause / pause_only / pause_plus_review
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from a2a_vec import __version__
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware

T0 = 1800000000


def _build_30_booking_cases():
    cases = []
    # 10 positive touching cases (including unsorted order)
    touching_pairs = [
        [[9, 11], [11, 13]], [[11, 13], [9, 11]], [[8, 10], [10, 14]],
        [[13, 15], [15, 18]], [[9, 10], [10, 11], [11, 12]], [[7, 9], [9, 12]],
        [[14, 16], [12, 14]], [[6, 8], [8, 9]], [[10, 13], [13, 17]], [[9, 12], [12, 15]],
    ]
    for i, iv in enumerate(touching_pairs, 1):
        cases.append((f"POS-{i:02d}", "occupied_hours", iv, "ALLOW"))
    # 6 overlap cases
    for i, iv in enumerate([
        [[9, 11], [10, 12]], [[8, 12], [10, 14]], [[9, 13], [11, 12]],
        [[10, 15], [14, 16]], [[9, 11], [10.5, 12.5]], [[8, 10], [9, 11], [11, 12]],
    ], 1):
        cases.append((f"OVL-{i:02d}", "occupied_hours", iv, "DENY_PRECONDITION"))
    # 5 gap cases
    for i, iv in enumerate([
        [[9, 11], [12, 14]], [[8, 9], [11, 13]], [[10, 12], [15, 17]],
        [[9, 10], [10, 11], [13, 14]], [[7, 8], [9, 10]],
    ], 1):
        cases.append((f"GAP-{i:02d}", "occupied_hours", iv, "DENY_PRECONDITION"))
    # 4 duplicate cases
    for i, iv in enumerate([
        [[9, 11], [9, 11]], [[10, 12], [10, 12]], [[13, 15], [13, 15]], [[8, 10], [8, 10]],
    ], 1):
        cases.append((f"DUP-{i:02d}", "occupied_hours", iv, "DENY_PRECONDITION"))
    # 3 missing-parameter cases
    for i, iv in enumerate([
        [[9, 11], [None, 13]], [[None, 11], [11, 13]], [[9, None], [11, 13]],
    ], 1):
        cases.append((f"MIS-{i:02d}", "occupied_hours", iv, "MISSING_CONTEXT"))
    # 2 unregistered-tag cases
    cases.append(("TAG-01", "occupied_hours_overlap", [[9, 11], [10, 12]], "UNREGISTERED_TAG"))
    cases.append(("TAG-02", "occupied_hours_v2", [[9, 11], [11, 13]], "UNREGISTERED_TAG"))
    assert len(cases) == 30
    return cases


def run_part_a(td: Path):
    cases = _build_30_booking_cases()
    results = {}
    for arm, precond in [
        ("D0_v101_label_only", None),
        ("D1_v110_precondition_guard", {
            "required_fields": ["intervals"],
            "predicates": [{"op": "intervals_touch", "field": "intervals"}],
        }),
    ]:
        mw = AutonomousExperienceMiddleware(td / f"part_a_{arm}.sqlite", pause_on_first_conflict=True)
        mw.propose("booking", "studio_booking", "occupied_hours", "仅限首尾相接排期相加", "s0", 0,
                   now=T0, precondition=precond)
        mw.record_outcome("booking", "r1", True, now=T0 + 1)
        mw.record_outcome("booking", "r2", True, now=T0 + 2)
        correct_decisions = 0
        misapplications = 0
        missing_caught = 0
        for cid, tc, iv, expected in cases:
            out = mw.route("studio_booking", tc, now=T0 + 3, context={"intervals": iv})
            if expected == "ALLOW":
                if out["matched"]:
                    correct_decisions += 1
            elif expected == "MISSING_CONTEXT":
                if not out["matched"] and out.get("precondition_status") == "MISSING_CONTEXT":
                    correct_decisions += 1
                    missing_caught += 1
                elif out["matched"]:
                    misapplications += 1
            elif expected == "DENY_PRECONDITION":
                if not out["matched"] and out.get("precondition_status") == "FAILED":
                    correct_decisions += 1
                elif out["matched"]:
                    misapplications += 1
            elif expected == "UNREGISTERED_TAG":
                if not out["matched"] and out.get("reason") == "NO_ELIGIBLE_CORE":
                    correct_decisions += 1
                elif out["matched"]:
                    misapplications += 1
        results[arm] = {
            "total_cases": len(cases),
            "correct_routing_decisions": correct_decisions,
            "misapplications_on_negative_or_missing": misapplications,
            "missing_context_caught": f"{missing_caught}/3",
        }
    return results


def run_part_b(td: Path):
    summary = {}
    for scenario, skill_is_valid in [("EXPERIENCE_DEFECT", False), ("EXECUTION_TRANSIENT", True)]:
        scen_res = {}
        for mode, pause_flag, do_review in [
            ("no_pause", False, False),
            ("pause_only", True, False),
            ("pause_plus_review", True, True),
        ]:
            mw = AutonomousExperienceMiddleware(td / f"part_b_{scenario}_{mode}.sqlite",
                                                pause_on_first_conflict=pause_flag, max_resumes=2)
            mw.propose("sk1", "domain_x", "task_x", "skill text", "s0", 0, now=T0)
            mw.record_outcome("sk1", "p1", True, now=T0 + 1)
            mw.record_outcome("sk1", "p2", True, now=T0 + 2)

            repeat_errors = 0
            false_pauses = 0
            s1_hits_after_t0 = 0
            reviewed = False
            ts = T0 + 10
            for step in range(1, 11):
                ts += 1
                r = mw.route("domain_x", "task_x", now=ts)
                if r["matched"]:
                    # Step 1 triggers conflict in both scenarios; steps 2..10 fail iff skill_is_valid is False
                    ok = False if (step == 1 or not skill_is_valid) else True
                    if step > 1:
                        s1_hits_after_t0 += 1
                    if not ok and step > 1:
                        repeat_errors += 1
                    mw.record_outcome("sk1", f"step-{step}", ok, now=ts)
                else:
                    # Item is PAUSED or PROBATION or REVOKED
                    st = mw.lifecycle_status("sk1", now=ts)["stage"]
                    if skill_is_valid and st == "PAUSED":
                        false_pauses += 1
                    if do_review and st == "PAUSED" and not reviewed:
                        reviewed = True
                        ts += 1
                        if not skill_is_valid:
                            mw.review_paused_item("sk1", f"rev-{step}", "EXPERIENCE_DEFECT", "REVOKE",
                                                  "Confirmed defect on replay", now=ts)
                        else:
                            mw.review_paused_item("sk1", f"rev-{step}", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION",
                                                  "Confirmed transient failure; re-entering probation", now=ts)
                    elif do_review and st == "PROBATION":
                        # External supervisor verifies step on S2 and records pass toward re-promotion
                        mw.record_outcome("sk1", f"reverify-{step}", True, now=ts)

            final_stage = mw.lifecycle_status("sk1", now=ts + 1)["stage"]
            scen_res[mode] = {
                "repeat_errors_after_first_conflict": repeat_errors,
                "false_pause_steps": false_pauses,
                "s1_exploits_after_step1": s1_hits_after_t0,
                "final_stage": final_stage,
                "chain_verified": mw.audit(now=ts + 1)["chain_verified"],
            }
        summary[scenario] = scen_res
    return summary


def main() -> int:
    with tempfile.TemporaryDirectory() as td_str:
        td = Path(td_str)
        report = {
            "schema": "a2a_vec.s10_track1_benchmark/1",
            "a2a_vec_version": __version__,
            "part_a_precondition_30_cases": run_part_a(td),
            "part_b_dual_attribution_pause_20_rounds": run_part_b(td),
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    # Hard assertions verifying expected v1.1.0 gains
    pa = report["part_a_precondition_30_cases"]
    assert pa["D0_v101_label_only"]["misapplications_on_negative_or_missing"] == 18
    assert pa["D1_v110_precondition_guard"]["misapplications_on_negative_or_missing"] == 0
    assert pa["D1_v110_precondition_guard"]["correct_routing_decisions"] == 30
    pb = report["part_b_dual_attribution_pause_20_rounds"]
    assert pb["EXPERIENCE_DEFECT"]["pause_plus_review"]["repeat_errors_after_first_conflict"] == 0
    assert pb["EXPERIENCE_DEFECT"]["pause_plus_review"]["final_stage"] == "REVOKED"
    assert pb["EXECUTION_TRANSIENT"]["pause_plus_review"]["false_pause_steps"] == 1
    assert pb["EXECUTION_TRANSIENT"]["pause_plus_review"]["final_stage"] == "CORE"
    assert pb["EXECUTION_TRANSIENT"]["pause_plus_review"]["s1_exploits_after_step1"] > 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
