"""Adversarial regression checks for candidate-only behavior, no model calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC), str(SRC/"A2A-VEC/validators"), str(SRC/"v2_2_fixtures")]
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware as Middleware, MiddlewareError
from a2a_vec.backends import open_store
from a2a_vec.hard_rule.schema import HardRuleError
from a2a_vec.triage import compare_for_review
import check_config
import verify_v22_fixtures as v22

D = "monthly_close_recon"
C = "monthly_close"
T = 1800000000


class MiddlewareTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"ledger.sqlite"
        self.m = Middleware(self.path)
        self.m.propose("id",D,C,"核对字段","e1",0,now=T)

    def promote(self):
        for i in (2,3):
            self.m.record_outcome("id","e"+str(i),True,now=T+i)

    def test_restart_cannot_double_count(self):
        self.m.record_outcome("id","e2",True,now=T+1)
        sub = Middleware(self.path)
        result = sub.record_outcome("id","e2",True,now=T+3)
        self.assertEqual(result["action"],"DUPLICATE_IGNORED")
        self.assertEqual(sub.audit(now=T+3)["chain_entries"],2)
        self.assertFalse(sub.route(D,C,now=T+3)["matched"])

    def test_conflicting_replay_rejected(self):
        self.m.record_outcome("id","e2",True,now=T+1)
        with self.assertRaises(MiddlewareError):
            self.m.record_outcome("id","e2",False,now=T+2)
        self.assertEqual(self.m.audit(now=T+3)["chain_entries"],2)

    def test_cannot_recycle_source(self):
        with self.assertRaises(MiddlewareError):
            self.m.record_outcome("id","e1",True,now=T+1)

    def test_false_is_not_a_string(self):
        for args in (("false",True),(1,1),(True,"true"),(False,0),(None,True)):
            with self.assertRaises(MiddlewareError):
                self.m.record_outcome("id","e2",*args,now=T+1)
        self.assertEqual(self.m.audit(now=T)["chain_entries"],1)

    def test_no_backward_clock(self):
        with self.assertRaises(MiddlewareError):
            self.m.record_outcome("id","e2",True,now=T-1)
        self.promote()
        self.assertFalse(self.m.route(D,C,now=T)["matched"])

    def test_invalid_identifiers(self):
        for value in ("", " ",None,123,[], " o", "o ", "a\nb"):
            with self.assertRaises(MiddlewareError):
                self.m.record_outcome("id",value,True,now=T+2)

    def test_similar_labels_do_not_grant_scope(self):
        self.promote()
        for c in ("monthly_open","monthly_close_v2","monthly_close_void","monthly_close_disabled",C.upper()):
            self.assertFalse(self.m.route(D,c,now=T+4)["matched"])
        self.assertTrue(self.m.route(D,C,now=T+4)["matched"])

    def test_ambiguous_active_experiences_fall_back(self):
        self.promote()
        self.m.propose("second",D,C,"相反的操作","p",0,now=T+5)
        self.m.record_outcome("second","a",True,now=T+6)
        self.m.record_outcome("second","b",True,now=T+7)
        hit=Middleware(self.path).route(D,C,now=T+8)
        self.assertFalse(hit["matched"])
        self.assertEqual(hit["reason"],"AMBIGUOUS_CORE")

    def test_probation_failure_round_trip(self):
        self.m.record_outcome("id","bad",False,now=T+5)
        self.assertEqual(self.m.audit(now=T+5)["items"]["id"]["conflicts"],1)
        self.assertEqual(self.m.audit(now=T+5), Middleware(self.path).audit(now=T+5))

    def test_no_double_decay_on_replay(self):
        self.promote()
        when = T+13*86400
        self.m.record_outcome("id","bad",False,True,now=when)
        hit = self.m.route(D,C,now=when)
        self.assertTrue(hit["matched"])
        self.assertAlmostEqual(hit["conf_eff"],.33047,places=4)
        self.assertEqual(hit,Middleware(self.path).route(D,C,now=when))

    def test_penalty_idempotent_across_restart(self):
        self.promote()
        self.m.record_outcome("id","once",False,True,now=T+4)
        db = Middleware(self.path)
        db.record_outcome("id","once",False,True,now=T+5)
        self.assertTrue(db.route(D,C,now=T+5)["matched"])
        self.assertEqual(db.audit(now=T+5)["chain_entries"],5)

    def test_other_instance_sees_retirement(self):
        self.promote()
        db = Middleware(self.path)
        for i in (4,5):
            self.m.record_outcome("id",str(i),False,True,now=T+i)
        self.assertFalse(db.route(D,C,now=T+6)["matched"])
        self.assertEqual(db.audit(now=T+6)["lifecycle_counts"]["REVOKED"],1)

    def test_clock_expiry_is_visible(self):
        self.promote()
        when = T+61*86400
        self.assertFalse(self.m.route(D,C,now=when)["matched"])
        self.assertEqual(self.m.audit(now=when)["lifecycle_counts"]["EXPIRED"],1)
        self.assertEqual(self.m.lifecycle_status("id",now=when)["stage"],"EXPIRED")
        with self.assertRaises(MiddlewareError):
            self.m.record_outcome("id","r",True,now=when)

    def test_promotion_is_one_transaction(self):
        self.m.record_outcome("id","e2",True,now=T+1)
        orig = self.m.audit(now=T+2)
        with patch.object(self.m.chain,"append_many",side_effect=OSError("disk full")) as append:
            with self.assertRaises(OSError):
                self.m.record_outcome("id","e3",True,now=T+2)
            self.assertEqual([e["event"] for e in append.call_args.args[0]],["VERIFY_PASS","PROMOTE_TO_CORE"])
        self.assertEqual(orig,self.m.audit(now=T+2))
        self.assertEqual(orig,Middleware(self.path).audit(now=T+2))

    def test_retirement_is_one_transaction(self):
        self.promote()
        self.m.record_outcome("id","bad1",False,True,now=T+4)
        orig = self.m.audit(now=T+5)
        with patch.object(self.m.chain,"append_many",side_effect=OSError("disk full")) as append:
            with self.assertRaises(OSError):
                self.m.record_outcome("id","bad2",False,True,now=T+5)
            self.assertEqual([e["event"] for e in append.call_args.args[0]],["CONFLICT_PENALTY","AUTO_RETIRE"])
        self.assertEqual(orig,self.m.audit(now=T+5))

    def test_stale_writer_refused(self):
        second = Middleware(self.path)
        save = self.m.chain.append_many
        def interleave(*args,**kwargs):
            second.record_outcome("id","e2",True,now=T+2)
            return save(*args,**kwargs)
        with patch.object(self.m.chain,"append_many",side_effect=interleave):
            with self.assertRaises(HardRuleError):
                self.m.record_outcome("id","e3",True,now=T+3)
        self.assertEqual(self.m.audit(now=T+4)["items"]["id"]["verified_passes"],2)

    def test_ledger_policy_pinned(self):
        with self.assertRaises(MiddlewareError):
            Middleware(self.path,min_passes_for_core=2)
        with self.assertRaises(MiddlewareError):
            Middleware(self.path,r_lsh=20)

    def test_pre_revision_database_refused(self):
        path=self.path.with_name("old.sqlite")
        open_store(path).append({"event":"PROPOSE","item_id":"id"})
        with self.assertRaises(MiddlewareError):
            Middleware(path)

    def test_external_checkpoint(self):
        self.promote()
        head=self.m.audit(now=T+4)["chain_head"]
        Middleware(self.path,expected_head=head)
        con=sqlite3.connect(self.path)
        with con:
            con.execute("delete from events where seq>=3")
        con.close()
        with self.assertRaises(MiddlewareError):
            self.m.route(D,C,now=T+4)
        with self.assertRaises(HardRuleError):
            Middleware(self.path,expected_head=head)

    def test_no_forged_placeholder_pin(self):
        with self.assertRaises(MiddlewareError):
            self.m.propose("y",D,C,"sample","r",0,checker_sha256="bad",now=T)
        with self.assertRaises(MiddlewareError):
            self.m.propose("y",D,C,"sample","r",0,checker_engine_id="check_claim_v1",now=T)

    def test_host_verifies_pending_proposals(self):
        self.m.propose("other",D,C,"sample","untrusted",0,now=T,supervisor_verified=False)
        for i in (1,2,3):
            r=self.m.record_outcome("other",str(i),True,now=T+i)
            self.assertEqual(r["stage"],"CORE" if i==3 else "PROBATION")

    def run_rpc(self,requests):
        args=[sys.executable,"-B","-m","a2a_vec.mcp_middleware","--db",str(self.path.with_name("rpc.sqlite"))]
        payload="".join(json.dumps(dict(jsonrpc="2.0",id=i+1,method=m,params=p))+"\n" for i,(m,p) in enumerate(requests))
        p=subprocess.run(args,cwd=SRC,input=payload,capture_output=True,text=True,timeout=15)
        self.assertEqual(p.returncode,0,p.stderr)
        return [json.loads(line) for line in p.stdout.splitlines()]

    def test_mcp_no_self_promotion(self):
        prop=dict(item_id="x",domain=D,task_class=C,source_run_id="a",skill_text="new",verifier_rc=0)
        calls=[("tools/call",dict(name="experience_propose",arguments=prop))]
        for n in range(4):
            calls.append(("tools/call",dict(name="experience_record_outcome",arguments=dict(item_id="x",request_id=str(n),s1_correct=True))))
        calls.append(("tools/call",dict(name="experience_route",arguments=dict(domain=D,task_class=C))))
        replies=self.run_rpc(calls)
        def payload(r):
            return json.loads(r["result"]["content"][0]["text"])
        self.assertEqual(payload(replies[0])["verified_passes"],0)
        self.assertTrue(all(r["result"]["isError"] for r in replies[1:-1]))
        self.assertFalse(payload(replies[-1])["matched"])

    def test_rpc_bad_params_do_not_kill_server(self):
        r=self.run_rpc([("tools/call",["bad"]),("tools/call",dict(name="experience_route",
                         arguments=dict(domain=D,task_class=C,now=T))),("ping",{})])
        self.assertEqual(r[0]["error"]["code"],-32602)
        self.assertTrue(r[1]["result"]["isError"])
        self.assertEqual(r[2]["result"],{})

    def test_consistent_backends(self):
        db=Middleware(self.path.with_suffix(".jsonl"))
        db.propose("id",D,C,"核对字段","e1",0,now=T)
        self.promote()
        for i in (2,3):
            db.record_outcome("id","e"+str(i),True,now=T+i)
        self.assertEqual(db.audit(now=T+4)["chain_head"],self.m.audit(now=T+4)["chain_head"])


class FixtureTests(unittest.TestCase):
    def test_bad_frequency_detected(self):
        directory=SRC/"v2_2_fixtures/cases/V22-13/input"
        actual,expected=v22.eval_counter_case(directory,{"case_id":"V22-13","expected_json":{"eng":9}})
        self.assertEqual(actual,{"eng":3,"fin":2})
        self.assertNotEqual(actual,expected)

    def test_wrong_event_even_if_count_matches(self):
        directory=SRC/"v2_2_fixtures/cases/V22-14/input"
        with TemporaryDirectory() as d:
            text=(directory/"detail.csv").read_text()
            (Path(d)/"detail.csv").write_text(text.replace("mismatch","other"))
            actual,expected=v22.eval_counter_case(d,{"case_id":"V22-14","expected_count":2})
            self.assertEqual(actual["count"],expected["count"])
            self.assertNotEqual(actual,expected)

    def case(self,checked,violations,required=None):
        with TemporaryDirectory() as d:
            report=dict(case_id="X",checked_rules=checked,violations=violations,compliant=not violations)
            meta=dict(expected_compliant=not violations,expected_violations=violations,allowed_rule_ids=["R1","R2"],required_rule_ids=required or [])
            (Path(d)/"audit_report.json").write_text(json.dumps(report))
            (Path(d)/"meta.json").write_text(json.dumps(meta))
            return check_config.evaluate(d,Path(d)/"meta.json")[0]

    def test_violation_not_checked(self):
        with self.assertRaises(ValueError):
            self.case(["R1"],["R2"])

    def test_checked_duplicates(self):
        with self.assertRaises(ValueError):
            self.case(["R1","R1"],[])

    def test_required_distinct_from_allowed(self):
        self.assertTrue(self.case(["R1"],[]))
        with self.assertRaises(ValueError):
            self.case(["R1"],[],["R2"])

    def test_ordered_steps(self):
        self.assertEqual(compare_for_review("config_audit",'{"steps":["a","b"]}','{"steps":["b","a"]}'),"REVIEW")

    def test_equivalent_numbers(self):
        self.assertEqual(compare_for_review(D,'{"a":1.0}','{"a":1}'),"SAME_STRUCTURE")
        self.assertEqual(compare_for_review(D,'{"a":true}','{"a":1}'),"REVIEW")

    def test_ambiguous_payload(self):
        for a in ('{','{"a":2,"a":1}','{"a":NaN}','{}'):
            self.assertEqual(compare_for_review(D,a,a),"UNASSESSABLE")

    def test_unordered_rule_set(self):
        self.assertEqual(compare_for_review("config_audit",'{"violations":["a","b"]}','{"violations":["b","a"]}'),"SAME_STRUCTURE")



class StrictPauseAndTriageTests(unittest.TestCase):
    def test_pause_on_first_conflict_strict_mode(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "strict.sqlite"
            m = Middleware(db, pause_on_first_conflict=True)
            m.propose("id", D, C, "仅限首尾相接排期相加", "e1", 0, now=T)
            m.record_outcome("id", "e2", True, now=T + 1)
            m.record_outcome("id", "e3", True, now=T + 2)
            self.assertTrue(m.route(D, C, now=T + 3)["matched"])
            # First confirmed conflict immediately pauses CORE skill instead of continuing to recommend
            c1 = m.record_outcome("id", "bad1", False, True, now=T + 4)
            self.assertEqual(c1["stage"], "PAUSED")
            self.assertEqual(c1["action"], "PAUSED_ON_CONFLICT")
            self.assertFalse(m.route(D, C, now=T + 5)["matched"])
            # Replay preserves PAUSED stage and enforces matching policy
            m2 = Middleware(db, pause_on_first_conflict=True)
            self.assertEqual(m2.lifecycle_status("id", now=T + 6)["stage"], "PAUSED")
            self.assertFalse(m2.route(D, C, now=T + 6)["matched"])
            self.assertEqual(m2.record_outcome("id", "after", True, now=T + 7)["action"], "ALREADY_PAUSED")
            with self.assertRaises(MiddlewareError):
                Middleware(db, pause_on_first_conflict=False)

    def test_compare_for_review_whitespace_and_code(self):
        self.assertEqual(compare_for_review(D, '{"x":"a b"}', '{"x":"ab"}'), "REVIEW")
        self.assertEqual(compare_for_review("code_repair", "def f(x):\n    return x+1\n", "def f(x):\n    # comment\n    return x + 1\n"), "SAME_STRUCTURE")
        self.assertEqual(compare_for_review("code_repair", "def f(x):\n    return x+1\n", "def f(x):\n    return x-1\n"), "REVIEW")

if __name__=='__main__':
    unittest.main()
