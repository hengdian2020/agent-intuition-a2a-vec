"""M1a Unit Tests + 4 Mandatory Negative Gate Tests (G1-G4) - Python 3.9.6 pure stdlib."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from a2a_vec.anchors import AnchorVerifier, DEFAULT_ANCHOR_ENGINES
from a2a_vec.epistemic import effective_conf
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
from a2a_vec.simhash import compute_simhash, hamming_distance
from a2a_vec.store import EventStore, IntuitionGate


def make_valid_receipt(
    claim_key: str,
    output_sha256: str,
    finished_at: int,
    principal: str = "runner_A",
    engine_id: str = "check_claim_v1",
    writable: bool = False,
) -> Receipt:
    return Receipt(
        run_id="run_001",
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
    ttl: int = 86400,
    half_life: int = 21600,
    max_lifetime: int = 604800,
    state_claimed=None,
    target_id=None,
) -> A2AVecPacket:
    lsh = compute_simhash(assertion)
    vh = VecHeader(
        sem=SemHeader(domain=(12, 405), lsh=lsh),
        epi=EpiHeader(
            conf=conf,
            ttl=ttl,
            half_life=half_life,
            max_lifetime=max_lifetime,
            r_lsh=10,
            state_eff=1,
            state_claimed=state_claimed,
        ),
        rel=RelHeader(op=op, refs=[], target_id=target_id),
        act=ActHeader(op_code=op_code, prio=8),
    )
    pl = Payload(assertion=assertion, claim_key=claim_key, polarity=polarity)
    return A2AVecPacket(
        id=pkt_id,
        src=src,
        vec_header=vh,
        payload=pl,
        ts=now,
        created_at=now,
        last_verified_at=now,
        anchors=anchors or [],
    )


class TestA2AVecM1a(unittest.TestCase):
    def test_e3a_reachability_invariant(self) -> None:
        with self.assertRaises(ValueError):
            EpiHeader(conf=0.9, ttl=1000, half_life=600, max_lifetime=5000)

    def test_e4a_constraint_requires_claim_key(self) -> None:
        vh = VecHeader(
            sem=SemHeader(domain=(1, 1), lsh=compute_simhash("rule")),
            epi=EpiHeader(conf=0.8),
            rel=RelHeader(op="ASSERT"),
            act=ActHeader(op_code="CONSTRAINT"),
        )
        with self.assertRaises(ValueError):
            A2AVecPacket(
                id="p_bad",
                src="agent",
                vec_header=vh,
                payload=Payload(assertion="must have key", claim_key=None),
                ts=1000,
                created_at=1000,
                last_verified_at=1000,
            )

    def test_e1a_model_anchor_stays_state1(self) -> None:
        now = 10000
        store = EventStore()
        router = A2AVecRouter(store, AnchorVerifier())
        pkt = make_packet(
            "p_model",
            "agent_a",
            "月报勾稽需先去重",
            now,
            conf=0.99,
            state_claimed=3,
            anchors=[Anchor(kind="MODEL", uri="model://scnet", sha256="m1")],
        )
        res = router.ingest(pkt, now)
        self.assertEqual(res["status"], "INGESTED_OK")
        self.assertIn("STATE3_UNAVAILABLE", res["flags"])
        self.assertIn("INFERENCE_ONLY", res["flags"])
        self.assertEqual(pkt.vec_header.epi.state_eff, 1)
        self.assertLessEqual(pkt.vec_header.epi.conf, 0.85)

    def test_g1_zombie_suppression_blocked(self) -> None:
        """G1: state=3/conf_eff=0.05 corpse in store vs state=2/conf_eff=0.95 inbound."""
        t0 = 100000
        now = t0 + 100000  # ~4.6 half-lives later -> conf_eff ~ 0.04
        store = EventStore()
        verifier = AnchorVerifier()
        router = A2AVecRouter(store, verifier)

        # Seed corpse directly into store (bypassing inbound expiry)
        corpse = make_packet(
            "pkt_zombie",
            "legacy_agent",
            "旧规则：忽略手续费差异",
            t0,
            conf=0.95,
            claim_key="recon:fee",
            polarity="NEG",
            ttl=500000,
            half_life=21600,
            max_lifetime=600000,
        )
        corpse.vec_header.epi.state_eff = 3
        corpse.last_verified_at = t0
        store.packets[corpse.id] = corpse
        self.assertLess(effective_conf(0.95, now, t0, 21600), 0.30)

        rec = make_valid_receipt("recon:fee", "sha_fee_ok", now)
        fresh = make_packet(
            "pkt_fresh",
            "agent_b",
            "旧规则：忽略手续费差异",
            now,
            conf=0.95,
            claim_key="recon:fee",
            polarity="POS",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/fee.json", sha256="sha_fee_ok", receipt=rec)],
        )
        res = router.ingest(fresh, now)
        self.assertEqual(res["status"], "INGESTED_OK")
        self.assertIn("EXPIRED_ENCOUNTERED:pkt_zombie", res["events"])
        self.assertEqual(fresh.status, "ACTIVE")
        self.assertEqual(fresh.vec_header.epi.state_eff, 2)

    def test_g2_fake_anchor_transplant_rejected(self) -> None:
        """G2: Valid artifact receipt transplanted to a different claim_key -> REJECT_INVALID_ANCHOR."""
        now = 200000
        store = EventStore()
        router = A2AVecRouter(store, AnchorVerifier())

        # Receipt was genuinely generated for recon:1001, NOT recon:9999
        rec = make_valid_receipt("recon:1001", "sha_real_out", now)
        transplanted = make_packet(
            "pkt_transplant",
            "agent_x",
            "伪造移植结论",
            now,
            conf=0.95,
            claim_key="recon:9999",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/real.json", sha256="sha_real_out", receipt=rec)],
        )
        res = router.ingest(transplanted, now)
        self.assertEqual(res["status"], "REJECT_INVALID_ANCHOR")
        self.assertNotIn("pkt_transplant", store.packets)

    def test_g3_arbitration_oscillation_blocked(self) -> None:
        """G3: After timeout dual downgrade, re-entry with same (anchor_sha256, claim_key) is DISPUTED."""
        now = 300000
        store = EventStore()
        verifier = AnchorVerifier()
        router = A2AVecRouter(store, verifier)

        rec_a = make_valid_receipt("recon:2001", "sha_a", now, principal="p_a")
        pkt_a = make_packet(
            "pkt_a",
            "src_a",
            "科目2001必须净额汇总",
            now,
            conf=0.95,
            claim_key="recon:2001",
            polarity="POS",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/a.json", sha256="sha_a", receipt=rec_a)],
        )
        self.assertEqual(router.ingest(pkt_a, now)["status"], "INGESTED_OK")

        rec_b = make_valid_receipt("recon:2001", "sha_b", now, principal="p_b")
        pkt_b = make_packet(
            "pkt_b",
            "src_b",
            "科目2001必须净额汇总",
            now,
            conf=0.95,
            claim_key="recon:2001",
            polarity="NEG",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/b.json", sha256="sha_b", receipt=rec_b)],
        )
        self.assertEqual(router.ingest(pkt_b, now)["status"], "FROZEN_FOR_ARBITRATION")

        arb = router.resolve_arbitration_timeout_tie("pkt_a", "pkt_b", now + 10)
        self.assertEqual(arb["outcome"], "TIE_DUAL_DOWNGRADE")
        self.assertEqual(pkt_a.vec_header.epi.state_eff, 1)
        self.assertLessEqual(pkt_a.vec_header.epi.conf, 0.85)

        # Re-entry attempt with the same disputed anchor sha_a
        pkt_re = make_packet(
            "pkt_a_reentry",
            "src_a",
            "科目2001必须净额汇总",
            now + 20,
            conf=0.95,
            claim_key="recon:2001",
            polarity="POS",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/a.json", sha256="sha_a", receipt=rec_a)],
        )
        res_re = router.ingest(pkt_re, now + 20)
        self.assertIn("DISPUTED_BINDING_IGNORED", res_re["flags"])
        self.assertEqual(pkt_re.vec_header.epi.state_eff, 1)
        self.assertLessEqual(pkt_re.vec_header.epi.conf, 0.85)

    def test_g4_self_refresh_and_agent_self_authored_report(self) -> None:
        """G4: Same-src replay N times cannot reset last_verified_at; agent write_file downgrades to state 1."""
        t0 = 400000
        store = EventStore()
        verifier = AnchorVerifier()
        router = A2AVecRouter(store, verifier)

        rec = make_valid_receipt("recon:3001", "sha_3001", t0)
        base = make_packet(
            "pkt_base",
            "src_loop",
            "汇率折算后先四舍五入再加总",
            t0,
            conf=0.90,
            claim_key="recon:3001",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/3001.json", sha256="sha_3001", receipt=rec)],
        )
        self.assertEqual(router.ingest(base, t0)["status"], "INGESTED_OK")

        # Replay 10 times from same src
        for i in range(1, 11):
            t_rep = t0 + i * 100
            rep = make_packet(
                f"pkt_rep_{i}",
                "src_loop",
                "汇率折算后先四舍五入再加总",
                t_rep,
                conf=0.95,
                claim_key="recon:3001",
                anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/3001.json", sha256="sha_3001", receipt=rec)],
            )
            res = router.ingest(rep, t_rep)
            self.assertEqual(res["status"], "DEDUP_RENEWED")

        # Base packet conf & last_verified_at must remain untouched
        self.assertEqual(base.vec_header.epi.conf, 0.90)
        self.assertEqual(base.last_verified_at, t0)

        # Agent self-authored report via untrusted engine / writable artifact root -> state_eff=1
        self_rec = make_valid_receipt(
            "recon:4001",
            "sha_self",
            t0,
            engine_id="agent_write_file",
            writable=True,
        )
        self_pkt = make_packet(
            "pkt_self",
            "agent_self",
            "自造校验通过报告",
            t0,
            conf=0.99,
            claim_key="recon:4001",
            anchors=[Anchor(kind="TOOL_RUN", uri="tmp/self.json", sha256="sha_self", receipt=self_rec)],
        )
        router.ingest(self_pkt, t0)
        self.assertEqual(self_pkt.vec_header.epi.state_eff, 1)
        self.assertLessEqual(self_pkt.vec_header.epi.conf, 0.85)

    def test_gate_reproducibility(self) -> None:
        now = 500000
        g1 = IntuitionGate(seed=2026, epsilon=0.10)
        g2 = IntuitionGate(seed=2026, epsilon=0.10)
        rec = make_valid_receipt("recon:5001", "sha_5001", now)
        pkt = make_packet(
            "pkt_gate",
            "src_g",
            "稳健直觉包",
            now,
            claim_key="recon:5001",
            anchors=[Anchor(kind="TOOL_RUN", uri="artifacts/5001.json", sha256="sha_5001", receipt=rec)],
        )
        derive_res = A2AVecRouter(EventStore(), AnchorVerifier()).ingest(pkt, now)
        self.assertEqual(derive_res["status"], "INGESTED_OK")

        seq1 = [g1.decide([pkt], now)[0] for _ in range(20)]
        seq2 = [g2.decide([pkt], now)[0] for _ in range(20)]
        self.assertEqual(seq1, seq2)


if __name__ == "__main__":
    from test_m1b import (  # noqa: E402
        TestArbitrationE8,
        TestCascadeE7,
        TestContradictE6,
        TestLedgerIntegrity,
    )
    from test_m2 import TestM2Gate, TestM2Pipeline  # noqa: E402
    from test_m3 import (  # noqa: E402
        TestM3Integrity,
        TestM3Metrics,
        TestM3RouterReceipt,
        TestM3ShadowAudit,
    )
    from test_m4_hg4 import TestM4Hg4Loader  # noqa: E402

    unittest.main(verbosity=2)
