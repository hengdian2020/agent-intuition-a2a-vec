"""M2 tests: state<2 hard gate, slicing, truth gate, dead-end collapse, atomization."""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from a2a_vec.m2.pipeline import (
    GateReject,
    check_state,
    collapse,
    effective_dedup_radius,
    load_calibration,
    r_for_domain,
    run,
    run_atomic,
    slice_trajectory,
    truth_gate,
)


def receipt(rc=0):
    return {"run_id": "run_1", "engine_id": "compiler", "engine_sha256": "sha_e",
            "argv_sha256": "argv", "exit_code": rc, "output_sha256": "out",
            "claim_key": "k", "started_at": 1, "finished_at": 2,
            "principal": "runner", "artifact_root_writable_by_agent": False}


def anchor(kind="TOOL_RUN", rc=0):
    return {"kind": kind, "uri": "artifacts/x", "sha256": "sha_a", "receipt": receipt(rc)}


def node(nid, state, refs=None, kind="claim", outcome="ok", anchors=None, text=None):
    return {"id": nid, "kind": kind, "text": text or ("claim " + nid),
            "state_eff": state, "refs": refs or [], "outcome": outcome,
            "anchors": anchors if anchors is not None else [anchor()]}


def internal_anchor():
    a = anchor()
    a["external"] = False
    return a


class TestM2Gate(unittest.TestCase):
    def test_state_lt_2_rejected_even_with_hard_anchor(self):
        with self.assertRaises(GateReject) as cm:
            check_state(node("n1", 1, anchors=[anchor()]))
        self.assertEqual(str(cm.exception), "STATE_LT_2")

    def test_state_2_without_hard_anchor_rejected(self):
        with self.assertRaises(GateReject) as cm:
            check_state(node("n2", 2, anchors=[]))
        self.assertEqual(str(cm.exception), "NO_HARD_ANCHOR")

    def test_model_anchor_never_counts(self):
        with self.assertRaises(GateReject) as cm:
            check_state(node("n3", 2, anchors=[anchor("MODEL", 0)]))
        self.assertEqual(str(cm.exception), "NO_HARD_ANCHOR")

    def test_failed_receipt_rejected(self):
        with self.assertRaises(GateReject) as cm:
            check_state(node("n4", 2, anchors=[anchor("TOOL_RUN", 1)]))
        self.assertEqual(str(cm.exception), "NO_HARD_ANCHOR")


