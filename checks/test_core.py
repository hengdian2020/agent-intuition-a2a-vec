"""Deterministic generative tests of A2A-VEC state, replay and retrieval."""
import json
import os
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

from a2a_vec.anchors import AnchorVerifier
from a2a_vec.epistemic import is_dead
from a2a_vec.ledger import DecisionLedger
from a2a_vec.router import A2AVecRouter, check_consistency_e4
from a2a_vec.simhash import batch_neighbors
from a2a_vec.store import EventStore, IntuitionGate
from a2a_vec.tests.test_m1b import anchored_packet


def packet(pid, **kw):
    return anchored_packet(pid, kw.pop("src",pid), 100,
                           sha=pid, principal=kw.pop("principal",pid), **kw)


def router():
    return A2AVecRouter(EventStore(), AnchorVerifier())


class Retrieval(unittest.TestCase):
    def test_parallel_sum_all_distances_and_radii(self):
        hashes = [(1<<i)-1 for i in range(65) for _ in range(65)]
        radii = list(range(65))*65
        queries = [0, 1, (1<<64)-1, 0x5555555555555555]
        for q, hits in zip(queries, batch_neighbors(hashes, radii, queries)):
            self.assertEqual(hits,[i for i,h in enumerate(hashes) if bin(h^q).count("1")<=radii[i]])

    def test_batch_equals_serial_after_in_place_edits(self):
        rng = random.Random(500)
        r = router()
        for i in range(300):
            p = packet(str(i),lsh=f"0x{rng.getrandbits(64):016x}")
            p.vec_header.sem.domain=(12,i%3)
            p.vec_header.epi.r_lsh = rng.randrange(65)
            p.vec_header.epi.conf = rng.choice([.3,.4,.9])
            r.store.packets[p.id]=p
        self.assertEqual(r.query_many([],100),[])
        requests=[((12,i%4),f"0x{rng.getrandbits(64):016X}") for i in range(36)]
        for now in (100, 1000, 10000, 100000):
            for p in rng.sample(list(r.store.packets.values()),50):
                p.status = rng.choice(["FROZEN","COLD","ACTIVE"])
                p.vec_header.sem.domain=(12,rng.randrange(3))
                p.vec_header.epi.r_lsh=rng.randrange(65)
            for req in (requests,requests[:2]):
                self.assertEqual(r.query_many(iter(req),now),[r.query(*q, now) for q in req])

    def test_gate_preserves_first_eligible_and_rng(self):
        r = random.Random(10)
        gate = IntuitionGate(10,.25)
        for i in range(60):
            candidates=[packet(str(j)) for j in range(i%10)]
            for p in candidates:
                p.status = r.choice(["ACTIVE","FROZEN"])
                p.vec_header.epi.state_eff = r.randint(1,2)
            eligible=[p for p in candidates if p.status=="ACTIVE" and p.vec_header.epi.state_eff>=2
                      and not is_dead(p,100)]
            before=gate.rng.getstate()
            _,result = gate.decide(candidates,100)
            self.assertEqual(result, eligible[0] if eligible else None)
            self.assertEqual(before==gate.rng.getstate(),not eligible)


class Evidence(unittest.TestCase):
    def test_restart_and_tamper(self):
        with TemporaryDirectory() as td:
            f=Path(td)/"evidence"
            for n in range(1,16):
                ledger=DecisionLedger(f)
                payload={"values":[n]}
                row=ledger.append("demo",payload,n)
                row["payload"].clear()
                payload.clear()
                self.assertEqual(ledger.seq,n)
                self.assertTrue(ledger.verify())
            data=f.read_bytes()
            for i in range(n):
                rows=ledger.entries.copy()
                rows[i]=dict(rows[i],injected=i)
                f.write_text("".join(json.dumps(x)+"\n" for x in rows))
                self.assertFalse(ledger.verify())
                with self.assertRaises(ValueError):
                    DecisionLedger(f)
            f.write_bytes(data[:-1])
            with self.assertRaises(ValueError):
                DecisionLedger(f)
            f.write_bytes(data)
            for key in list(ledger.entries[0]):
                value=ledger.entries[0].pop(key)
                self.assertFalse(ledger.verify())
                ledger.entries[0][key]=value
            ledger.entries.pop()
            self.assertFalse(ledger.verify())

    def test_relative_event_paths_and_aliases(self):
        with TemporaryDirectory() as td:
            old=Path.cwd()
            try:
                os.chdir(td)
                for name in ("events","nested/events","证据"):
                    store=EventStore(name)
                    data={"x":[1]}
                    store.append_event("event","pid",data,2)
                    data["x"].clear()
                    self.assertEqual(json.loads(Path(name).read_text()),store.events[0])
            finally:
                os.chdir(old)

    def test_io_failure_does_not_commit(self):
        with TemporaryDirectory() as td:
            ledger=DecisionLedger()
            store=EventStore()
            for i in range(10):
                store.jsonl_path=ledger.jsonl_path=td
                for method,args in ((store.append_event,("event","p",{},i)),
                                    (ledger.append,("demo",{},i))):
                    with self.assertRaises(OSError):
                        method(*args)
                self.assertEqual((store.events,ledger.entries,ledger.seq),([],[],0))


