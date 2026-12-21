#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S8-1 在线自治经验治理 MCP 中间件端到端不变量与状态机测试。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware, MiddlewareError


class TestS8AutonomousMiddleware(unittest.TestCase):
    def test_propose_rejects_nonzero_verifier_rc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mw = AutonomousExperienceMiddleware(Path(td) / "exp.sqlite")
            with self.assertRaises(MiddlewareError) as ctx:
                mw.propose("sk-bad", "code_repair", "python_repair", "rule", "run-1", verifier_rc=1, now=1700000000)
            self.assertEqual(ctx.exception.code, "PROPOSE_REJECTED_VERIFIER_RC")

    def test_full_autonomous_lifecycle_propose_promote_route_penalize_retire(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "exp.sqlite"
            mw = AutonomousExperienceMiddleware(db, min_passes_for_core=3)
            t0 = 1797640000

            # 1. Propose -> PROBATION (cannot bypass route yet)
            p = mw.propose(
                "sk-recon-01",
                "monthly_close_recon",
                "monthly_close",
                "先汇总借贷差额再核对科目余额，严禁修改原 CSV。",
                "run-01",
                verifier_rc=0,
                now=t0,
            )
            self.assertEqual(p["stage"], "PROBATION")
            r0 = mw.route("monthly_close_recon", "monthly_close", now=t0 + 1)
            self.assertFalse(r0["matched"])
            self.assertEqual(r0["decision"], "SYSTEM2_FALLBACK")

            # 2. Independent verified passes -> automatic promotion to CORE
            o2 = mw.record_outcome("sk-recon-01", "req-2", s1_correct=True, s2_correct=True, now=t0 + 10)
            self.assertEqual(o2["stage"], "PROBATION")
            self.assertEqual(o2["verified_passes"], 2)

            o3 = mw.record_outcome("sk-recon-01", "req-3", s1_correct=True, s2_correct=True, now=t0 + 20)
            self.assertEqual(o3["stage"], "CORE")
            self.assertEqual(o3["action"], "PROMOTED_TO_CORE")

            # 3. Live A2AVecRouter.query() bypass hit
            r1 = mw.route("monthly_close_recon", "monthly_close", now=t0 + 30)
            self.assertTrue(r1["matched"])
            self.assertEqual(r1["decision"], "EXPLOIT_S1_BYPASS")
            self.assertEqual(r1["item_id"], "sk-recon-01")
            self.assertAlmostEqual(r1["conf_eff"], 0.85, places=4)

            # 4. Agreement does not inflate conf
            ag = mw.record_outcome("sk-recon-01", "req-4", s1_correct=True, s2_correct=True, now=t0 + 40)
            self.assertEqual(ag["action"], "AGREE_NO_MUTATION")
            self.assertAlmostEqual(ag["conf_eff"], 0.85, places=4)

            # 5. 1st conflict -> Q-B penalty (0.85 -> 0.44625, r_lsh 16 -> 14)
            c1 = mw.record_outcome(
                "sk-recon-01", "req-5", s1_correct=False, s2_correct=True, s1_output="bad", s2_output="good", now=t0 + 50
            )
            self.assertEqual(c1["stage"], "CORE")
            self.assertEqual(c1["action"], "CONFLICT_PENALIZED")
            self.assertAlmostEqual(c1["conf_eff"], 0.44625, places=4)
            self.assertEqual(c1["r_lsh"], 14)

            # 6. 2nd conflict -> conf < 0.30 -> AUTOMATIC RETIREMENT (REVOKED)
            c2 = mw.record_outcome(
                "sk-recon-01", "req-6", s1_correct=False, s2_correct=True, s1_output="bad2", s2_output="good2", now=t0 + 60
            )
            self.assertEqual(c2["stage"], "REVOKED")
            self.assertEqual(c2["action"], "AUTO_RETIRED")
            self.assertLess(c2["conf_eff"], 0.30)

            # 7. Retired skill NEVER routed again
            r_after = mw.route("monthly_close_recon", "monthly_close", now=t0 + 70)
            self.assertFalse(r_after["matched"])
            self.assertEqual(r_after["decision"], "SYSTEM2_FALLBACK")

            # 8. Deterministic replay from SQLite hash-chain
            aud1 = mw.audit(now=t0 + 70)
            self.assertTrue(aud1["chain_verified"])
            self.assertEqual(len(aud1["chain_head"]), 64)
            self.assertEqual(aud1["lifecycle_counts"]["REVOKED"], 1)

            mw_replayed = AutonomousExperienceMiddleware(db, min_passes_for_core=3)
            aud2 = mw_replayed.audit(now=t0 + 70)
            self.assertEqual(aud1["chain_head"], aud2["chain_head"])
            self.assertEqual(aud2["items"]["sk-recon-01"]["stage"], "REVOKED")
            self.assertFalse(mw_replayed.route("monthly_close_recon", "monthly_close", now=t0 + 80)["matched"])

    def test_probation_failure_retires_immediately(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mw = AutonomousExperienceMiddleware(Path(td) / "exp.sqlite")
            t0 = 1797640000
            mw.propose("sk-prob", "config_audit", "config_compliance", "check json", "r-1", 0, now=t0)
            out = mw.record_outcome("sk-prob", "req-fail", s1_correct=False, s2_correct=True, now=t0 + 5)
            self.assertEqual(out["stage"], "REVOKED")
            self.assertEqual(out["action"], "PROBATION_RETIRED")

    def test_mcp_stdio_utf8_content_length_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "mcp.sqlite"
            msgs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"clientInfo": {"name": "中文客户端"}}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "experience_propose",
                        "arguments": {
                            "item_id": "mcp-sk-01",
                            "domain": "code_repair",
                            "task_class": "python_repair",
                            "skill_text": "中文最小修复规范：定位最小失败函数并静态核对边界。",
                            "source_run_id": "s8-mcp-test",
                            "verifier_rc": 0,
                        },
                    },
                },
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "experience_audit", "arguments": {}}},
            ]
            payload = b""
            for m in msgs:
                b = json.dumps(m, ensure_ascii=False).encode("utf-8")
                payload += b"Content-Length: %d\r\n\r\n" % len(b) + b

            p = subprocess.run(
                [sys.executable, "-B", "-m", "a2a_vec.mcp_middleware", "--db", str(db)],
                cwd=str(ROOT),
                input=payload,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(p.returncode, 0, msg=p.stderr.decode("utf-8", errors="ignore"))
            lines = [json.loads(l) for l in p.stdout.decode("utf-8").splitlines() if l.strip()]
            self.assertEqual(len(lines), 4)
            self.assertGreaterEqual(len(lines[1]["result"]["tools"]), 5)
            self.assertFalse(lines[2]["result"]["isError"])
            aud = json.loads(lines[3]["result"]["content"][0]["text"])
            self.assertTrue(aud["chain_verified"])
            self.assertEqual(aud["lifecycle_counts"]["PROBATION"], 1)


if __name__ == "__main__":
    unittest.main()
