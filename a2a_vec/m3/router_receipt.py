"""C3: machine-readable receipt from a real router shadow-audit run.

This module is deliberately small and deterministic: it seeds a real
``A2AVecRouter`` + ``ShadowAuditor``, closes one conflict through the actual
router, replays the same request to prove idempotency, and records the
DEDUP ``min(candidate, merge)`` cap as a machine-readable negative check.

No proof body, model call, or test-only monkeypatch is involved.
Python 3.9.6, pure stdlib.
"""

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from a2a_vec.anchors import AnchorVerifier, DEFAULT_ANCHOR_ENGINES
from a2a_vec.m2.pipeline import effective_dedup_radius
from a2a_vec.m3.shadow_audit import ShadowAuditor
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

SCHEMA = "a2a_vec.m3.router_receipt/1"
DEFAULT_NOW = 7_000_000
DEFAULT_SEED = 20_261_203


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def receipt_sha256(body: Dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source_hashes() -> Dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    names = (
        "router.py",
        "contradict.py",
        "m3/shadow_audit.py",
        "m3/router_receipt.py",
    )
    return {name: _sha256_file(root / name) for name in names}


def _make_seed_packet(now: int, claim_key: str) -> A2AVecPacket:
    engine_id = "check_claim_v1"
    output_sha = "c3_seed_output"
    receipt = Receipt(
        run_id="c3_seed_run",
        engine_id=engine_id,
        engine_sha256=DEFAULT_ANCHOR_ENGINES[engine_id],
        argv_sha256=hashlib.sha256(b"c3-seed").hexdigest(),
        exit_code=0,
        output_sha256=output_sha,
        claim_key=claim_key,
        started_at=now - 5,
        finished_at=now,
        principal="c3_seed_runner",
        artifact_root_writable_by_agent=False,
    )
    anchor = Anchor(
        kind="TOOL_RUN",
        uri="artifacts/c3/seed.json",
        sha256=output_sha,
        receipt=receipt,
    )
    assertion = "实测：科目7001期末余额为负"
    vec = VecHeader(
        sem=SemHeader(domain=(12, 405), lsh=compute_simhash(assertion)),
        epi=EpiHeader(
            conf=0.95,
            ttl=86400,
            half_life=21600,
            max_lifetime=604800,
            r_lsh=10,
            state_eff=1,
        ),
        rel=RelHeader(op="ASSERT", refs=[]),
        act=ActHeader(op_code="CONSTRAINT", prio=8),
    )
    return A2AVecPacket(
        id="c3_seed_packet",
        src="c3_seed_src",
        vec_header=vec,
        payload=Payload(assertion=assertion, claim_key=claim_key, polarity="POS"),
        ts=now,
        created_at=now,
        last_verified_at=now,
        anchors=[anchor],
    )


def build_router_receipt(
    now: int = DEFAULT_NOW,
    seed: int = DEFAULT_SEED,
) -> Dict[str, Any]:
    """Run the real router and return a deterministic, self-hashed receipt."""
    claim_key = "recon:7001"
    store = EventStore()
    router = A2AVecRouter(store, AnchorVerifier())
    packet = _make_seed_packet(now, claim_key)
    seeded = router.ingest(packet, now)
    if seeded["status"] != "INGESTED_OK":
        raise RuntimeError("seed ingest failed: %s" % seeded)

    auditor = ShadowAuditor(seed=seed, p_shadow=1.0, router=router)
    observed = auditor.observe("c3_request", packet, now)
    if not observed["sampled"]:
        raise RuntimeError("deterministic p_shadow=1.0 did not sample")
    first = auditor.record_review("c3_request", "余额为负", "余额为正", now + 10)
    second = auditor.record_review("c3_request", "余额为负", "余额为正", now + 11)

    dedup_cases: List[Tuple[int, int, int]] = [
        (16, 10, 10),
        (10, 16, 10),
        (12, 12, 12),
        (17, 12, 12),
    ]
    dedup_rows = []
    for candidate, merge, expected in dedup_cases:
        actual = effective_dedup_radius(candidate, merge)
        dedup_rows.append(
            {
                "candidate_recall_r": candidate,
                "dedup_merge_r": merge,
                "expected": expected,
                "actual": actual,
                "ok": actual == expected,
                "wider_than_min": actual > min(candidate, merge),
            }
        )

    # A real router-level DEDUP/radius cap check: the two packets are an L1
    # conflict at Hamming distance 12.  With r=10 and r=16 the effective
    # comparison radius must be min(16,10)=10, so the candidate is out of
    # range and no freeze occurs.  max() would incorrectly freeze.
    cap_store = EventStore()
    cap_router = A2AVecRouter(cap_store, AnchorVerifier())
    cap_existing = _make_seed_packet(now, "cap:1")
    cap_existing.id = "c3_cap_existing"
    cap_existing.payload.assertion = "cap existing"
    cap_existing.payload.polarity = "POS"
    cap_existing.vec_header.sem.lsh = "0x0000000000000000"
    cap_existing.vec_header.epi.r_lsh = 10
    cap_new = _make_seed_packet(now, "cap:1")
    cap_new.id = "c3_cap_new"
    cap_new.payload.assertion = "cap new"
    cap_new.payload.polarity = "NEG"
    cap_new.vec_header.sem.lsh = "0x0000000000000FFF"  # 12 set bits
    cap_new.vec_header.epi.r_lsh = 16
    cap_seed = cap_router.ingest(cap_existing, now)
    cap_result = cap_router.ingest(cap_new, now)
    cap_freeze = any(
        event["event"] == "ARBITRATE_FROZEN" for event in cap_store.events
    )

    checks = {
        "seed_ingested": seeded["status"] == "INGESTED_OK",
        "router_dedup_cap_uses_min": (
            cap_seed["status"] == "INGESTED_OK"
            and cap_result["status"] == "INGESTED_OK"
            and not cap_freeze
        ),
        "conflict_closed": first.get("router_status") == "CONTRADICT_DOWNGRADED",
        "conf_base_downgraded": first.get("delta_conf_base", 0) < 0,
        "radius_tightened": first.get("delta_r_lsh") == -2,
        "replay_idempotent": second.get("router_status") == "IDEMPOTENT_OK",
        "replay_no_second_penalty": (
            second.get("delta_conf_base") == 0 and second.get("delta_r_lsh") == 0
        ),
        "ledger_chain_ok": router.ledger.verify(),
        "dedup_never_wider_than_min": all(row["ok"] for row in dedup_rows),
    }
    event_names = [event["event"] for event in store.events]
    body: Dict[str, Any] = {
        "schema": SCHEMA,
        "generated_by": "a2a_vec.m3.router_receipt.build_router_receipt",
        "python": sys.version.split()[0],
        "fixed_now": now,
        "rng_seed": seed,
        "simulated_anchors": True,
        "claim_key": claim_key,
        "source_sha256": _source_hashes(),
        "seed": {
            "router_status": seeded["status"],
            "packet_id": packet.id,
            "state_eff": first["before"]["state_eff"],
            "conf_base": first["before"]["conf_base"],
            "r_lsh": first["before"]["r_lsh"],
        },
        "shadow": {
            "sampled": observed["sampled"],
            "mode": observed["mode"],
            "p_shadow": observed["p_shadow"],
        },
        "conflict_receipt": first,
        "replay_receipt": second,
        "dedup_cap": {
            "policy": "effective = min(candidate_recall_r, dedup_merge_r)",
            "cases": dedup_rows,
        },
        "router_dedup_cap": {
            "existing_r": 10,
            "new_r": 16,
            "hamming_distance": 12,
            "effective": min(10, 16),
            "status": cap_result["status"],
            "freeze_triggered": cap_freeze,
            "uses_min": (
                cap_result["status"] == "INGESTED_OK" and not cap_freeze
            ),
        },
        "router_events": event_names,
        "ledger": {
            "entries": len(router.ledger.entries),
            "chain_ok": router.ledger.verify(),
            "last_entry_sha256": router.ledger.entries[-1]["entry_sha256"]
            if router.ledger.entries
            else None,
        },
        "checks": checks,
        "all_checks_ok": all(checks.values()),
        "receipt_sha256": None,
    }
    body["receipt_sha256"] = receipt_sha256(
        {key: value for key, value in body.items() if key != "receipt_sha256"}
    )
    return body


def write_receipt(path: str, receipt: Dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(receipt, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
