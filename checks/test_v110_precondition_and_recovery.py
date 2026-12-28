"""Regression tests for a2a_vec v1.1.0:
- Two-stage routing: candidate retrieval + fail-closed declarative precondition guard
- Studio booking P1-P6 matrix (touching / overlap / gap / duplicate / missing start / unregistered tag)
- Controlled post-pause attribution & recovery (review_paused_item) with idempotency & max_resumes
- MCP stdio untrusted-client hard rejection of experience_review_paused
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from a2a_vec import __version__
from a2a_vec.mcp_middleware import (
    AutonomousExperienceMiddleware,
    MiddlewareError,
    _evaluate_precondition,
)

T0 = 1800000000


def _make_core(mw: AutonomousExperienceMiddleware, item_id: str, domain: str, task_class: str,
               skill_text: str, precondition=None, base_t: int = T0):
    mw.propose(item_id, domain, task_class, skill_text, f"src-{item_id}-0", 0,
               now=base_t, precondition=precondition)
    mw.record_outcome(item_id, f"req-{item_id}-1", True, now=base_t + 1)
    res = mw.record_outcome(item_id, f"req-{item_id}-2", True, now=base_t + 2)
    assert res["stage"] == "CORE"
    return res


class PreconditionGuardTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.db = Path(self.td.name) / "v110.sqlite"

    def tearDown(self):
        self.td.cleanup()

    def test_version_is_1_1_x(self):
        parts = tuple(int(x) for x in __version__.split("."))
        self.assertGreaterEqual(parts, (1, 1, 0))

    def test_studio_booking_p1_to_p6_matrix(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        precond = {
            "required_fields": ["intervals"],
            "predicates": [{"op": "intervals_touch", "field": "intervals"}],
        }
        _make_core(mw, "booking", "studio_booking", "occupied_hours",
                   "仅限首尾相接排期相加", precondition=precond)

        # P1: 首尾相接 [9,11] & [11,13] -> PASSED
        p1 = mw.route("studio_booking", "occupied_hours", now=T0 + 3,
                      context={"intervals": [[9, 11], [11, 13]]})
        self.assertTrue(p1["matched"])
        self.assertEqual(p1["decision"], "EXPLOIT_S1_BYPASS")
        self.assertTrue(p1["candidate_retrieved"])
        self.assertEqual(p1["candidate_item_id"], "booking")
        self.assertEqual(p1["precondition_status"], "PASSED")

        # P1 reversed order [11,13] & [9,11] -> still PASSED after sort
        p1_rev = mw.route("studio_booking", "occupied_hours", now=T0 + 3,
                          context={"intervals": [[11, 13], [9, 11]]})
        self.assertTrue(p1_rev["matched"])
        self.assertEqual(p1_rev["precondition_status"], "PASSED")

        # P2: 部分重叠 [9,11] & [10,12] -> FAILED
        p2 = mw.route("studio_booking", "occupied_hours", now=T0 + 3,
                      context={"intervals": [[9, 11], [10, 12]]})
        self.assertFalse(p2["matched"])
        self.assertEqual(p2["decision"], "SYSTEM2_FALLBACK")
        self.assertEqual(p2["reason"], "PRECONDITION_NOT_MET")
        self.assertTrue(p2["candidate_retrieved"])
        self.assertEqual(p2["candidate_item_id"], "booking")
        self.assertEqual(p2["precondition_status"], "FAILED")
        self.assertTrue(p2["failed_predicates"])

        # P3: 中间空一小时 [9,11] & [12,14] -> FAILED
        p3 = mw.route("studio_booking", "occupied_hours", now=T0 + 3,
                      context={"intervals": [[9, 11], [12, 14]]})
        self.assertFalse(p3["matched"])
        self.assertEqual(p3["precondition_status"], "FAILED")

        # P4: 完全重复 [9,11] & [9,11] -> FAILED
        p4 = mw.route("studio_booking", "occupied_hours", now=T0 + 3,
                      context={"intervals": [[9, 11], [9, 11]]})
        self.assertFalse(p4["matched"])
        self.assertEqual(p4["precondition_status"], "FAILED")

        # P5: 缺少开始时间 [9,11] & [None,13] -> MISSING_CONTEXT
        p5 = mw.route("studio_booking", "occupied_hours", now=T0 + 3,
                      context={"intervals": [[9, 11], [None, 13]]})
        self.assertFalse(p5["matched"])
        self.assertEqual(p5["decision"], "SYSTEM2_FALLBACK")
        self.assertEqual(p5["reason"], "MISSING_CONTEXT")
        self.assertTrue(p5["candidate_retrieved"])
        self.assertEqual(p5["precondition_status"], "MISSING_CONTEXT")
        self.assertIn("intervals[1].start", p5["missing_fields"])

        # P6: 未登记标签 -> NO_ELIGIBLE_CORE
        p6 = mw.route("studio_booking", "occupied_hours_overlap", now=T0 + 3,
                      context={"intervals": [[9, 11], [11, 13]]})
        self.assertFalse(p6["matched"])
        self.assertEqual(p6["reason"], "NO_ELIGIBLE_CORE")
        self.assertFalse(p6["candidate_retrieved"])
        self.assertEqual(p6["precondition_status"], "NOT_APPLICABLE")

    def test_missing_context_entirely_fails_closed(self):
        mw = AutonomousExperienceMiddleware(self.db)
        _make_core(mw, "cfg1", "config_audit", "prod_only", "prod skill",
                   precondition={"required_fields": ["env"], "predicates": [{"op": "eq", "field": "env", "value": "prod"}]})
        r = mw.route("config_audit", "prod_only", now=T0 + 3)
        self.assertFalse(r["matched"])
        self.assertEqual(r["reason"], "MISSING_CONTEXT")
        self.assertEqual(r["missing_fields"], ["env"])

    def test_no_precondition_is_backward_compatible(self):
        mw = AutonomousExperienceMiddleware(self.db)
        _make_core(mw, "legacy1", "monthly_close_recon", "monthly_close", "legacy skill")
        r = mw.route("monthly_close_recon", "monthly_close", now=T0 + 3)
        self.assertTrue(r["matched"])
        self.assertEqual(r["precondition_status"], "NOT_REQUIRED")
        self.assertTrue(r["candidate_retrieved"])

    def test_all_whitelist_predicates_work(self):
        mw = AutonomousExperienceMiddleware(self.db)
        precond = {
            "required_fields": ["env", "tier", "count", "ratio", "exempt"],
            "predicates": [
                {"op": "eq", "field": "env", "value": "prod"},
                {"op": "ne", "field": "exempt", "value": True},
                {"op": "in", "field": "tier", "value": ["gold", "platinum"]},
                {"op": "not_in", "field": "tier", "value": ["sandbox"]},
                {"op": "gt", "field": "count", "value": 0},
                {"op": "ge", "field": "count", "value": 1},
                {"op": "lt", "field": "ratio", "value": 1.0},
                {"op": "le", "field": "ratio", "value": 0.5},
            ],
        }
        _make_core(mw, "multi", "config_policy", "strict_guard", "strict skill", precondition=precond)
        ok = mw.route("config_policy", "strict_guard", now=T0 + 3,
                      context={"env": "prod", "tier": "gold", "count": 2, "ratio": 0.5, "exempt": False})
        self.assertTrue(ok["matched"])
        self.assertEqual(ok["precondition_status"], "PASSED")

        bad = mw.route("config_policy", "strict_guard", now=T0 + 3,
                       context={"env": "prod", "tier": "gold", "count": 2, "ratio": 0.5, "exempt": True})
        self.assertFalse(bad["matched"])
        self.assertEqual(bad["precondition_status"], "FAILED")

    def test_bool_does_not_match_int_in_predicates(self):
        mw = AutonomousExperienceMiddleware(self.db)
        _make_core(mw, "num1", "math", "gt_check", "skill",
                   precondition={"required_fields": ["n"], "predicates": [{"op": "ge", "field": "n", "value": 1}]})
        r = mw.route("math", "gt_check", now=T0 + 3, context={"n": True})
        self.assertFalse(r["matched"])
        self.assertEqual(r["precondition_status"], "FAILED")

    def test_invalid_precondition_rejected_at_propose(self):
        mw = AutonomousExperienceMiddleware(self.db)
        with self.assertRaises(MiddlewareError) as ctx:
            mw.propose("bad1", "d", "t", "s", "r1", 0, now=T0,
                       precondition={"predicates": [{"op": "eval_python", "field": "x", "value": "1"}]})
        self.assertEqual(ctx.exception.code, "INVALID_PRECONDITION_OP")

        with self.assertRaises(MiddlewareError) as ctx2:
            mw.propose("bad2", "d", "t", "s", "r2", 0, now=T0, precondition={"unknown_key": []})
        self.assertEqual(ctx2.exception.code, "INVALID_PRECONDITION")

    def test_unknown_op_fails_closed_in_evaluator(self):
        res = _evaluate_precondition({"required_fields": ["x"], "predicates": [{"op": "evil", "field": "x", "value": 1}]}, {"x": 1})
        self.assertEqual(res["status"], "FAILED")
        self.assertTrue(res["failed_predicates"])

    def test_invalid_context_type_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db)
        _make_core(mw, "c1", "d", "t", "s")
        with self.assertRaises(MiddlewareError) as ctx:
            mw.route("d", "t", now=T0 + 3, context="not-a-dict")  # type: ignore[arg-type]
        self.assertEqual(ctx.exception.code, "INVALID_CONTEXT")

    def test_precondition_persists_across_restart(self):
        mw = AutonomousExperienceMiddleware(self.db)
        precond = {"required_fields": ["env"], "predicates": [{"op": "eq", "field": "env", "value": "prod"}]}
        _make_core(mw, "p1", "config_audit", "prod_only", "skill", precondition=precond)
        fresh = AutonomousExperienceMiddleware(self.db)
        self.assertFalse(fresh.route("config_audit", "prod_only", now=T0 + 4, context={"env": "staging"})["matched"])
        self.assertTrue(fresh.route("config_audit", "prod_only", now=T0 + 4, context={"env": "prod"})["matched"])

    def test_intervals_touch_invalid_shape_and_nan_fail_closed(self):
        mw = AutonomousExperienceMiddleware(self.db)
        _make_core(mw, "iv1", "studio", "hours", "skill",
                   precondition={"required_fields": ["intervals"], "predicates": [{"op": "intervals_touch", "field": "intervals"}]})
        for bad_iv in ([[9, 11]], [[11, 9], [11, 13]], [[True, 11], [11, 13]], [[float("nan"), 11], [11, 13]]):
            r = mw.route("studio", "hours", now=T0 + 3, context={"intervals": bad_iv})
            self.assertFalse(r["matched"])
            self.assertEqual(r["precondition_status"], "FAILED")

    def test_duplicate_required_fields_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db)
        with self.assertRaises(MiddlewareError):
            mw.propose("dup1", "d", "t", "s", "r1", 0, now=T0,
                       precondition={"required_fields": ["a", "a"], "predicates": []})

    def test_numeric_predicate_non_finite_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db)
        with self.assertRaises(MiddlewareError):
            mw.propose("nan1", "d", "t", "s", "r1", 0, now=T0,
                       precondition={"required_fields": ["a"], "predicates": [{"op": "gt", "field": "a", "value": float("inf")}]})


class PauseAttributionAndRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.db = Path(self.td.name) / "recovery.sqlite"

    def tearDown(self):
        self.td.cleanup()

    def _paused_item(self, mw: AutonomousExperienceMiddleware, item_id: str = "exp1"):
        _make_core(mw, item_id, "code_repair", "python_repair", "repair skill")
        c = mw.record_outcome(item_id, "conflict-1", False, now=T0 + 10)
        self.assertEqual(c["action"], "PAUSED_ON_CONFLICT")
        self.assertEqual(c["stage"], "PAUSED")
        return c

    def test_revoke_on_experience_defect(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        rev = mw.review_paused_item("exp1", "rev-1", "EXPERIENCE_DEFECT", "REVOKE",
                                    "Rule gave wrong answer on valid input", now=T0 + 11)
        self.assertEqual(rev["stage"], "REVOKED")
        self.assertEqual(rev["action"], "REVOKED_BY_REVIEW")
        self.assertFalse(mw.route("code_repair", "python_repair", now=T0 + 12)["matched"])
        fresh = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self.assertEqual(fresh.lifecycle_status("exp1", now=T0 + 12)["stage"], "REVOKED")

    def test_resume_on_execution_transient_goes_to_probation_not_core(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        res = mw.review_paused_item("exp1", "rev-1", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION",
                                    "Transient API timeout caused failure; skill itself verified", now=T0 + 11)
        self.assertEqual(res["stage"], "PROBATION")
        self.assertEqual(res["action"], "RESUMED_TO_PROBATION")
        self.assertEqual(res["resume_count"], 1)
        # Must NOT route while in PROBATION
        self.assertFalse(mw.route("code_repair", "python_repair", now=T0 + 12)["matched"])
        # Must re-earn min_passes_for_core=3 verified passes to re-promote to CORE
        p1 = mw.record_outcome("exp1", "reverify-1", True, now=T0 + 13)
        p2 = mw.record_outcome("exp1", "reverify-2", True, now=T0 + 14)
        self.assertEqual(p1["stage"], "PROBATION")
        self.assertEqual(p2["stage"], "PROBATION")
        p3 = mw.record_outcome("exp1", "reverify-3", True, now=T0 + 15)
        self.assertEqual(p3["stage"], "CORE")
        self.assertEqual(p3["action"], "PROMOTED_TO_CORE")
        # Now routes again, and persists across restart!
        self.assertTrue(mw.route("code_repair", "python_repair", now=T0 + 16)["matched"])
        fresh = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self.assertTrue(fresh.route("code_repair", "python_repair", now=T0 + 16)["matched"])
        self.assertEqual(fresh.lifecycle_status("exp1", now=T0 + 16)["resume_count"], 1)

    def test_cannot_resume_if_attribution_is_experience_defect(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        with self.assertRaises(MiddlewareError) as ctx:
            mw.review_paused_item("exp1", "rev-bad", "EXPERIENCE_DEFECT", "RESUME_TO_PROBATION",
                                  "trying to bypass", now=T0 + 11)
        self.assertEqual(ctx.exception.code, "INVALID_ATTRIBUTION_VERDICT")

    def test_cannot_resume_if_attribution_is_precondition_gap(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        with self.assertRaises(MiddlewareError) as ctx:
            mw.review_paused_item("exp1", "rev-gap", "PRECONDITION_GAP", "RESUME_TO_PROBATION",
                                  "must revoke and repropose with stricter precondition", now=T0 + 11)
        self.assertEqual(ctx.exception.code, "INVALID_ATTRIBUTION_VERDICT")

    def test_review_idempotency_and_conflict_rejection(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        r1 = mw.review_paused_item("exp1", "rev-idem", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION",
                                   "verified ok", now=T0 + 11)
        self.assertEqual(r1["action"], "RESUMED_TO_PROBATION")
        r2 = mw.review_paused_item("exp1", "rev-idem", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION",
                                   "verified ok", now=T0 + 12)
        self.assertEqual(r2["action"], "DUPLICATE_REVIEW_IGNORED")
        with self.assertRaises(MiddlewareError) as ctx:
            mw.review_paused_item("exp1", "rev-idem", "EXPERIENCE_DEFECT", "REVOKE",
                                  "different payload", now=T0 + 13)
        self.assertEqual(ctx.exception.code, "CONFLICTING_REVIEW_ID")

    def test_max_resumes_cap_forces_revoke(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True, max_resumes=2)
        self._paused_item(mw)
        # Resume #1
        self.assertEqual(mw.review_paused_item("exp1", "r1", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION", "ok1", now=T0 + 11)["action"], "RESUMED_TO_PROBATION")
        for i in range(3):
            mw.record_outcome("exp1", f"p1-{i}", True, now=T0 + 12 + i)
        mw.record_outcome("exp1", "c2", False, now=T0 + 20)
        # Resume #2
        self.assertEqual(mw.review_paused_item("exp1", "r2", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION", "ok2", now=T0 + 21)["action"], "RESUMED_TO_PROBATION")
        for i in range(3):
            mw.record_outcome("exp1", f"p2-{i}", True, now=T0 + 22 + i)
        mw.record_outcome("exp1", "c3", False, now=T0 + 30)
        # Resume #3 exceeds max_resumes=2 -> forced REVOKED
        r3 = mw.review_paused_item("exp1", "r3", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION", "ok3", now=T0 + 31)
        self.assertEqual(r3["stage"], "REVOKED")
        self.assertEqual(r3["action"], "REVOKED_MAX_RESUMES_EXCEEDED")

    def test_review_non_paused_item_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        _make_core(mw, "core1", "d", "t", "s")
        with self.assertRaises(MiddlewareError) as ctx:
            mw.review_paused_item("core1", "r1", "EXPERIENCE_DEFECT", "REVOKE", "not paused", now=T0 + 5)
        self.assertEqual(ctx.exception.code, "ITEM_NOT_PAUSED")

    def test_review_backward_timestamp_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        with self.assertRaises(MiddlewareError) as ctx:
            mw.review_paused_item("exp1", "r1", "EXPERIENCE_DEFECT", "REVOKE", "back in time", now=T0 + 9)
        self.assertEqual(ctx.exception.code, "NON_MONOTONIC_FEEDBACK")

    def test_policy_mismatch_on_max_resumes_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True, max_resumes=2)
        _make_core(mw, "p1", "d", "t", "s")
        with self.assertRaises(MiddlewareError) as ctx:
            AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True, max_resumes=1)
        self.assertEqual(ctx.exception.code, "INCOMPATIBLE_LEDGER")

    def test_invalid_attribution_or_verdict_rejected(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        with self.assertRaises(MiddlewareError):
            mw.review_paused_item("exp1", "r1", "UNKNOWN_REASON", "REVOKE", "ev", now=T0 + 11)
        with self.assertRaises(MiddlewareError):
            mw.review_paused_item("exp1", "r1", "EXECUTION_TRANSIENT", "JUMP_TO_CORE", "ev", now=T0 + 11)

    def test_mcp_untrusted_client_cannot_call_review_paused(self):
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self._paused_item(mw)
        req = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "experience_review_paused",
                "arguments": {
                    "item_id": "exp1",
                    "review_id": "mcp-evil-1",
                    "attribution": "EXECUTION_TRANSIENT",
                    "verdict": "RESUME_TO_PROBATION",
                    "evidence_summary": "untrusted self unpause",
                },
            },
        }) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "a2a_vec.mcp_middleware", "--db", str(self.db), "--pause-on-first-conflict"],
            input=req.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0)
        resp = json.loads(proc.stdout.decode("utf-8").strip())
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("HOST_VERIFICATION_REQUIRED", resp["result"]["content"][0]["text"])
        # Confirm item is STILL PAUSED
        fresh = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        self.assertEqual(fresh.lifecycle_status("exp1", now=T0 + 20)["stage"], "PAUSED")

    def test_mcp_route_with_context_precondition(self):
        import time
        mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        _make_core(mw, "booking", "studio_booking", "occupied_hours", "仅限首尾相接排期相加",
                   precondition={"required_fields": ["intervals"], "predicates": [{"op": "intervals_touch", "field": "intervals"}]},
                   base_t=int(time.time()) - 100)
        reqs = "\n".join([
            json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "experience_route", "arguments": {
                    "domain": "studio_booking", "task_class": "occupied_hours",
                    "context": {"intervals": [[9, 11], [11, 13]]},
                }},
            }),
            json.dumps({
                "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "experience_route", "arguments": {
                    "domain": "studio_booking", "task_class": "occupied_hours",
                    "context": {"intervals": [[9, 11], [10, 12]]},
                }},
            }),
        ]) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "a2a_vec.mcp_middleware", "--db", str(self.db), "--pause-on-first-conflict"],
            input=reqs.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0)
        lines = [json.loads(l) for l in proc.stdout.decode("utf-8").splitlines() if l.strip()]
        r1 = json.loads(lines[0]["result"]["content"][0]["text"])
        r2 = json.loads(lines[1]["result"]["content"][0]["text"])
        self.assertTrue(r1["matched"])
        self.assertEqual(r1["precondition_status"], "PASSED")
        self.assertFalse(r2["matched"])
        self.assertEqual(r2["precondition_status"], "FAILED")


if __name__ == "__main__":
    unittest.main()
