"""Generated, deterministic negative cases and cross-implementation checks."""
from contextlib import redirect_stdout
from dataclasses import replace
from hashlib import blake2b, sha256
from io import StringIO
import json
import random
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import gen_manifest_sha256 as manifest
from a2a_vec.m2 import pipeline
from a2a_vec.tests.test_m2 import node, anchor, internal_anchor
from a2a_vec.tests.test_m4a import make_registry, make_rule, make_rule_key, make_scope
from a2a_vec.hard_rule.match import RuleMatcher, match_snapshot
from a2a_vec.hard_rule.schema import HardRuleError
from a2a_vec.hard_rule.store_lock import LockedChainStore
from a2a_vec.simhash import compute_simhash


class Invariants(unittest.TestCase):
    def test_majority_matches_naive(self):
        rng = random.Random(117)
        for n in range(240):
            text = "".join(rng.choices("鱼 A💡B\t|１２_", k=n))
            t = re.sub(r"\s+", "", text.lower())
            w = n % 6 + 1
            tokens = [t[i:i+w] for i in range(max(1, len(t)-w+1))] if t else []
            xs = [int.from_bytes(blake2b(x.encode(),digest_size=8).digest(),"big") for x in tokens]
            ref = sum(1 << b for b in range(64) if 2 * sum((x >> b) & 1 for x in xs) > len(xs))
            self.assertEqual(int(compute_simhash(text,w),16),ref)

    def test_receipt_and_external_must_coincide(self):
        for rc in (False, 0.0, "0", None, 1, -1, *range(2,30)):
            self.assertFalse(pipeline.run([node("a",2,anchors=[internal_anchor(),anchor(rc=rc)])])["atoms"])
        for bad in (True,"2",2.9,False,None):
            self.assertFalse(pipeline.run([node("a",bad)])["atoms"])

    def test_long_paths_and_cycles(self):
        for n in (3,1111,2500):
            steps = [node(str(i),2,[str(i+1)] if i+1<n else [],kind="tool") for i in range(n)]
            self.assertEqual(len(pipeline.run(steps)["kept_ids"]),n)
            steps[-1]["refs"] = ["0"]
            self.assertEqual(pipeline.run_atomic(steps)["atoms"],[])

    def test_dag_closed_and_permutation_invariant(self):
        rng = random.Random(741)
        for size in range(1,80):
            steps, live = [], set()
            for i in range(size):
                refs = list(map(str, rng.sample(range(i),rng.randint(0,min(i,3)))))
                ok = rng.random() > .2
                steps.append(node(str(i),2 if ok else 1,refs,kind="tool"))
                if ok and set(refs) <= live:
                    live.add(str(i))
            rng.shuffle(steps)
            self.assertEqual(pipeline.run(steps)["kept_ids"],sorted(live))
            dag=pipeline.slice_trajectory(steps)
            self.assertEqual(set(dag["leaves"]),set(dag["nodes"])-{r for s in steps for r in s["refs"]})

    def test_missing_explicit_calibration_fails(self):
        with tempfile.TemporaryDirectory() as td:
            for i in range(8):
                path=Path(td)/str(i)
                self.assertIn("error",pipeline.run_atomic([],str(path)))
                raw=json.dumps({"global":{"recommended_r_lsh":i}}).encode()
                path.write_bytes(raw)
                used=pipeline.run([],str(path))["calibration_used"]
                self.assertEqual((i,sha256(raw).hexdigest()),(used["r_lsh"],used["sha256"]))

    def test_snapshot_lifetime_and_cache_invalidation(self):
        reg=make_registry()
        m=RuleMatcher(reg)
        for i in range(18):
            rule=make_rule(rule_key=make_rule_key(make_scope(carrier=("svc.slot%d"%i,))))
            if i%2: reg.register(rule)
            else: reg.register_many((rule,))
            key,scope=rule.rule_key,rule.scope_schema
            for t in (rule.valid_from,rule.valid_until):
                self.assertIs(m.match(key,scope,as_of=t),match_snapshot(reg.snapshot(),key,scope,as_of=t))
            for t in ("2000-01-01T00:00:00Z","2100-01-01T00:00:00Z"):
                with self.assertRaises(HardRuleError):m.match(key,scope,as_of=t)
            if i%3==0:
                reg.freeze(key,replace(key,claim="opposite"))
                with self.assertRaises(HardRuleError):m.match(key,scope,as_of=rule.valid_from)
            reg.revoke(key)
            with self.assertRaises(HardRuleError):m.match(key,scope,as_of=rule.valid_from)

    def test_unlocked_writes_and_mutable_payload(self):
        with tempfile.TemporaryDirectory() as td:
            store=LockedChainStore(str(Path(td)/"log"))
            for i in range(16):
                obj={"n":[i]}
                with self.assertRaises(HardRuleError):store.append_under_lock(obj)
                rec=store.append(obj)
                obj["n"].append(i)
                self.assertEqual(rec,store.last())

    def test_tail_truncation_and_unterminated_lines(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"log"
            store=LockedChainStore(str(path))
            entries=store.append_many({"n":i} for i in range(16))
            lines=path.read_bytes().splitlines()
            for n in range(len(lines)):
                path.write_bytes(b"\n".join(lines[:n]))
                with self.assertRaises(HardRuleError):store.verify(expected_head=entries[-1].entry_sha256)
                store.append({"n":n})
                self.assertEqual(store.verify(),entries[:n+1])

    def test_invalid_json_and_short_writes(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"log"
            store=LockedChainStore(str(path))
            for invalid in (float("nan"),float("inf"),{3:"a"},object()):
                with self.assertRaises(HardRuleError):store.append_many([{},{"x":invalid}])
                self.assertEqual(store.verify(),())
            for i in range(4):
                with store.writer_lock(), patch("os.write",return_value=0):
                    with self.assertRaises(HardRuleError):store.append_under_lock({"id":i})
                self.assertEqual(store.verify(),())
            for raw in (b'{"seq":1,"seq":2}',b'\xff',b'{"x":Infinity}'):
                path.write_bytes(raw)
                with self.assertRaises(HardRuleError):store.verify()

    def test_manifest_never_passes_empty_malformed_duplicate_or_wrong_lock(self):
        with tempfile.TemporaryDirectory() as td, patch.object(manifest,"ROOT",str(Path(td).resolve())), redirect_stdout(StringIO()):
            root=Path(td)
            file=root/"eval"/"RUN.lock"
            file.parent.mkdir()
            doc=root/"check.txt"
            for i in range(4):
                file.write_bytes(bytes(i))
                for mode in ("444","644","600"):
                    file.chmod(int(mode,8))
                    line=f"{sha256(bytes(i)).hexdigest()}  {mode}  {i}  eval/RUN.lock\n"
                    for bad in ("","x",line*2,line+"bad",line.replace(f"  {i}  ", "  50  "), "# 文件总数：2\n"+line):
                        doc.write_text(bad)
                        self.assertNotEqual(manifest.verify(doc),0)
                    doc.write_text(line)
                    self.assertEqual(manifest.verify(doc)==0,mode=="444")
                file.chmod(0o600)
