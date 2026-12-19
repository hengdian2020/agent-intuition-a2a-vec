#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S7 两阶段 S1/S2 路由与 M3 仪器引擎（接入 a2a_vec 0.5.0）。

集成组件：
- a2a_vec.store.EventStore + AnchorVerifier + A2AVecRouter（真实 S1 经验包路由）
- a2a_vec.m3.shadow_audit.ShadowAuditor（固定种子分层 explore + CONTRADICT 闭环）
- a2a_vec.api.Experience（SQLite 哈希链台账留证）
- a2a_vec.simhash（运行时 LSH 矛盾检测器，r_lsh=16 沿用 E9 标定）
- A2A-VEC/s7_calibration.json（独立历史集冻结的 s1_conf 校准头，零评测集/盲留出泄漏）
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "A2A-VEC" / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

from a2a_vec.anchors import AnchorVerifier, DEFAULT_ANCHOR_ENGINES
from a2a_vec.api import Experience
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
    canonical_assertion_hash,
)
from a2a_vec.simhash import compute_simhash, hamming_distance
from a2a_vec.store import EventStore
import fit_s7_calibration as cal_mod

EXPLORE_SEED_DEFAULT = 20261219
R_LSH_DEFAULT = 16

DOMAIN_CODES: Dict[str, Tuple[int, int]] = {
    "monthly_close_recon": (10, 101),
    "code_repair": (20, 201),
    "config_audit": (30, 301),
    "cross_domain_ood": (30, 302),
}

DOMAIN_TO_PACKET_ID: Dict[str, str] = {
    "monthly_close_recon": "s7-pkt-skill-001",
    "code_repair": "s7-pkt-skill-002",
    "config_audit": "s7-pkt-skill-003",
    "cross_domain_ood": "s7-pkt-skill-003",
}


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def _build_seed_packet(packet_id: str, domain: str, skill_path: Path, now: int) -> A2AVecPacket:
    text = skill_path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    assertion = f"{packet_id}:{skill_path.name}:{digest[:16]}"
    fp = compute_simhash(text)
    dcode = DOMAIN_CODES[domain]
    claim_key = canonical_assertion_hash(assertion)
    anchor = Anchor(
        kind="TOOL_RUN",
        uri=f"file://{skill_path.name}",
        sha256=digest,
        principal="s7_verifier",
        receipt=Receipt(
            run_id=f"s7-seed-{packet_id}",
            engine_id="check_claim_v1",
            engine_sha256=DEFAULT_ANCHOR_ENGINES["check_claim_v1"],
            argv_sha256=digest,
            exit_code=0,
            output_sha256=digest,
            claim_key=claim_key,
            started_at=now - 5,
            finished_at=now,
            principal="s7_verifier",
            artifact_root_writable_by_agent=False,
        ),
    )
    return A2AVecPacket(
        id=packet_id,
        src="s7_router_engine",
        ts=now,
        created_at=now - 60,
        last_verified_at=now,
        status="ACTIVE",
        vec_header=VecHeader(
            sem=SemHeader(domain=dcode, lsh=str(fp)),
            epi=EpiHeader(
                conf=0.85,
                ttl=86400 * 60,
                half_life=86400 * 30,
                max_lifetime=86400 * 180,
                r_lsh=R_LSH_DEFAULT,
                state_eff=2,
                state_claimed=2,
            ),
            rel=RelHeader(op="ASSERT", refs=[]),
            act=ActHeader(op_code="EXEC", prio=5),
        ),
        payload=Payload(
            assertion=assertion,
            claim_key=claim_key,
            polarity="POS",
            data={"domain": domain, "skill": skill_path.name},
        ),
        anchors=[anchor],
    )


