"""M1b tests: E6/E6-a CONTRADICT + Q-B, E7 cascade, E8/E8-a arbitration, ledger.

Python 3.9.6, pure stdlib (unittest).
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from a2a_vec.anchors import AnchorVerifier, DEFAULT_ANCHOR_ENGINES
from a2a_vec.arbitration import (
    OUTCOME_TIE_DUAL_DOWNGRADE,
    OUTCOME_WINNER,
    ArbitrationManager,
    SLA_SECONDS,
)
from a2a_vec.cascade import MAX_DERIVE_DEPTH, CascadeEngine
from a2a_vec.contradict import (
    ALPHA,
    ContradictEngine,
    FORMULA_VERSION,
    R_LSH_FLOOR,
    THETA_STRONG,
    THETA_WEAK,
    W_STATE,
)
from a2a_vec.epistemic import effective_conf, is_dead
from a2a_vec.ledger import DecisionLedger
from a2a_vec.router import A2AVecRouter
from a2a_vec.schema import (
    A2AVecPacket,
    ActHeader,
    Anchor,
    EpiHeader,
    Payload,
    Receipt,
    RelHeader,
    SemHeader,
    VecHeader,
)
from a2a_vec.simhash import compute_simhash
from a2a_vec.store import EventStore


def make_valid_receipt(
    claim_key: str,
    output_sha256: str,
    finished_at: int,
    principal: str = "runner_A",
    engine_id: str = "check_claim_v1",
    writable: bool = False,
) -> Receipt:
    return Receipt(
        run_id="run_%s" % output_sha256,
        engine_id=engine_id,
        engine_sha256=DEFAULT_ANCHOR_ENGINES.get(engine_id, "unregistered_sha"),
        argv_sha256="argv_sha",
        exit_code=0,
        output_sha256=output_sha256,
        claim_key=claim_key,
        started_at=finished_at - 5,
        finished_at=finished_at,
        principal=principal,
        artifact_root_writable_by_agent=writable,
    )


def make_packet(
    pkt_id: str,
    src: str,
    assertion: str,
    now: int,
    conf: float = 0.95,
    claim_key: str = "recon:1001",
    polarity: str = "POS",
    op: str = "ASSERT",
    op_code: str = "CONSTRAINT",
    anchors=None,
    refs=None,
    target_id=None,
    ttl: int = 86400,
    half_life: int = 21600,
    max_lifetime: int = 604800,
    last_verified_at=None,
    lsh=None,
) -> A2AVecPacket:
    vh = VecHeader(
        sem=SemHeader(domain=(12, 405), lsh=lsh or compute_simhash(assertion)),
        epi=EpiHeader(
            conf=conf,
            ttl=ttl,
            half_life=half_life,
            max_lifetime=max_lifetime,
            r_lsh=10,
            state_eff=1,
        ),
        rel=RelHeader(op=op, refs=list(refs or []), target_id=target_id),
        act=ActHeader(op_code=op_code, prio=8),
    )
    return A2AVecPacket(
        id=pkt_id,
        src=src,
        vec_header=vh,
        payload=Payload(assertion=assertion, claim_key=claim_key, polarity=polarity),
        ts=now,
        created_at=now,
        last_verified_at=now if last_verified_at is None else last_verified_at,
        anchors=list(anchors or []),
    )


def anchored_packet(
    pkt_id: str,
    src: str,
    now: int,
    claim_key: str = "recon:1001",
    conf: float = 0.95,
    principal: str = "runner_A",
    sha: str = "sha_ok",
    assertion: str = "同一断言",
    polarity: str = "POS",
    op: str = "ASSERT",
    refs=None,
    target_id=None,
    lsh=None,
    last_verified_at=None,
    finished_at=None,
    durable=False,
) -> A2AVecPacket:
    rec = make_valid_receipt(
        claim_key, sha, now if finished_at is None else finished_at, principal=principal
    )
    return make_packet(
        pkt_id,
        src,
        assertion,
        now,
        conf=conf,
        claim_key=claim_key,
        polarity=polarity,
        op=op,
        refs=refs,
        target_id=target_id,
        anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/%s.json" % sha, sha256=sha, receipt=rec)],
        lsh=lsh,
        last_verified_at=last_verified_at,
        half_life=259200 if durable else 21600,
        ttl=2592000 if durable else 86400,
        max_lifetime=5184000 if durable else 604800,
    )


class BaseM1b(unittest.TestCase):
    def make_env(self, **kwargs):
        self.store = EventStore()
        self.verifier = AnchorVerifier()
        self.ledger = kwargs.pop("ledger", None) or DecisionLedger()
        self.cascade = CascadeEngine(self.store, self.verifier, ledger=self.ledger)
        self.contra = ContradictEngine(self.store, ledger=self.ledger, cascade=self.cascade)
        self.router = A2AVecRouter(
            self.store, self.verifier, ledger=self.ledger,
            cascade=self.cascade, contradict=self.contra,
        )
        self.arb = self.router.arbitration
        return self.router


class TestContradictE6(BaseM1b):
    def test_dead_refuter_rejected_before_any_mutation(self) -> None:
        now = 10 ** 6
        self.make_env()
        target = anchored_packet("t1", "src_t", now, conf=0.9)
        self.router.ingest(target, now)
        before = target.vec_header.epi.conf

        dead_refuter = anchored_packet(
            "r_dead", "src_r", now, conf=0.95, sha="sha_dead",
            last_verified_at=now - 400000, finished_at=now - 400000,
            op="CONTRADICT", target_id="t1",
        )
        dead_refuter.vec_header.epi.ttl = 500000
        dead_refuter.vec_header.epi.max_lifetime = 900000
        self.assertTrue(is_dead(dead_refuter, now))

        res = self.router.ingest(dead_refuter, now)
        self.assertEqual(res["status"], "REJECT_EXPIRED")
        self.assertEqual(target.vec_header.epi.conf, before)
        self.assertNotIn("r_dead", self.store.packets)
        entry = self.ledger.last("E6_CONTRADICT")
        self.assertEqual(entry["payload"]["reason"], "REFUTER_DEAD")

    def test_dead_target_never_suspended(self) -> None:
        now = 900000
        self.make_env()
        corpse = make_packet(
            "t_corpse", "src_t", "旧结论", now,
            conf=0.95, half_life=21600, ttl=500000, max_lifetime=900000,
        )
        corpse.last_verified_at = now - 400000
        corpse.vec_header.epi.state_eff = 2
        self.store.packets[corpse.id] = corpse
        self.assertTrue(is_dead(corpse, now))

        refuter = anchored_packet("r1", "src_r", now, conf=0.95, sha="sha_r1",
                             op="CONTRADICT", target_id="t_corpse")
        res = self.router.ingest(refuter, now)
        self.assertEqual(res["status"], "EXPIRED_ENCOUNTERED")
        self.assertEqual(corpse.status, "ACTIVE")  # 尸体绝不进 SUSPENDED
        self.assertEqual(corpse.vec_header.epi.conf, 0.95)

    def test_unanchored_refuter_only_suspends(self) -> None:
        now = 800000
        self.make_env()
        target = anchored_packet("t1", "src_t", now, conf=0.9)
        self.router.ingest(target, now)

        weak = make_packet("r_weak", "src_r", "低级反驳", now, conf=0.85, claim_key="recon:1001",
                           polarity="NEG", op="CONTRADICT", target_id="t1")
        res = self.router.ingest(weak, now)
        self.assertEqual(res["status"], "SUSPENDED")
        self.assertIn("CONTRADICT_UNANCHORED", res["flags"])
        self.assertEqual(weak.status, "SUSPENDED")
        self.assertEqual(target.vec_header.epi.conf, 0.9)
        self.assertEqual(self.contra.pending_reverify[-1]["packet_id"], "r_weak")

    def test_qb_formula_alpha_half_on_base_no_floor(self) -> None:
        now = 700000
        self.make_env()
        target = anchored_packet("t1", "src_t", now, conf=0.9)
        self.router.ingest(target, now)
        self.assertEqual(target.vec_header.epi.state_eff, 2)
        lv_before = target.last_verified_at

        r1 = anchored_packet("r1", "src_r1", now, conf=0.95, principal="p1", sha="sha_r1",
                             polarity="NEG", op="CONTRADICT", target_id="t1")
        res1 = self.router.ingest(r1, now)
        self.assertEqual(res1["status"], "CONTRADICT_DOWNGRADED")

        expected_1 = 0.9 * (1.0 - ALPHA * W_STATE[2] * 0.95 * 1)
        self.assertAlmostEqual(target.vec_header.epi.conf, expected_1, places=12)
        self.assertEqual(target.last_verified_at, lv_before)  # 作用 base，不动时钟

        r2 = anchored_packet("r2", "src_r2", now, conf=0.95, principal="p2", sha="sha_r2",
                             polarity="NEG", op="CONTRADICT", target_id="t1")
        res2 = self.router.ingest(r2, now)
        self.assertEqual(res2["status"], "CONTRADICT_DOWNGRADED")

        expected_2 = expected_1 * (1.0 - ALPHA * W_STATE[2] * 0.95 * 1)
        self.assertAlmostEqual(target.vec_header.epi.conf, expected_2, places=12)
        self.assertLess(expected_2, 0.30)  # 无地板，第二次直接跌破代谢线
        self.assertTrue(is_dead(target, now))
        self.assertIn("TARGET_METABOLIZED", res2["events"])

        entry = self.ledger.last("E6_CONTRADICT")
        for key in ("alpha", "w_state", "conf_eff_c", "ind", "factor",
                    "conf_base_before", "conf_base_after", "formula_version"):
            self.assertIn(key, entry["payload"])
        self.assertEqual(entry["payload"]["formula_version"], FORMULA_VERSION)

    def test_qb_idempotent_replay(self) -> None:
        now = 600000
        self.make_env()
        target = anchored_packet("t1", "src_t", now, conf=0.9)
        self.router.ingest(target, now)

        r1 = anchored_packet("r1", "src_r1", now, conf=0.95, principal="p1", sha="sha_r1",
                             polarity="NEG", op="CONTRADICT", target_id="t1")
        self.router.ingest(r1, now)
        after_first = target.vec_header.epi.conf
        r_after_first = target.vec_header.epi.r_lsh

        for _ in range(5):
            replay = anchored_packet("r1", "src_r1", now, conf=0.95, principal="p1",
                                     sha="sha_r1", polarity="NEG", op="CONTRADICT",
                                     target_id="t1")
            res = self.router.ingest(replay, now)
            self.assertIn(res["status"], ("IDEMPOTENT_OK", "TARGET_IN_ARBITRATION"))
        self.assertEqual(target.vec_header.epi.conf, after_first)
        self.assertEqual(target.vec_header.epi.r_lsh, r_after_first)
        self.assertTrue(self.ledger.last("E6_CONTRADICT")["payload"]["idempotent_replay"])

    def test_r_lsh_tighten_and_floor(self) -> None:
        now = 500000
        self.make_env()
        target = anchored_packet("t1", "src_t", now, conf=0.95)
        self.router.ingest(target, now)
        self.assertEqual(target.vec_header.epi.r_lsh, 10)

        for i in range(1, 6):
            refuter = anchored_packet(
                "r%d" % i, "src_r%d" % i, now, conf=0.31,
                principal="p%d" % i, sha="sha_r%d" % i, polarity="NEG",
                op="CONTRADICT", target_id="t1",
            )
            res = self.router.ingest(refuter, now)
            self.assertEqual(res["status"], "CONTRADICT_DOWNGRADED")
            expected_r = max(R_LSH_FLOOR, 10 - 2 * i)
            self.assertEqual(target.vec_header.epi.r_lsh, expected_r)

        self.assertEqual(target.vec_header.epi.r_lsh, R_LSH_FLOOR)

    def test_theta_weak_winner_suspends_both(self) -> None:
        now = 400000
        self.make_env()
        loser = make_packet(
            "t_low", "src_t", "弱实测结论", now, conf=0.85, claim_key="recon:77",
            polarity="POS",
        )  # state 1, conf 0.85
        self.router.ingest(loser, now)
        self.assertEqual(loser.vec_header.epi.state_eff, 1)
        self.assertGreaterEqual(effective_conf(loser.vec_header.epi.conf, now,
                                               loser.last_verified_at, 21600), THETA_STRONG)

        refuter = anchored_packet(
            "r_weak_win", "src_r", now, conf=0.40, claim_key="recon:77",
            sha="sha_rw", polarity="NEG", op="CONTRADICT", target_id="t_low",
        )
        res = self.router.ingest(refuter, now)
        self.assertEqual(res["status"], "THETA_SUSPENDED")
        self.assertLess(effective_conf(0.40, now, now, 21600), THETA_WEAK)
        self.assertEqual(refuter.status, "SUSPENDED")
        self.assertEqual(loser.status, "SUSPENDED")
        self.assertEqual(loser.vec_header.epi.conf, 0.85)  # 不执行 Q-B

    def test_conflict_freezes_via_arbitration_case(self) -> None:
        now = 300000
        self.make_env()
        pa = anchored_packet("a", "src_a", now, claim_key="recon:9", sha="sha_a",
                             principal="p_a", polarity="POS",
                             assertion="科目9必须净额汇总", durable=True)
        self.router.ingest(pa, now)
        pb = anchored_packet("b", "src_b", now, claim_key="recon:9", sha="sha_b",
                             principal="p_b", polarity="NEG",
                             assertion="科目9必须净额汇总")
        res = self.router.ingest(pb, now)
        self.assertEqual(res["status"], "FROZEN_FOR_ARBITRATION")
        self.assertIn("case_id", res)
        self.assertEqual(len(self.arb.open_cases()), 1)
        self.assertEqual(pa.status, "FROZEN")
        self.assertEqual(pb.status, "FROZEN")


class TestCascadeE7(BaseM1b):
    def _chain(self, length: int, now: int, conf: float = 0.95):
        self.make_env()
        nodes = []
        prev = None
        for i in range(length):
            refs = [prev.id] if prev is not None else []
            pkt = anchored_packet(
                "n%d" % i, "src_%d" % i, now, conf=conf, claim_key="recon:chain%d" % i,
                sha="sha_%d" % i, op="DERIVE" if prev is not None else "ASSERT",
                refs=refs,
            )
            res = self.router.ingest(pkt, now)
            self.assertEqual(res["status"], "INGESTED_OK")
            self.assertEqual(pkt.vec_header.epi.state_eff, 2)
            nodes.append(pkt)
            prev = pkt
        return nodes

    def test_cascade_depth_3_downgrades_whole_chain(self) -> None:
        now = 200000
        nodes = self._chain(4, now)
        refuter = anchored_packet("r", "src_r", now, conf=0.95, principal="p_r",
                                  sha="sha_r", polarity="NEG", op="CONTRADICT",
                                  target_id="n0")
        res = self.router.ingest(refuter, now)
        self.assertEqual(res["status"], "CONTRADICT_DOWNGRADED")

        affected = {a["packet_id"]: a for a in res["cascade"]["affected"]}
        self.assertEqual(set(affected), {"n1", "n2", "n3"})
        self.assertEqual(affected["n3"]["depth"], 3)
        for node in nodes[1:]:
            self.assertLess(node.vec_header.epi.conf, 0.95)
        # 递减单调：越下游不高于上游
        for a, b in zip(nodes[1:], nodes[2:]):
            self.assertLessEqual(b.vec_header.epi.conf, a.vec_header.epi.conf)

        batch_ids = set(e["detail"]["batch_id"] for e in res["cascade"]["events"]
                        if e["event"].startswith("CASCADE"))
        self.assertEqual(len(batch_ids), 1)

    def test_cascade_depth_limit_8(self) -> None:
        now = 150000
        nodes = self._chain(MAX_DERIVE_DEPTH + 2, now)
        refuter = anchored_packet("r", "src_r", now, conf=0.95, principal="p_r",
                                  sha="sha_r", polarity="NEG", op="CONTRADICT",
                                  target_id="n0")
        res = self.router.ingest(refuter, now)
        cascade = res["cascade"]
        depths = [a["depth"] for a in cascade["affected"]]
        self.assertTrue(depths)
        self.assertLessEqual(max(depths), MAX_DERIVE_DEPTH)
        self.assertIn("n%d" % (MAX_DERIVE_DEPTH + 1), cascade["depth_limited"])
        self.assertEqual(nodes[MAX_DERIVE_DEPTH + 1].vec_header.epi.conf, 0.95)

    def test_cascade_cycle_terminates(self) -> None:
        now = 100000
        nodes = self._chain(2, now)
        # 人为造环：n0 DERIVE refs=[n1]
        nodes[0].vec_header.rel.op = "DERIVE"
        nodes[0].vec_header.rel.refs = ["n1"]
        res = self.cascade.cascade(["n0"], now, reason="CYCLE_TEST")
        self.assertIn("n0", res["cycles"])
        self.assertTrue(any(e["event"] == "CASCADE_CYCLE_REJECTED" for e in res["events"]))

    def test_cascade_expired_upstream_invalidates_downstream(self) -> None:
        now = 90000
        nodes = self._chain(3, now)
        nodes[0].last_verified_at = now - 400000
        nodes[0].vec_header.epi.ttl = 500000
        nodes[0].vec_header.epi.max_lifetime = 900000
        self.assertTrue(is_dead(nodes[0], now))

        res = self.cascade.cascade(["n0"], now, reason="UPSTREAM_EXPIRED")
        self.assertEqual(nodes[1].vec_header.epi.state_eff, 0)
        self.assertLessEqual(nodes[1].vec_header.epi.conf, 0.85)
        self.assertTrue(any(e["event"] == "CASCADE_INVALIDATED" for e in res["events"]))

    def test_cascade_never_upgrades_and_is_idempotent(self) -> None:
        now = 80000
        self.make_env()
        up = anchored_packet("up", "src_u", now, conf=0.95, sha="sha_u", claim_key="recon:u")
        self.router.ingest(up, now)
        low = make_packet("low", "src_l", "无锚推理", now, conf=0.80, claim_key="recon:l",
                          op="DERIVE", refs=["up"])
        self.router.ingest(low, now)
        self.assertEqual(low.vec_header.epi.state_eff, 1)

        res1 = self.cascade.cascade(["up"], now, reason="NOOP")
        self.assertEqual(low.vec_header.epi.state_eff, 1)  # 不上调
        self.assertEqual(res1["affected"], [])

        up.vec_header.epi.state_eff = 0
        res2 = self.cascade.cascade(["up"], now, reason="DOWNGRADE")
        self.assertEqual(low.vec_header.epi.state_eff, 0)
        res3 = self.cascade.cascade(["up"], now, reason="DOWNGRADE")
        self.assertEqual(res3["affected"], [])  # 幂等


class TestArbitrationE8(BaseM1b):
    def _open_case(self, now: int, party_b_anchors: int = 1):
        self.make_env()
        pa = anchored_packet("a", "src_a", now, claim_key="recon:9", sha="sha_a",
                             principal="p_a", polarity="POS",
                             assertion="科目9必须净额汇总", durable=True)
        self.router.ingest(pa, now)
        assertion = "科目9必须净额汇总"
        pb = make_packet("b", "src_b", assertion, now, claim_key="recon:9",
                         polarity="NEG", half_life=259200, ttl=2592000,
                         max_lifetime=5184000)
        rec1 = make_valid_receipt("recon:9", "sha_b1", now, principal="p_b")
        anchors = [Anchor(kind="TOOL_RUN", uri="artifacts/b1.json", sha256="sha_b1",
                          receipt=rec1)]
        if party_b_anchors >= 2:
            rec2 = make_valid_receipt("recon:9", "sha_b2", now, principal="p_b2")
            anchors.append(Anchor(kind="TOOL_RUN", uri="artifacts/b2.json", sha256="sha_b2",
                                  receipt=rec2))
        pb.anchors = anchors
        res = self.router.ingest(pb, now)
        self.assertEqual(res["status"], "FROZEN_FOR_ARBITRATION")
        return pa, pb, res["case_id"]

    def test_sla_not_due_before_72h(self) -> None:
        now = 100000
        _pa, _pb, case_id = self._open_case(now)
        self.assertEqual(self.arb.sweep(now + SLA_SECONDS - 1), [])
        res = self.arb.resolve(case_id, now + 10)
        self.assertEqual(res["outcome"], "NOT_DUE")
        self.assertEqual(self.arb.cases[case_id].status, "OPEN")

    def test_sla_tie_dual_downgrade_and_oscillation_block(self) -> None:
        now = 100000
        pa, pb, case_id = self._open_case(now)
        results = self.arb.sweep(now + SLA_SECONDS)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["outcome"], OUTCOME_TIE_DUAL_DOWNGRADE)

        for pkt in (pa, pb):
            self.assertEqual(pkt.vec_header.epi.state_eff, 1)
            self.assertLessEqual(pkt.vec_header.epi.conf, 0.85)
            self.assertEqual(pkt.status, "ACTIVE")  # 解冻

        # 无新独立锚点不得重新升级
        replay = anchored_packet("a_re", "src_a", now + SLA_SECONDS + 10, claim_key="recon:9",
                                 sha="sha_a", principal="p_a", polarity="POS",
                                 assertion="科目9必须净额汇总", durable=True)
        res = self.router.ingest(replay, now + SLA_SECONDS + 10)
        self.assertIn("DISPUTED_BINDING_IGNORED", res["flags"])
        self.assertEqual(replay.vec_header.epi.state_eff, 1)

        # 解冻后可被查询命中
        hits = self.router.query((12, 405), compute_simhash("科目9必须净额汇总"),
                                 now + SLA_SECONDS + 10)
        self.assertIn("a", [h.id for h in hits])

    def test_fresh_independent_anchor_can_reupgrade(self) -> None:
        now = 100000
        _pa, _pb, _case_id = self._open_case(now)
        self.arb.sweep(now + SLA_SECONDS)

        fresh = anchored_packet("a_fresh", "src_a", now + SLA_SECONDS + 5, claim_key="recon:9",
                                sha="sha_fresh", principal="p_a", polarity="POS",
                                assertion="科目9必须净额汇总", durable=True)
        res = self.router.ingest(fresh, now + SLA_SECONDS + 5)
        self.assertEqual(fresh.vec_header.epi.state_eff, 2)  # 新独立锚点可重入
        self.assertNotIn("DISPUTED_BINDING_IGNORED", res["flags"])

    def test_anchor_count_breaks_tie(self) -> None:
        now = 100000
        _pa, pb, case_id = self._open_case(now, party_b_anchors=2)
        res = self.arb.resolve(case_id, now + SLA_SECONDS)
        self.assertEqual(res["outcome"], OUTCOME_WINNER)
        self.assertEqual(res["winner"], "b")
        self.assertEqual(pb.status, "ACTIVE")
        self.assertEqual(self.store.packets["a"].status, "COLD")
        self.assertEqual(self.store.packets["a"].vec_header.epi.state_eff, 1)

    def test_high_authority_auto_resolve(self) -> None:
        now = 100000
        self.make_env()
        strong = anchored_packet("s", "src_s", now, claim_key="recon:5", sha="sha_s",
                                 principal="p_s", polarity="POS",
                                 assertion="科目5必须总额汇总")
        self.router.ingest(strong, now)
        weak = make_packet("w", "src_w", "科目5必须总额汇总", now, claim_key="recon:5",
                           polarity="NEG")
        res = self.router.ingest(weak, now)
        self.assertEqual(res["status"], "FROZEN_FOR_ARBITRATION")
        auto = self.arb.try_auto_resolve(res["case_id"], now + 1)
        self.assertEqual(auto["outcome"], OUTCOME_WINNER)
        self.assertEqual(auto["winner"], "s")
        self.assertTrue(auto["mode"], "AUTO_HIGH_AUTHORITY")

    def test_per_source_freeze_rate_limit(self) -> None:
        now = 100000
        self.make_env()
        arb = ArbitrationManager(self.store, self.verifier, ledger=self.ledger,
                                 freeze_limit=2, freeze_window=3600)
        self.store.packets["x1"] = make_packet("x1", "spam", "甲", now)
        self.store.packets["x2"] = make_packet("x2", "spam", "乙", now)

        first = arb.request_freeze("spam", ["x1", "x2"], now)
        self.assertTrue(first["allowed"])
        self.assertEqual(self.store.packets["x1"].status, "FROZEN")

        self.store.packets["x3"] = make_packet("x3", "spam", "丙", now)
        self.store.packets["x4"] = make_packet("x4", "victim", "丁", now)
        second = arb.request_freeze("spam", ["x3", "x4"], now + 1)
        self.assertTrue(second["allowed"])

        self.store.packets["x5"] = make_packet("x5", "spam", "戊", now)
        self.store.packets["x6"] = make_packet("x6", "victim2", "己", now)
        third = arb.request_freeze("spam", ["x5", "x6"], now + 2)
        self.assertFalse(third["allowed"])
        self.assertEqual(self.store.packets["x6"].status, "ACTIVE")  # 受害者不被贴身冻结
        self.assertTrue(any(e["event"] == "FREEZE_RATE_LIMITED" for e in self.store.events))

        # 窗口滑过后恢复
        later = arb.request_freeze("spam", ["x5", "x6"], now + 3601)
        self.assertTrue(later["allowed"])

    def test_router_rate_limited_keeps_packet_alive(self) -> None:
        now = 100000
        self.make_env()
        self.arb.freeze_limit = 1
        # 先耗尽 src_d 的冻结配额
        self.store.packets["ghost1"] = make_packet("ghost1", "ghost", "占位一", now)
        self.store.packets["ghost2"] = make_packet("ghost2", "ghost", "占位二", now)
        self.assertTrue(self.arb.request_freeze("src_d", ["ghost1", "ghost2"], now)["allowed"])

        pa = anchored_packet("a", "src_a", now, claim_key="recon:9", sha="sha_a",
                             principal="p_a", polarity="POS",
                             assertion="科目9必须净额汇总", durable=True)
        self.router.ingest(pa, now)
        pb = anchored_packet("b", "src_d", now, claim_key="recon:9", sha="sha_b",
                             principal="p_b", polarity="NEG",
                             assertion="科目9必须净额汇总")
        res = self.router.ingest(pb, now)
        self.assertEqual(res["status"], "INGESTED_OK_RATE_LIMITED")
        self.assertIn("FREEZE_RATE_LIMITED", res["flags"])
        self.assertEqual(pb.status, "ACTIVE")   # 被限速方不得贴身冻结
        self.assertEqual(pa.status, "ACTIVE")   # 受害者同样不被冻结

    def test_resolution_idempotent(self) -> None:
        now = 100000
        _pa, _pb, case_id = self._open_case(now)
        first = self.arb.resolve(case_id, now + SLA_SECONDS)
        second = self.arb.resolve(case_id, now + SLA_SECONDS + 1)
        self.assertEqual(first["outcome"], OUTCOME_TIE_DUAL_DOWNGRADE)
        self.assertEqual(second["outcome"], "ALREADY_RESOLVED")


class TestLedgerIntegrity(BaseM1b):
    def test_chain_verifies_and_detects_tampering(self) -> None:
        now = 100000
        nodes = None
        self.make_env()
        target = anchored_packet("t", "src_t", now, conf=0.9)
        self.router.ingest(target, now)
        refuter = anchored_packet("r", "src_r", now, conf=0.95, principal="p_r",
                                  sha="sha_r", polarity="NEG", op="CONTRADICT",
                                  target_id="t")
        self.router.ingest(refuter, now)

        self.assertTrue(self.ledger.verify())
        self.assertGreaterEqual(len(self.ledger.entries), 1)
        self.assertEqual(self.ledger.entries[0]["kind"], "E6_CONTRADICT")
        seqs = [e["seq"] for e in self.ledger.entries]
        self.assertEqual(seqs, sorted(seqs))

        self.ledger.entries[0]["payload"]["decision"] = "TAMPERED"
        self.assertFalse(self.ledger.verify())

    def test_ledger_jsonl_append(self) -> None:
        import tempfile

        tmpdir = tempfile.mkdtemp()
        path = os.path.join(tmpdir, "ledger.jsonl")
        ledger = DecisionLedger(jsonl_path=path)
        ledger.append("E6_CONTRADICT", {"decision": "X"}, 1)
        ledger.append("E7_CASCADE", {"batch_id": "b1"}, 2)
        self.assertTrue(os.path.exists(path))
        with open(path, "r", encoding="utf-8") as fh:
            self.assertEqual(len(fh.readlines()), 2)
        self.assertTrue(ledger.verify())


if __name__ == "__main__":
    unittest.main(verbosity=2)