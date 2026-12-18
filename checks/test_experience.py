"""Black-box properties of the two local backends, API, report and CLI."""
import hashlib
import json
import random
import sqlite3
import tempfile
import unittest
from pathlib import Path
from a2a_vec.__main__ import PIN, EXAMPLE, QUERY, demo
from a2a_vec.api import Experience
from a2a_vec.backends import open_store
from a2a_vec.hard_rule.schema import HardRuleError
from a2a_vec.hard_rule.store_lock import GENESIS_SHA256
from a2a_vec.report import FLAGS, report
from a2a_vec.tests.test_m4_hg4 import _base, _write

H, S, START, END = "q01-rule","q01-hint",1767225600,2082758400


class Local(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.paths=[self.root/("events."+ext) for ext in ("jsonl","sqlite")]

    def engines(self):
        return [Experience(p,EXAMPLE,PIN) for p in self.paths]

    def test_canonical_backend_equivalence_and_stale_writes(self):
        rng=random.Random(52)
        stores=list(map(open_store,self.paths))
        for i in range(12):
            items=[{"unicode":"测试","a":(rng.randint(-30,30),[j,True,"n"])} for j in range(1+i)]
            saved=[s.append_many(items) for s in stores]
            self.assertEqual(*saved)
            for s in stores:
                with self.assertRaises(HardRuleError):
                    s.append_many([{"late":i}],expected_head=GENESIS_SHA256)
                self.assertEqual(s.verify()[-1],saved[0][-1])

    def test_tail_validation_requires_out_of_band_pin(self):
        for path in self.paths:
            store=open_store(path)
            saved=store.append_many([{"step":i} for i in range(4)])
            if path.suffix==".sqlite":
                db=sqlite3.connect(str(path))
                with db:
                    db.execute("DELETE FROM events WHERE seq=4")
                db.close()
            else:
                path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))
            self.assertEqual(len(store.verify()),3)
            with self.assertRaises(HardRuleError):
                store.verify(expected_head=saved[-1].entry_sha256)

    def test_batch_invalid_last_leaves_no_prefix(self):
        for path in self.paths:
            store=open_store(path)
            for bad in ([1],{"a":float("inf")},{1:1},{"n":[{2:"v"}]}):
                with self.assertRaises(HardRuleError):
                    store.append_many([{"earlier":1},bad])
                self.assertEqual(store.verify(),())

    def test_tampered_sql_fails(self):
        path=self.paths[1]
        store=open_store(path)
        store.append({"x":"a"})
        db=sqlite3.connect(path)
        with db:
            db.execute("UPDATE events SET body=replace(body,?,?)",('"a"','"b"'))
        db.close()
        with self.assertRaises(HardRuleError):
            store.verify()

    def test_transaction_and_generation(self):
        for path,e in zip(self.paths,self.engines()):
            stale=Experience(path,EXAMPLE,PIN)
            for bad in ((H,H),(H,"unknown"),()):
                with self.assertRaises(ValueError):
                    e.ingest(*bad,now=START)
                self.assertFalse(e.audit(now=START)["states"])
            e.ingest(H,S,now=START)
            with self.assertRaises(HardRuleError):
                stale.ingest(S,now=START)
            with self.assertRaises(HardRuleError):
                stale.query(**QUERY,now=START)
            self.assertEqual(Experience(path,EXAMPLE,PIN).audit(now=START)["entries"],1)

    def test_catalog_requires_pinned_bytes_and_paired_gate(self):
        path=self.root/"catalog.json"
        gate=self.root/"GATE_SUMMARY.tsv"
        good=EXAMPLE.with_name(gate.name).read_bytes()
        def pin(p):
            return hashlib.sha256(p.read_bytes()).hexdigest()
        for tampered in (good.replace(b"Q01\t1",b"Q01\t0"),good+good.splitlines(keepends=True)[1],b""):
            path.write_bytes(EXAMPLE.read_bytes())
            gate.write_bytes(tampered)
            with self.assertRaises(ValueError):
                Experience(self.paths[0],path,PIN)
            doc=json.loads(path.read_bytes())
            doc["gate_sha256"]=pin(gate)
            path.write_text(json.dumps(doc))
            for key in (PIN,pin(path)):
                with self.assertRaises(ValueError):
                    Experience(self.paths[0],path,key)

    def test_lifetime_clock_and_no_revocation_revival(self):
        for e in self.engines():
            for ts in (False,START-1,END+1,1e12):
                with self.assertRaises(ValueError):
                    e.ingest(H,now=ts)
            e.ingest(H,S,now=START)
            self.assertTrue(e.query(**QUERY,now=END)["hard"])
            self.assertFalse(e.query(**QUERY,now=END)["suggestions_only"])
            self.assertFalse(e.query(**QUERY,now=END+1)["hard"])
            e.retract(H,"obsolete",now=START+2)
            for op in (lambda:e.ingest(H,now=START+2),lambda:e.rollback(H,"no",now=START+2),
                       lambda:e.freeze(H,"no",now=START+2),lambda:e.audit(now=START)):
                with self.assertRaises(ValueError):
                    op()

    def test_hard_and_soft_are_not_interchangeable(self):
        for e in self.engines():
            e.ingest(H,S,now=START)
            for key,val in (("scope",{"limit":True}),("scope",{"limit":3.0}),("scope",{"limit":"3"}),
                            ("scope",{"limit":3,"extra":1}),("domain","other")):
                result=e.query(**{**QUERY,key:val},now=START)
                self.assertEqual([result["hard"],result["suggestions_only"]],[[],[]])
            for variant in ("RETRY STAMP","retry   stamp","retry stamp".upper()):
                result=e.query(**{**QUERY,"trigger":variant},now=START)
                self.assertEqual(result["route"],"system2")
                self.assertTrue(result["suggestions_only"])
                self.assertFalse(result["hard"])
            e.freeze(H,"test",now=START)
            self.assertFalse(e.query(**QUERY,now=START)["hard"])
            e.rollback(H,"recheck",now=START)
            self.assertTrue(e.query(**QUERY,now=START)["hard"])
            self.assertEqual(len(e.audit(history=True,now=START)["history"]),3)

    def test_shadow_id_uniqueness_and_decreasing_confidence(self):
        for e in self.engines():
            e.ingest(H,S,now=START)
            conf=[e.query(**QUERY,now=START+offset)["suggestions_only"][0]["confidence"]
                  for offset in (0,10,3600,86400)]
            self.assertTrue(all(a>b for a,b in zip(conf,conf[1:])))
            e.review(S,"req","agree","x",now=START+20)
            with self.assertRaises(ValueError):
                e.review(S,"req","conflict","x",now=START+20)
            e.review(S,"req2","conflict","x",now=START+30)
            self.assertFalse(e.query(**QUERY,now=START+30)["suggestions_only"])
            self.assertEqual(e.audit(now=START+30)["conflicts"],1)
            with self.assertRaises(ValueError):
                e.rollback(S,"late",now=END)

    def test_duplicate_scope_fails_whole_batch(self):
        doc=json.loads(EXAMPLE.read_bytes())
        doc["items"].append(dict(doc["items"][0],id="other",text="wrong"))
        p=self.root/"catalog.json"
        p.write_text(json.dumps(doc))
        p.with_name("GATE_SUMMARY.tsv").write_bytes(EXAMPLE.with_name("GATE_SUMMARY.tsv").read_bytes())
        for path in self.paths:
            e=Experience(path,p,hashlib.sha256(p.read_bytes()).hexdigest())
            with self.assertRaises(ValueError):
                e.ingest(H,"other",now=START)
            self.assertEqual(e.audit(now=START)["entries"],0)

    def test_excluded_unknown_and_synthetic_never_pass(self):
        row,pair=_base()
        r,p=_write(self.root,row,pair)
        t=self.root/"telemetry.jsonl"
        missing=report(r,p)
        self.assertIsNone(missing["adverse"]["timeout"]["rate"])
        for k in FLAGS:
            t.write_text(json.dumps(dict(request_id=row["request_id"],**{k:True})))
            rep=report(r,p,t)
            self.assertEqual(rep["m3"]["n_records"],0)
            self.assertEqual(rep["adverse"][k]["rate"],1.)
            self.assertFalse(rep["eligible_for_review"])
            for bad in (dict(request_id=row["request_id"],**{k:0}),dict(request_id="alien",**{k:False})):
                t.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    report(r,p,t)
        r,p=_write(self.root,dict(row,synthetic=True),pair)
        self.assertEqual(report(r,p)["m3"]["n_records"],0)

    def test_demo_reproducible_including_chain(self):
        self.assertEqual(demo(),demo())
