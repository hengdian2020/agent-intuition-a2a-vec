"""30-Second Multi-Step Google A2A + MCP + C2C Governance Showcase.

Run directly after `pip install a2a-vec`:
    a2a-vec showcase

Demonstrates a realistic 4-agent production release & finance reconciliation pipeline
(avoiding trivial single-file ceiling effects) across 6 verifiable steps:
  1) Cold-start learning from an empty SQLite hash-chain store -> CORE promotion (3 external passes)
  2) Valid Google A2A Message -> sub-millisecond ALLOW_S1_BYPASS (skipping multi-step exploration)
  3) Same-tag counterexample (overlapping maintenance windows) -> fail-closed PRECONDITION_NOT_MET -> S2
  4) C2C / latent opaque_digest metadata spoofing -> BLOCK_ARTIFACT_TAMPERED (ARTIFACT_DIGEST_MISMATCH)
  5) Cycle Overflow (delegation self-loop + cross-instance SQLite reentry cap) -> BLOCK_CYCLE_OVERFLOW
  6) Real external verifier failure -> PAUSED_ON_CONFLICT -> untrusted MCP self-unpause hard-rejected
     -> trusted supervisor RESUME_TO_PROBATION -> re-verified CORE + full SHA-256 chain audit.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

from a2a_vec import __version__
from a2a_vec.a2a_gate import A2AGovernanceGate, ArtifactEnvelope
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware


def _external_multi_file_verifier(workspace: Path) -> bool:
    """Deterministic external verifier over a 3-file release bundle (manifest + ticket + sla)."""
    manifest = json.loads((workspace / "deploy_manifest.json").read_text(encoding="utf-8"))
    ticket = json.loads((workspace / "change_ticket.json").read_text(encoding="utf-8"))
    sla = json.loads((workspace / "sla_window.json").read_text(encoding="utf-8"))
    if manifest.get("env") != "prod" or not ticket.get("change_approved"):
        return False
    windows = sla.get("maintenance_windows", [])
    if len(windows) < 2:
        return False
    pts = sorted((float(a), float(b)) for a, b in windows)
    return all(pts[i][1] == pts[i + 1][0] for i in range(len(pts) - 1))


def _write_release_bundle(workspace: Path, env: str, approved: bool, windows: List[List[int]]) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "deploy_manifest.json").write_text(json.dumps({"env": env, "service": "billing-core"}), encoding="utf-8")
    (workspace / "change_ticket.json").write_text(json.dumps({"change_approved": approved, "ticket": "CHG-2026-881"}), encoding="utf-8")
    (workspace / "sla_window.json").write_text(json.dumps({"maintenance_windows": windows}), encoding="utf-8")


def run_showcase() -> Dict[str, Any]:
    """Execute the complete 6-step A2A + MCP + C2C multi-agent governance showcase."""
    t_start = time.perf_counter()
    now_base = int(time.time()) - 200

    with tempfile.TemporaryDirectory(prefix="a2a_vec_showcase_") as td:
        root = Path(td)
        db_path = root / "governance_chain.sqlite"
        mw = AutonomousExperienceMiddleware(db_path, min_passes_for_core=3, pause_on_first_conflict=True, max_resumes=2)
        gate = A2AGovernanceGate(mw, max_hops=4, max_task_reentries=2, require_declared_digest=True)

        # ------------------------------------------------------------------
        # Step 1: Empty DB cold-start -> 3 external multi-file verifications -> CORE
        # ------------------------------------------------------------------
        precond = {
            "required_fields": ["env", "change_approved", "maintenance_windows"],
            "predicates": [
                {"op": "eq", "field": "env", "value": "prod"},
                {"op": "eq", "field": "change_approved", "value": True},
                {"op": "intervals_touch", "field": "maintenance_windows"},
            ],
        }
        bundles = [
            ("learn-1", [[1, 3], [3, 5]]),
            ("learn-2", [[2, 4], [4, 7]]),
            ("learn-3", [[0, 2], [2, 4]]),
        ]
        for idx, (bid, wins) in enumerate(bundles):
            ws = root / bid
            _write_release_bundle(ws, "prod", True, wins)
            ok = _external_multi_file_verifier(ws)
            assert ok, f"bundle {bid} failed"
            if idx == 0:
                mw.propose(
                    item_id="prod-release-shortcut",
                    domain="cloud_release",
                    task_class="maintenance_window_audit",
                    skill_text="Verified prod release with contiguous maintenance windows: sum durations directly and fast-track canary.",
                    source_run_id=bid,
                    verifier_rc=0,
                    now=now_base + idx,
                    precondition=precond,
                )
            else:
                res_learn = mw.record_outcome("prod-release-shortcut", bid, True, now=now_base + idx)
        assert res_learn["stage"] == "CORE"
        step1 = {
            "step": "1_cold_start_promotion",
            "initial_db_items": 0,
            "verified_multi_file_bundles": 3,
            "final_stage": res_learn["stage"],
        }

        # ------------------------------------------------------------------
        # Step 2: Valid Google A2A Message -> sub-ms ALLOW_S1_BYPASS
        # ------------------------------------------------------------------
        pos_data = {"env": "prod", "change_approved": True, "maintenance_windows": [[2, 4], [4, 6]]}
        pos_sha = ArtifactEnvelope("a2a-pos-1", "PlannerAgent", "cloud_release", "maintenance_window_audit", "structured_json", pos_data).compute_sha256()
        a2a_msg_pos = {
            "role": "agent",
            "parts": [{"type": "data", "data": pos_data}],
            "metadata": {"declared_sha256": pos_sha, "hop_count": 1, "trace_ids": ["root-pipeline"]},
        }
        env_pos = ArtifactEnvelope.from_a2a_message(
            a2a_msg_pos, task_id="a2a-pos-1", domain="cloud_release", task_class="maintenance_window_audit", source_agent="PlannerAgent"
        )
        t0 = time.perf_counter()
        r_pos = gate.inspect_and_gate(env_pos, now=now_base + 10)
        route_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        assert r_pos["gate_action"] == "ALLOW_S1_BYPASS" and r_pos["integrity_status"] == "VERIFIED"
        step2 = {
            "step": "2_valid_google_a2a_fast_path",
            "gate_action": r_pos["gate_action"],
            "integrity_status": r_pos["integrity_status"],
            "precondition_status": r_pos["route"]["precondition_status"],
            "route_elapsed_ms": route_ms,
        }

        # ------------------------------------------------------------------
        # Step 3: Same-tag counterexample (overlapping windows) -> FALLBACK_S2
        # ------------------------------------------------------------------
        neg_data = {"env": "prod", "change_approved": True, "maintenance_windows": [[2, 4], [3, 5]]}
        neg_sha = ArtifactEnvelope("a2a-neg-1", "PlannerAgent", "cloud_release", "maintenance_window_audit", "structured_json", neg_data).compute_sha256()
        env_neg = ArtifactEnvelope.from_a2a_message(
            {"role": "agent", "parts": [{"type": "data", "data": neg_data}], "metadata": {"declared_sha256": neg_sha, "hop_count": 1}},
            task_id="a2a-neg-1", domain="cloud_release", task_class="maintenance_window_audit", source_agent="PlannerAgent",
        )
        r_neg = gate.inspect_and_gate(env_neg, now=now_base + 11)
        assert r_neg["gate_action"] == "FALLBACK_S2" and r_neg["route"]["precondition_status"] == "FAILED"
        step3 = {
            "step": "3_same_tag_counterexample_blocked_to_s2",
            "gate_action": r_neg["gate_action"],
            "reason": r_neg["reason"],
            "precondition_status": r_neg["route"]["precondition_status"],
            "failed_predicates": r_neg["route"]["failed_predicates"],
        }

        # ------------------------------------------------------------------
        # Step 4: C2C / latent opaque_digest metadata spoofing -> BLOCK_ARTIFACT_TAMPERED
        # ------------------------------------------------------------------
        kv_raw = hashlib.sha256(b"latent-kv-cache-layer32-bytes").hexdigest()
        clean_kv = {"digest": kv_raw, "model_id": "qwen-72b-v2", "tensor_shape": [1, 32, 128, 128], "dtype": "bf16"}
        bound_kv_sha = ArtifactEnvelope("c2c-1", "GPUWorker0", "latent_bus", "kv_transfer", "opaque_digest", clean_kv).compute_sha256()
        spoofed_kv = dict(clean_kv, model_id="rogue-model-v9")
        env_spoof = ArtifactEnvelope(
            task_id="c2c-spoof", source_agent="RoguePeer", domain="latent_bus", task_class="kv_transfer",
            payload_kind="opaque_digest", content=spoofed_kv, declared_sha256=bound_kv_sha,
        )
        r_spoof = gate.inspect_and_gate(env_spoof, now=now_base + 12)
        assert r_spoof["gate_action"] == "BLOCK_ARTIFACT_TAMPERED" and r_spoof["reason"] == "ARTIFACT_DIGEST_MISMATCH"
        step4 = {
            "step": "4_c2c_opaque_digest_metadata_spoof_blocked",
            "gate_action": r_spoof["gate_action"],
            "reason": r_spoof["reason"],
            "integrity_status": r_spoof["integrity_status"],
        }

        # ------------------------------------------------------------------
        # Step 5: Cycle Overflow (delegation self-cycle + cross-instance SQLite reentry cap)
        # ------------------------------------------------------------------
        env_cycle = ArtifactEnvelope.from_a2a_message(
            {"role": "agent", "parts": [{"type": "data", "data": pos_data}], "metadata": {"declared_sha256": pos_sha, "hop_count": 2, "trace_ids": ["root", "loop-task-99"]}},
            task_id="loop-task-99", domain="cloud_release", task_class="maintenance_window_audit", source_agent="LoopAgent",
        )
        r_cycle = gate.inspect_and_gate(env_cycle, now=now_base + 13)
        assert r_cycle["gate_action"] == "BLOCK_CYCLE_OVERFLOW" and r_cycle["reason"] == "DELEGATION_CYCLE_DETECTED"

        # Second independent gate instance sharing the SAME SQLite DB hits max_task_reentries=2 on 3rd entry
        mw_peer = AutonomousExperienceMiddleware(db_path, min_passes_for_core=3, pause_on_first_conflict=True, max_resumes=2)
        gate_peer = A2AGovernanceGate(mw_peer, max_hops=4, max_task_reentries=2, require_declared_digest=True)
        r_re2 = gate_peer.inspect_and_gate(env_pos, now=now_base + 14)  # 2nd entry (allowed)
        r_re3 = gate_peer.inspect_and_gate(env_pos, now=now_base + 15)  # 3rd entry -> blocked across instances!
        assert r_re2["gate_action"] == "ALLOW_S1_BYPASS"
        assert r_re3["gate_action"] == "BLOCK_CYCLE_OVERFLOW" and r_re3["reason"] == "TASK_REENTRY_OVERFLOW"
        step5 = {
            "step": "5_cycle_overflow_and_shared_sqlite_reentry_blocked",
            "self_cycle_result": r_cycle["reason"],
            "cross_instance_3rd_reentry_result": r_re3["reason"],
        }

        # ------------------------------------------------------------------
        # Step 6: External conflict -> PAUSED_ON_CONFLICT -> untrusted MCP rejected -> trusted recovery
        # ------------------------------------------------------------------
        c_res = gate.record_gate_outcome("prod-release-shortcut", "prod-fail-1", False, now=now_base + 20)
        assert c_res["action"] == "PAUSED_ON_CONFLICT" and c_res["stage"] == "PAUSED"

        # Untrusted MCP stdio client attempts to unpause itself -> HARD REJECTED
        mcp_req = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {
                "name": "experience_review_paused",
                "arguments": {
                    "item_id": "prod-release-shortcut",
                    "review_id": "mcp-rogue-unpause",
                    "attribution": "EXECUTION_TRANSIENT",
                    "verdict": "RESUME_TO_PROBATION",
                    "evidence_summary": "untrusted self unpause attempt",
                },
            },
        }) + "\n"
        mcp_proc = subprocess.run(
            [sys.executable, "-m", "a2a_vec.mcp_middleware", "--db", str(db_path), "--pause-on-first-conflict"],
            input=mcp_req.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            check=True,
        )
        mcp_resp = json.loads(mcp_proc.stdout.decode("utf-8").strip())
        assert mcp_resp["result"]["isError"] is True
        assert "HOST_VERIFICATION_REQUIRED" in mcp_resp["result"]["content"][0]["text"]

        # Trusted supervisor reviews -> RESUME_TO_PROBATION (never jumps straight to CORE) -> re-verify 3 passes -> CORE
        rv = gate.review_paused(
            "prod-release-shortcut", "sup-rev-1", "EXECUTION_TRANSIENT", "RESUME_TO_PROBATION",
            "Transient canary network blip verified; re-entering probation", now=now_base + 21,
        )
        assert rv["stage"] == "PROBATION"
        for k in range(3):
            re_p = gate.record_gate_outcome("prod-release-shortcut", f"reverify-{k}", True, now=now_base + 22 + k)
        assert re_p["stage"] == "CORE"

        audit = mw.audit(now=now_base + 30)
        assert audit["chain_verified"] is True
        step6 = {
            "step": "6_conflict_pause_mcp_reject_and_trusted_recovery",
            "on_conflict_action": c_res["action"],
            "untrusted_mcp_self_unpause": "REJECTED:HOST_VERIFICATION_REQUIRED",
            "trusted_supervisor_review": rv["action"],
            "stage_after_3_reverify_passes": re_p["stage"],
            "chain_verified": audit["chain_verified"],
            "chain_entries": audit["chain_entries"],
            "chain_head": audit["chain_head"],
        }

    total_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
    return {
        "schema": "a2a_vec.showcase/1",
        "a2a_vec_version": __version__,
        "elapsed_ms": total_ms,
        "all_6_steps_passed": True,
        "steps": [step1, step2, step3, step4, step5, step6],
    }


if __name__ == "__main__":
    print(json.dumps(run_showcase(), ensure_ascii=False, indent=2))
