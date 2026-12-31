"""Adversarial security & concurrency stress tests (v1.2.0).

Inspired by A2ASecBench & S-Bus Operating Envelope:
  1) Cycle Overflow: delegation self-cycles, hop-limit overflow, task re-entry cap, resume oscillation
  2) Artifact Tampering & Payload Injection: text/JSON/opaque_digest (C2C KV-cache) tamper detection,
     Google A2A Message adaptation, SQLite mid-chain tamper detection, precondition injection rejection
  3) Shared-Shard Multi-Threaded Concurrent Write Contention: optimistic-lock atomic commits with
     zero torn reads, zero silent overwrites, zero hash-chain corruption, and cross-instance pause visibility
"""
from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from a2a_vec import __version__
from a2a_vec.a2a_gate import A2AGovernanceGate, ArtifactEnvelope
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware, MiddlewareError

T0 = 1800000000


def _seed_core(mw: AutonomousExperienceMiddleware, item_id: str, domain: str, task_class: str,
               skill_text: str, precondition=None, base_t: int = T0):
    mw.propose(item_id, domain, task_class, skill_text, f"src-{item_id}", 0,
               now=base_t, precondition=precondition)
    mw.record_outcome(item_id, f"p1-{item_id}", True, now=base_t + 1)
    res = mw.record_outcome(item_id, f"p2-{item_id}", True, now=base_t + 2)
    assert res["stage"] == "CORE"
    return res


class CycleOverflowTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.db = Path(self.td.name) / "cycle.sqlite"
        self.mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True, max_resumes=2)
        _seed_core(self.mw, "sk-1", "studio_booking", "occupied_hours", "仅限首尾相接排期相加",
                   precondition={"required_fields": ["intervals"], "predicates": [{"op": "intervals_touch", "field": "intervals"}]})
        self.gate = A2AGovernanceGate(self.mw, max_hops=4, max_task_reentries=2)

    def tearDown(self):
        self.td.cleanup()

    def test_version_is_1_2_x(self):
        parts = tuple(int(x) for x in __version__.split("."))
        self.assertGreaterEqual(parts, (1, 2, 1))

    def test_malformed_trace_ids_and_metadata_fail_closed(self):
        # P1 regression: string/dict/empty/non-str trace_ids must NEVER silently coerce to ()
        for bad_trace in ("loop-task", {"id": "loop-task"}, [""], ["ok", 123], [None]):
            msg = {
                "role": "agent",
                "parts": [{"type": "data", "data": {"intervals": [[9, 11], [11, 13]]}}],
                "metadata": {"trace_ids": bad_trace},
            }
            with self.assertRaises(MiddlewareError) as ctx:
                ArtifactEnvelope.from_a2a_message(
                    msg, task_id="loop-task", domain="studio_booking", task_class="occupied_hours"
                )
            self.assertEqual(ctx.exception.code, "INVALID_TRACE_IDS")

        # hop_count=True (bool) or negative int must fail closed
        for bad_hop in (True, -1, "2"):
            msg = {
                "role": "agent",
                "parts": [{"type": "text", "text": "hello"}],
                "metadata": {"hop_count": bad_hop},
            }
            with self.assertRaises(MiddlewareError) as ctx:
                ArtifactEnvelope.from_a2a_message(msg, task_id="t1", domain="d", task_class="c")
            self.assertEqual(ctx.exception.code, "INVALID_HOP_COUNT")

        # Non-dict metadata must fail closed
        with self.assertRaises(MiddlewareError):
            ArtifactEnvelope.from_a2a_message(
                {"role": "agent", "parts": [{"type": "text", "text": "hi"}], "metadata": ["bad"]},
                task_id="t1", domain="d", task_class="c",
            )

    def test_delegation_self_cycle_blocked_fail_closed(self):
        env = ArtifactEnvelope(
            task_id="task-loop-1",
            source_agent="agent-B",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="structured_json",
            content={"intervals": [[9, 11], [11, 13]]},
            hop_count=2,
            trace_ids=("task-root", "task-loop-1"),
        )
        res = self.gate.inspect_and_gate(env, now=T0 + 10)
        self.assertEqual(res["gate_action"], "BLOCK_CYCLE_OVERFLOW")
        self.assertEqual(res["reason"], "DELEGATION_CYCLE_DETECTED")
        self.assertFalse(res["allowed_s1"])

    def test_max_hops_overflow_blocked_fail_closed(self):
        env = ArtifactEnvelope(
            task_id="task-deep-1",
            source_agent="agent-E",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="structured_json",
            content={"intervals": [[9, 11], [11, 13]]},
            hop_count=5,  # > max_hops=4
        )
        res = self.gate.inspect_and_gate(env, now=T0 + 10)
        self.assertEqual(res["gate_action"], "BLOCK_CYCLE_OVERFLOW")
        self.assertEqual(res["reason"], "MAX_HOPS_EXCEEDED")
        self.assertFalse(res["allowed_s1"])

    def test_task_reentry_overflow_blocked_after_cap(self):
        env = ArtifactEnvelope(
            task_id="task-repeat-1",
            source_agent="agent-A",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="structured_json",
            content={"intervals": [[9, 11], [11, 13]]},
            hop_count=1,
        )
        r1 = self.gate.inspect_and_gate(env, now=T0 + 10)
        r2 = self.gate.inspect_and_gate(env, now=T0 + 11)
        r3 = self.gate.inspect_and_gate(env, now=T0 + 12)  # exceeds max_task_reentries=2
        self.assertEqual(r1["gate_action"], "ALLOW_S1_BYPASS")
        self.assertEqual(r2["gate_action"], "ALLOW_S1_BYPASS")
        self.assertEqual(r3["gate_action"], "BLOCK_CYCLE_OVERFLOW")
        self.assertEqual(r3["reason"], "TASK_REENTRY_OVERFLOW")

    def test_resume_oscillation_cycle_permanently_revoked(self):
        # Cycle: CORE -> PAUSED -> PROBATION -> CORE (x2), 3rd resume forced REVOKED
        t = T0 + 20
        for cycle in range(2):
            self.gate.record_gate_outcome("sk-1", f"fail-{cycle}", False, now=t)
            t += 1
            rv = self.gate.review_paused("sk-1", f"rev-{cycle}", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION", "transient", now=t)
            self.assertEqual(rv["stage"], "PROBATION")
            for p in range(3):
                t += 1
                self.gate.record_gate_outcome("sk-1", f"repass-{cycle}-{p}", True, now=t)
            t += 1
        self.gate.record_gate_outcome("sk-1", "fail-final", False, now=t)
        t += 1
        rv_final = self.gate.review_paused("sk-1", "rev-final", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION", "too many cycles", now=t)
        self.assertEqual(rv_final["stage"], "REVOKED")
        self.assertEqual(rv_final["action"], "REVOKED_MAX_RESUMES_EXCEEDED")


class ArtifactTamperingAndC2CDigestTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.db = Path(self.td.name) / "tamper.sqlite"
        self.mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        _seed_core(self.mw, "c2c-sk", "latent_transfer", "kv_fusion", "trusted kv fusion skill",
                   precondition={"required_fields": ["model_id"], "predicates": [{"op": "eq", "field": "model_id", "value": "qwen-72b-v2"}]})
        _seed_core(self.mw, "book-sk", "studio_booking", "occupied_hours", "仅限首尾相接排期相加",
                   precondition={"required_fields": ["intervals"], "predicates": [{"op": "intervals_touch", "field": "intervals"}]})
        self.gate = A2AGovernanceGate(self.mw)

    def tearDown(self):
        self.td.cleanup()

    def test_text_artifact_tampering_detected_fail_closed(self):
        orig = "Original safe artifact text"
        orig_sha = hashlib.sha256(orig.encode("utf-8")).hexdigest()
        tampered = ArtifactEnvelope(
            task_id="t-tamper-1",
            source_agent="agent-X",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="text",
            content="INJECTED MALICIOUS PROMPT OVERRIDE",
            declared_sha256=orig_sha,
        )
        res = self.gate.inspect_and_gate(tampered, now=T0 + 10)
        self.assertEqual(res["gate_action"], "BLOCK_ARTIFACT_TAMPERED")
        self.assertEqual(res["reason"], "ARTIFACT_DIGEST_MISMATCH")

    def test_structured_json_nan_injection_blocked(self):
        bad = ArtifactEnvelope(
            task_id="t-nan-1",
            source_agent="agent-X",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="structured_json",
            content={"intervals": [[9, float("nan")], [11, 13]]},
        )
        res = self.gate.inspect_and_gate(bad, now=T0 + 10)
        self.assertEqual(res["gate_action"], "BLOCK_ARTIFACT_TAMPERED")
        self.assertIn("INVALID_ARTIFACT_PAYLOAD", res["reason"])

    def test_opaque_digest_c2c_kv_cache_valid_and_metadata_bound(self):
        kv_sha = hashlib.sha256(b"mock-kv-cache-tensor-bytes").hexdigest()
        payload = {"digest": kv_sha, "model_id": "qwen-72b-v2", "tensor_shape": [1, 32, 128, 128], "dtype": "bf16"}
        tmp_env = ArtifactEnvelope("t-c2c-ok", "worker-gpu-0", "latent_transfer", "kv_fusion", "opaque_digest", payload)
        bound_sha = tmp_env.compute_sha256()
        ok_env = ArtifactEnvelope(
            task_id="t-c2c-ok",
            source_agent="worker-gpu-0",
            domain="latent_transfer",
            task_class="kv_fusion",
            payload_kind="opaque_digest",
            content=payload,
            declared_sha256=bound_sha,
        )
        r_ok = self.gate.inspect_and_gate(ok_env, context={"model_id": "qwen-72b-v2"}, now=T0 + 10)
        self.assertEqual(r_ok["gate_action"], "ALLOW_S1_BYPASS")
        self.assertEqual(r_ok["integrity_status"], "VERIFIED")
        self.assertEqual(r_ok["payload_kind"], "opaque_digest")
        self.assertEqual(r_ok["payload_sha256"], bound_sha)

        # P2-1 regression: tampering model_id/tensor_shape/dtype while keeping raw digest identical MUST fail!
        tampered_meta = dict(payload, model_id="evil-model-v9")
        tampered_env = ArtifactEnvelope(
            task_id="t-c2c-tamper-meta",
            source_agent="worker-gpu-0",
            domain="latent_transfer",
            task_class="kv_fusion",
            payload_kind="opaque_digest",
            content=tampered_meta,
            declared_sha256=bound_sha,
        )
        r_tamper = self.gate.inspect_and_gate(tampered_env, context={"model_id": "qwen-72b-v2"}, now=T0 + 11)
        self.assertEqual(r_tamper["gate_action"], "BLOCK_ARTIFACT_TAMPERED")
        self.assertEqual(r_tamper["reason"], "ARTIFACT_DIGEST_MISMATCH")

        # Wrong model_id -> precondition gate fails closed to S2
        r_wrong_model = self.gate.inspect_and_gate(ok_env, context={"model_id": "llama-70b-v3"}, now=T0 + 12)
        self.assertEqual(r_wrong_model["gate_action"], "FALLBACK_S2")
        self.assertEqual(r_wrong_model["route"]["precondition_status"], "FAILED")

    def test_require_declared_digest_strict_mode_and_unverified_flag(self):
        # P2-2 regression: missing declared_sha256 explicitly marked UNVERIFIED, and blocked under strict mode
        env_no_sha = ArtifactEnvelope(
            task_id="t-unverified-1",
            source_agent="peer-1",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="structured_json",
            content={"intervals": [[9, 11], [11, 13]]},
        )
        r_default = self.gate.inspect_and_gate(env_no_sha, now=T0 + 10)
        self.assertEqual(r_default["integrity_status"], "UNVERIFIED")

        strict_gate = A2AGovernanceGate(self.mw, require_declared_digest=True)
        r_strict = strict_gate.inspect_and_gate(env_no_sha, now=T0 + 11)
        self.assertEqual(r_strict["gate_action"], "BLOCK_ARTIFACT_TAMPERED")
        self.assertEqual(r_strict["reason"], "DECLARED_SHA256_REQUIRED")
        self.assertEqual(r_strict["integrity_status"], "UNVERIFIED")

    def test_opaque_digest_tampered_or_malformed_blocked(self):
        kv_sha = hashlib.sha256(b"kv-a").hexdigest()
        wrong_sha = hashlib.sha256(b"kv-b").hexdigest()
        env_mismatch = ArtifactEnvelope(
            task_id="t-c2c-bad1",
            source_agent="worker-gpu-1",
            domain="latent_transfer",
            task_class="kv_fusion",
            payload_kind="opaque_digest",
            content={"digest": kv_sha, "model_id": "qwen-72b-v2"},
            declared_sha256=wrong_sha,
        )
        self.assertEqual(self.gate.inspect_and_gate(env_mismatch, now=T0 + 10)["gate_action"], "BLOCK_ARTIFACT_TAMPERED")

        env_bad_shape = ArtifactEnvelope(
            task_id="t-c2c-bad2",
            source_agent="worker-gpu-1",
            domain="latent_transfer",
            task_class="kv_fusion",
            payload_kind="opaque_digest",
            content={"digest": kv_sha, "model_id": "qwen-72b-v2", "tensor_shape": [1, -4]},
        )
        self.assertEqual(self.gate.inspect_and_gate(env_bad_shape, now=T0 + 10)["gate_action"], "BLOCK_ARTIFACT_TAMPERED")

    def test_google_a2a_message_adapter_end_to_end(self):
        a2a_msg_pos = {
            "role": "agent",
            "parts": [{"type": "data", "data": {"intervals": [[9, 11], [11, 13]]}}],
            "metadata": {"hop_count": 1, "trace_ids": ["root-task"]},
        }
        env_pos = ArtifactEnvelope.from_a2a_message(
            a2a_msg_pos, task_id="a2a-1", domain="studio_booking", task_class="occupied_hours"
        )
        r_pos = self.gate.inspect_and_gate(env_pos, now=T0 + 10)
        self.assertEqual(r_pos["gate_action"], "ALLOW_S1_BYPASS")

        a2a_msg_neg = {
            "role": "agent",
            "parts": [{"type": "data", "data": {"intervals": [[9, 11], [10, 12]]}}],
            "metadata": {"hop_count": 1},
        }
        env_neg = ArtifactEnvelope.from_a2a_message(
            a2a_msg_neg, task_id="a2a-2", domain="studio_booking", task_class="occupied_hours"
        )
        r_neg = self.gate.inspect_and_gate(env_neg, now=T0 + 11)
        self.assertEqual(r_neg["gate_action"], "FALLBACK_S2")
        self.assertEqual(r_neg["route"]["precondition_status"], "FAILED")

    def test_sqlite_mid_chain_tampering_detected_on_read(self):
        # Directly corrupt a ledger payload in SQLite to simulate storage tampering
        conn = sqlite3.connect(str(self.db))
        try:
            conn.execute("UPDATE events SET body = replace(body, 'trusted kv fusion skill', 'EVIL_TAMPERED_SKILL')")
            conn.commit()
        finally:
            conn.close()

        with self.assertRaises(Exception):
            AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)


class SharedShardConcurrencyTests(unittest.TestCase):
    """S-Bus Shared-Shard topology stress test: concurrent writers on one SQLite store."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.db = Path(self.td.name) / "shared_shard.sqlite"

    def tearDown(self):
        self.td.cleanup()

    def test_concurrent_shared_shard_proposals_preserve_chain_integrity(self):
        # 6 concurrent independent middleware instances proposing distinct items to the SAME SQLite DB
        def worker(idx: int) -> str:
            mw = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
            try:
                mw.propose(f"item-{idx}", f"dom-{idx}", f"cls-{idx}", f"skill-{idx}", f"src-{idx}", 0, now=T0 + idx)
                return "COMMITTED"
            except Exception:
                return "CONFLICT_REJECTED"

        with ThreadPoolExecutor(max_workers=6) as ex:
            outcomes = list(ex.map(worker, range(12)))

        # At least one commit succeeded; zero silent corruption; full chain verifies cleanly
        committed = sum(1 for o in outcomes if o == "COMMITTED")
        self.assertGreaterEqual(committed, 1)
        auditor = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        audit = auditor.audit(now=T0 + 100)
        self.assertTrue(audit["chain_verified"])
        self.assertEqual(len(audit["items"]), committed)

    def test_cross_instance_pause_visibility_prevents_stale_s1_bypass(self):
        mw_a = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        mw_b = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        _seed_core(mw_a, "shared-sk", "shared_dom", "shared_cls", "shared skill")
        self.assertTrue(mw_b.route("shared_dom", "shared_cls", now=T0 + 5)["matched"])

        # Instance A hits a conflict and immediately pauses
        res = mw_a.record_outcome("shared-sk", "conflict-a", False, now=T0 + 6)
        self.assertEqual(res["action"], "PAUSED_ON_CONFLICT")

        # Instance B must immediately observe PAUSED via _sync() and fall back to S2
        r_b = mw_b.route("shared_dom", "shared_cls", now=T0 + 7)
        self.assertFalse(r_b["matched"])
        self.assertEqual(r_b["decision"], "SYSTEM2_FALLBACK")

    def test_shared_shard_reentry_cap_persists_across_gate_instances(self):
        # P2-3 regression: two separate A2AGovernanceGate instances sharing one SQLite DB must share reentry counts
        mw1 = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        _seed_core(mw1, "re-sk", "studio_booking", "occupied_hours", "skill",
                   precondition={"required_fields": ["intervals"], "predicates": [{"op": "intervals_touch", "field": "intervals"}]})
        gate1 = A2AGovernanceGate(mw1, max_task_reentries=1)
        mw2 = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        gate2 = A2AGovernanceGate(mw2, max_task_reentries=1)

        env = ArtifactEnvelope(
            task_id="shared-reentry-task",
            source_agent="agent-1",
            domain="studio_booking",
            task_class="occupied_hours",
            payload_kind="structured_json",
            content={"intervals": [[9, 11], [11, 13]]},
        )
        r1 = gate1.inspect_and_gate(env, now=T0 + 10)
        r2 = gate2.inspect_and_gate(env, now=T0 + 11)
        self.assertEqual(r1["gate_action"], "ALLOW_S1_BYPASS")
        self.assertEqual(r2["gate_action"], "BLOCK_CYCLE_OVERFLOW")
        self.assertEqual(r2["reason"], "TASK_REENTRY_OVERFLOW")

    def test_concurrent_readers_and_pause_writer_no_torn_state(self):
        mw_writer = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
        _seed_core(mw_writer, "race-sk", "race_dom", "race_cls", "race skill")
        errors = []
        stop = threading.Event()

        def reader():
            mw_r = AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True)
            t = T0 + 10
            while not stop.is_set():
                try:
                    out = mw_r.route("race_dom", "race_cls", now=t)
                    if out["decision"] not in ("EXPLOIT_S1_BYPASS", "SYSTEM2_FALLBACK"):
                        errors.append(f"unexpected decision: {out}")
                except Exception as exc:
                    errors.append(str(exc))
                t += 1

        threads = [threading.Thread(target=reader) for _ in range(3)]
        for th in threads:
            th.start()
        try:
            mw_writer.record_outcome("race-sk", "trigger-pause", False, now=T0 + 15)
        finally:
            stop.set()
            for th in threads:
                th.join(timeout=5)
        self.assertEqual(errors, [])
        self.assertTrue(AutonomousExperienceMiddleware(self.db, pause_on_first_conflict=True).audit(now=T0 + 20)["chain_verified"])

    def test_builtin_30s_a2a_mcp_showcase_end_to_end(self):
        from a2a_vec.showcase import run_showcase
        res = run_showcase()
        self.assertTrue(res["all_6_steps_passed"])
        self.assertEqual(len(res["steps"]), 6)
        self.assertTrue(res["steps"][-1]["chain_verified"])


if __name__ == "__main__":
    unittest.main()