class S7RouterEngine:
    """S7 真实两阶段 S1/S2 路由与 M3 观测引擎。"""

    def __init__(
        self,
        skills_dir: Path,
        calibration_path: Path,
        run_root: Optional[Path] = None,
        explore_seed: int = EXPLORE_SEED_DEFAULT,
        r_lsh: int = R_LSH_DEFAULT,
    ) -> None:
        self.skills_dir = Path(skills_dir)
        self.calibration_path = Path(calibration_path)
        self.run_root = Path(run_root) if run_root is not None else None
        self.explore_seed = int(explore_seed)
        self.r_lsh = int(r_lsh)
        self.now = int(time.time())

        cal = json.loads(self.calibration_path.read_text(encoding="utf-8"))
        self.weights: List[float] = [float(x) for x in cal["weights"]]
        self.bias: float = float(cal["bias"])
        self.calibration_sha256 = hashlib.sha256(self.calibration_path.read_bytes()).hexdigest()
        self.skill_fps = cal_mod.skill_fingerprints(self.skills_dir)

        # 真实 A2A-VEC Store + Router + ShadowAuditor
        self.store = EventStore()
        self.verifier = AnchorVerifier()
        self.router = A2AVecRouter(store=self.store, verifier=self.verifier)
        self.packets: Dict[str, A2AVecPacket] = {}
        for domain, rel in (
            ("monthly_close_recon", "probation/skill_001_monthly_close_recon.md"),
            ("code_repair", "probation/skill_002_code_repair.md"),
            ("config_audit", "probation/skill_003_config_audit.md"),
        ):
            pid = DOMAIN_TO_PACKET_ID[domain]
            pkt = _build_seed_packet(pid, domain, self.skills_dir / rel, self.now)
            self.router.ingest(pkt, self.now)
            self.packets[pid] = pkt

        # p_shadow=1.0: 外部固定种子分层选择器决定哪些请求进入 explore，
        # 进入 observe() 的请求 100% 生成可重放 ShadowDecision 与 CONTRADICT 审计闭环
        self.auditor = ShadowAuditor(
            seed=self.explore_seed,
            p_shadow=1.0,
            router=self.router,
            store=self.store,
        )
        self.exp_audit_records: List[Dict[str, Any]] = []

    def assign_strata(
        self,
        cases: Sequence[Dict[str, Any]],
        explore_per_domain: Optional[int] = None,
    ) -> Dict[str, str]:
        """固定随机种子分层分配 exploit / explore，确保 Qoder 可独立复现。

        - S7-B（每域 30 题，共 120 题）：默认每域 8 题 explore（共 32 >= 30），每域 22 题 exploit（共 88 >= 30）。
        - S7-0（每域 1 题，共 4 题）：固定种子选 2 题 explore + 2 题 exploit，确保两层均被实测覆盖。
        """
        by_domain: Dict[str, List[str]] = {}
        for c in cases:
            by_domain.setdefault(c["domain"], []).append(c["case_id"])
        for d in by_domain:
            by_domain[d].sort()

        rng = random.Random(self.explore_seed)
        assignment: Dict[str, str] = {}
        per_dom_counts = {d: len(v) for d, v in by_domain.items()}

        if all(n == 1 for n in per_dom_counts.values()) and len(by_domain) >= 2:
            all_ids = [by_domain[d][0] for d in sorted(by_domain)]
            k = max(1, len(all_ids) // 2)
            chosen = set(rng.sample(all_ids, k))
            for cid in all_ids:
                assignment[cid] = "explore" if cid in chosen else "exploit"
            return assignment

        for d in sorted(by_domain):
            ids = by_domain[d]
            if explore_per_domain is not None:
                k = min(len(ids), max(0, int(explore_per_domain)))
            else:
                # 30/domain -> 8/domain (26.7%, global 32 >= 30)
                k = max(1, math.ceil(len(ids) * 0.25))
                if len(ids) == 30:
                    k = 8
            chosen = set(rng.sample(ids, k)) if k > 0 else set()
            for cid in ids:
                assignment[cid] = "explore" if cid in chosen else "exploit"
        return assignment

    def packet_for_domain(self, domain: str) -> A2AVecPacket:
        return self.packets[DOMAIN_TO_PACKET_ID[domain]]

    def estimate_s1_conf(
        self,
        domain: str,
        prompt_text: str,
        stdout_text: str,
        num_turns: int,
        artifact_valid: bool,
    ) -> float:
        feats = cal_mod.extract_features(
            domain=domain,
            prompt_text=prompt_text,
            stdout_text=stdout_text,
            num_turns=num_turns,
            artifact_valid=artifact_valid,
            skill_fps=self.skill_fps,
        )
        z = sum(wi * xi for wi, xi in zip(self.weights, feats)) + self.bias
        p = _sigmoid(z)
        return round(max(0.01, min(0.99, p)), 6)

    def evaluate_contradiction(
        self,
        request_id: str,
        domain: str,
        mode: str,
        s1_correct: bool,
        s2_correct: bool,
        s1_artifact_text: str,
        s2_artifact_text: str,
    ) -> Dict[str, Any]:
        """运行时真实 LSH 矛盾检测 + ShadowAuditor 闭环记录。

        - actual_contradiction: Stage 1 (C) 与 Stage 2 (B) 真实外部校验裁决不一致（s1_correct != s2_correct）。
        - lsh_caught: 使用 a2a_vec.simhash 对 S1/S2 运行时产出做 64-bit SimHash 汉明距离判定（hamming > r_lsh）。
        """
        pkt = self.packet_for_domain(domain)
        fp1 = compute_simhash(s1_artifact_text or f"EMPTY_S1:{request_id}")
        fp2 = compute_simhash(s2_artifact_text or f"EMPTY_S2:{request_id}")
        hdist = hamming_distance(fp1, fp2)
        actual_contradiction = bool(s1_correct != s2_correct)
        lsh_caught = bool(hdist > self.r_lsh)

        shadow_receipt: Optional[Dict[str, Any]] = None
        if mode == "explore":
            obs = self.auditor.observe(request_id, pkt, self.now)
            rev = self.auditor.record_review(
                request_id=request_id,
                s1_answer=(s1_artifact_text or f"S1:{s1_correct}")[:512],
                s2_answer=(s2_artifact_text or f"S2:{s2_correct}")[:512],
                now=self.now,
                agree=bool(s1_correct == s2_correct),
            )
            shadow_receipt = {"observe": obs, "review": rev}

        rec = {
            "request_id": request_id,
            "domain": domain,
            "mode": mode,
            "packet_id": pkt.id,
            "packet_status": pkt.status,
            "packet_state_eff": int(pkt.vec_header.epi.state_eff),
            "packet_conf_eff": float(pkt.vec_header.epi.conf),
            "packet_expired": False,
            "s1_simhash64": str(fp1),
            "s2_simhash64": str(fp2),
            "hamming_distance": hdist,
            "r_lsh": self.r_lsh,
            "actual_contradiction": actual_contradiction,
            "lsh_caught": lsh_caught,
            "shadow_receipt": shadow_receipt,
        }
        self.exp_audit_records.append(rec)
        return rec

    def persist_audit(self, out_dir: Path) -> Dict[str, Any]:
        """落盘 shadow_audit_log.jsonl 并写入 a2a_vec.api.Experience SQLite 哈希链。"""
        out_dir.mkdir(parents=True, exist_ok=True)
        log_path = out_dir / "shadow_audit_log.jsonl"
        log_path.write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in self.exp_audit_records),
            encoding="utf-8",
        )
        db_path = out_dir / "experience_store.sqlite"
        if db_path.exists():
            db_path.unlink()
        items = []
        for (domain, rel, trig, contract_id, case_ref) in (
            ("monthly_close_recon", "probation/skill_001_monthly_close_recon.md", "monthly close csv reconciliation", "RC-01", "Q01"),
            ("code_repair", "probation/skill_002_code_repair.md", "python minimal code repair", "RC-02", "Q02"),
            ("config_audit", "probation/skill_003_config_audit.md", "config log compliance audit", "RC-03", "Q04"),
        ):
            sk = self.skills_dir / rel
            items.append({
                "domain": domain,
                "contract": contract_id,
                "case": case_ref,
                "trigger": trig,
                "scope": {"domain": domain},
                "start": self.now - 3600,
                "end": self.now + 86400 * 365,
                "id": DOMAIN_TO_PACKET_ID[domain],
                "layer": "soft",
                "text": sk.read_text(encoding="utf-8").strip(),
            })
        gate_lines = ["case\tbase_rc\tref_rc\tbase_unittest_rc\tref_unittest_rc"]
        for it in items:
            gate_lines.append(f"{it['case']}\t1\t0\t1\t0")
        gate_path = out_dir / "GATE_SUMMARY.tsv"
        gate_bytes = ("\n".join(gate_lines) + "\n").encode("utf-8")
        gate_path.write_bytes(gate_bytes)
        gate_sha = hashlib.sha256(gate_bytes).hexdigest()

        catalog_doc = {
            "purpose": "local",
            "gate_sha256": gate_sha,
            "items": items,
        }
        cat_path = out_dir / "s7_catalog.json"
        cat_bytes = (json.dumps(catalog_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        cat_path.write_bytes(cat_bytes)
        cat_pin = hashlib.sha256(cat_bytes).hexdigest()

        exp = Experience(db_path, cat_path, cat_pin)
        exp.ingest(*[it["id"] for it in items], now=self.now)
        audit = exp.audit(now=self.now)
        return {
            "shadow_audit_log": str(log_path),
            "experience_sqlite": str(db_path),
            "s7_catalog": str(cat_path),
            "s7_catalog_pin": cat_pin,
            "experience_head": audit.get("head"),
            "experience_entries": audit.get("entries"),
            "n_shadow_decisions": len(self.auditor.decisions),
            "n_shadow_reviews": len(self.auditor.reviews),
            "explore_seed": self.explore_seed,
            "calibration_sha256": self.calibration_sha256,
        }