class Routing(unittest.TestCase):
    def test_exact_integer_comparison(self):
        p,q=packet("p"),packet("q")
        for n in range(53,154,3):
            p.payload.data={"x":2**n}
            q.payload.data={"x":2**n+1}
            self.assertEqual(check_consistency_e4(p,q),"CONFLICT")

    def test_tombstones_and_replays(self):
        for t in (101, 102, 100000):
            r=router()
            p=packet("p")
            r.ingest(p,100)
            self.assertEqual(r.ingest(p,t)["status"],"IDEMPOTENT_OK")
            self.assertEqual((p.created_at,p.last_verified_at),(100,100))
            self.assertEqual(r.ingest(packet("p",src="other"),t)["status"],"REJECT_ID_COLLISION")
            new=packet("q",src="p",op="UPDATE",target_id="p",finished_at=t)
            r.ingest(new,t)
            self.assertEqual(p.superseded_by,"q")
            self.assertEqual(r.ingest(new,t+1)["status"],"IDEMPOTENT_OK")
            stale=packet("r",src="p",op="UPDATE",target_id="p",finished_at=t)
            self.assertEqual(r.ingest(stale,t+1)["status"],"REJECT_TARGET_LOCKED")
            self.assertEqual(p.superseded_by,"q")
            contra=packet("c",op="CONTRADICT",target_id="p",finished_at=t)
            r.ingest(contra,t+1)
            self.assertEqual(p.status,"SUPERSEDED")
            self.assertEqual(p.vec_header.epi.conf,.95)

    def test_update_matrix(self):
        for src,change,expected in (
            ("a","opposite","REJECT_SELF_CONTRADICTION"),("b","opposite","FROZEN_FOR_ARBITRATION"),
            ("b","same","ARBITRATION_REQUIRED"),("a","lower","REJECT_NON_MONOTONIC"),
            ("a","missing_anchor","REJECT_NON_MONOTONIC"),("a","changed_key","REJECT_CLAIM_MISMATCH")):
            for conf in (.5,.7,.8):
                r=router()
                p=packet("a",conf=conf)
                r.ingest(p,100)
                q=packet("q",src=src,op="UPDATE",target_id="a",conf=conf-.1 if change=="lower" else conf,
                         claim_key="x" if change=="changed_key" else p.payload.claim_key,
                         polarity="NEG" if change=="opposite" else "POS")
                if change=="missing_anchor":
                    q.anchors.clear()
                self.assertEqual(r.ingest(q,100)["status"],expected)
                self.assertIsNone(p.superseded_by)

    def test_unverified_anchors_cannot_add_votes_or_independence(self):
        for attr,value in (("artifact_root_writable_by_agent",True),("engine_id","untrusted"),
                           ("engine_sha256","bad")):
            r=router()
            p=packet("a")
            r.ingest(p,100)
            q=packet("q",principal="a",op="CONTRADICT",target_id="a")
            extra=packet("extra").anchors[0]
            setattr(extra.receipt,attr,value)
            q.anchors.append(extra)
            self.assertEqual(r.arbitration.valid_anchor_count(q),1)
            self.assertEqual(r.ingest(q,100)["status"],"SAME_SOURCE_IGNORED")
            self.assertEqual(p.vec_header.epi.conf,.95)

    def test_every_loser_is_released(self):
        for n in range(2,9):
            r=router()
            parties=[str(i) for i in range(n)]
            r.store.packets.update({i:packet(i) for i in parties})
            with self.assertRaises(ValueError):
                r.arbitration.request_freeze("a",["0"]*n,100)
            cid=r.arbitration.request_freeze("a",parties,100)["case_id"]
            res=r.arbitration.resolve(cid,101,manual_winner="0")
            self.assertEqual(res["losers"],parties[1:])
            self.assertEqual([p.status for p in r.store.packets.values()],["ACTIVE"]+["COLD"]*(n-1))

    def test_dag_has_no_false_cycles_and_never_upgrades_state(self):
        for n in range(2,8):
            r=router()
            for i in range(n+1):
                refs=[] if i==0 else list(dict.fromkeys(["0",str(i-1)]))
                p=packet(str(i),op="DERIVE" if i else "ASSERT",refs=refs)
                p.vec_header.epi.state_eff=2
                p.vec_header.epi.conf=.55 if i==1 else .9
                r.store.packets[p.id]=p
            p.vec_header.epi.state_eff=0
            first=r.cascade.cascade(["0"],100)
            self.assertFalse(first["cycles"])
            self.assertEqual(p.vec_header.epi.state_eff,0)
            self.assertEqual(p.vec_header.epi.conf,.55)
            self.assertEqual(r.cascade.cascade(["0"],100)["affected"],[])

    def test_derive_follows_supersession_chain(self):
        for n in range(2,9):
            r=router()
            for i in range(n):
                p=packet(str(i),conf=.55 if i==n-1 else .9)
                if i<n-1:
                    p.status,p.superseded_by="SUPERSEDED",str(i+1)
                r.store.packets[p.id]=p
            q=packet("child",op="DERIVE",refs=["0"])
            r.store.packets[q.id]=q
            r.cascade.cascade([str(n-1)],100)
            self.assertEqual(q.vec_header.epi.conf,.55)