class TestM2Pipeline(unittest.TestCase):
    def trajectory(self):
        return [
            node("n1", 1, text="纯推理：猜测 A 的密度接近 8", anchors=[]),
            node("n2", 2, kind="tool", text="实测：A 的密度为 7.874 g/cm3"),
            node("n3", 2, refs=["n2"], text="结论：A 的密度为 7.874 g/cm3",
                 anchors=[anchor("COMPILER")]),
            node("n4", 2, refs=["n3"], outcome="fail", text="试错分支：假设密度为 9.0"),
            node("n5", 2, refs=["n4"], text="沿错误分支得到的结论"),
            node("n6", 1, refs=["n3"], text="未验证的中间推理", anchors=[]),
        ]

    def test_end_to_end_atoms_and_pruning(self):
        res = run(self.trajectory(), "a2a_vec/calibration/calibration.json", now=1700000000)
        self.assertIn("n1", [x["id"] for x in res["stage1_rejected"]])
        self.assertIn("n4", [x["id"] for x in res["stage3_rejected"]])
        self.assertIn("n4", res["pruned_ids"])
        self.assertIn("n5", res["pruned_ids"])
        self.assertNotIn("n1", res["kept_ids"])
        self.assertNotIn("n6", res["kept_ids"])
        self.assertEqual(res["kept_ids"], ["n2", "n3"])
        # tool node is evidence, not an atom; only the claim becomes an atom
        self.assertEqual(len(res["atoms"]), 1)
        atom = res["atoms"][0]
        self.assertEqual(atom.payload.claim_key, "m2:n3")
        self.assertEqual(atom.vec_header.epi.state_eff, 2)
        self.assertEqual(atom.vec_header.rel.refs, ["n2"])
        self.assertEqual(atom.vec_header.epi.r_lsh, res["calibration_used"]["r_lsh"])
        self.assertEqual(atom.vec_header.act.op_code, "CONSTRAINT")

    def test_no_state1_in_pool_negative(self):
        # only pure-reasoning nodes: gate must leave the pool empty
        steps = [node("x1", 1, anchors=[]), node("x2", 1, refs=["x1"], anchors=[])]
        res = run(steps, "a2a_vec/calibration/calibration.json")
        self.assertEqual(res["atoms"], [])
        self.assertEqual(res["kept_ids"], [])

    def test_dead_end_descendants_pruned(self):
        steps = [node("a", 2), node("b", 2, refs=["a"], outcome="fail"),
                 node("c", 2, refs=["b"])]
        res = run(steps, "a2a_vec/calibration/calibration.json")
        self.assertEqual(res["kept_ids"], ["a"])
        self.assertIn("c", res["pruned_ids"])

    def test_cycle_rejected(self):
        steps = [node("a", 2, refs=["b"]), node("b", 2, refs=["a"])]
        with self.assertRaises(ValueError):
            slice_trajectory(steps)

    def test_deterministic(self):
        r1 = run(self.trajectory(), "a2a_vec/calibration/calibration.json")
        r2 = run(self.trajectory(), "a2a_vec/calibration/calibration.json")
        self.assertEqual([a.id for a in r1["atoms"]], [a.id for a in r2["atoms"]])
        self.assertEqual(r1["kept_ids"], r2["kept_ids"])

    def test_closure_without_external_anchor_rejected(self):
        # Qoder M2-b: every node has a hard anchor, but all are internal to the
        # same DERIVE closure -> self-supporting, must not enter the pool.
        steps = [node("a", 2, anchors=[internal_anchor()]),
                 node("b", 2, refs=["a"], anchors=[internal_anchor()])]
        res = run(steps, "a2a_vec/calibration/calibration.json")
        self.assertEqual(res["kept_ids"], [])
        self.assertEqual(res["atoms"], [])
        reasons = {x["id"]: x["reason"] for x in res["stage3_rejected"]}
        self.assertEqual(reasons.get("a"), "CLOSURE_NO_EXTERNAL_ANCHOR")
        self.assertEqual(reasons.get("b"), "CLOSURE_NO_EXTERNAL_ANCHOR")

    def test_closure_with_external_anchor_accepted(self):
        steps = [node("a", 2, anchors=[anchor()]),
                 node("b", 2, refs=["a"], anchors=[internal_anchor()])]
        res = run(steps, "a2a_vec/calibration/calibration.json")
        self.assertEqual(res["kept_ids"], ["a", "b"])

    def test_profiles_are_single_numeric_source(self):
        calib = load_calibration("a2a_vec/calibration/calibration.json")
        self.assertEqual(r_for_domain(calib, (1, 2), profile="recall"), 16)
        self.assertEqual(r_for_domain(calib, (1, 2), profile="precision"), 10)
        with self.assertRaises(ValueError):
            r_for_domain(calib, (1, 2), profile="no-such-profile")

    def test_precision_profile_changes_atom_radius(self):
        steps = [node("a", 2, anchors=[anchor()])]
        res = run(steps, "a2a_vec/calibration/calibration.json", profile="precision")
        self.assertEqual(res["calibration_used"]["profile"], "precision")
        self.assertEqual(res["calibration_used"]["r_lsh"], 10)
        self.assertEqual(res["atoms"][0].vec_header.epi.r_lsh, 10)
        self.assertEqual(len(res["calibration_used"]["sha256"]), 64)

    def test_dedup_never_wider_than_min(self):
        # 16/10 -> effective 10; the regression Qoder asked for.
        self.assertEqual(effective_dedup_radius(16, 10), 10)
        self.assertEqual(effective_dedup_radius(10, 16), 10)
        self.assertEqual(effective_dedup_radius(12, 12), 12)

    def test_mid_pipeline_failure_writes_no_atoms(self):
        steps = [node("a", 2, refs=["b"]), node("b", 2, refs=["a"])]
        res = run_atomic(steps, "a2a_vec/calibration/calibration.json")
        self.assertEqual(res["atoms"], [])
        self.assertTrue(res["error"].startswith("ValueError"))

    def test_collapse_removes_missing_ref(self):
        steps = [node("a", 2), node("b", 1, refs=["a"])]
        dag = slice_trajectory(steps)
        accepted, _ = truth_gate(dag)
        kept, pruned = collapse(dag, accepted)
        self.assertEqual(sorted(kept), ["a"])
        self.assertEqual(pruned, ["b"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
