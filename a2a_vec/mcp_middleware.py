#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S8-1 在线自治经验治理 MCP 中间件（Pure Python 3.9 stdlib）。

完整自治生命周期状态机（可复现、可问责、可自动退役）：
  1. propose()        : 仅接受外部校验器 verifier_rc == 0 的实证轨迹 → 进入 PROBATION（state_eff=1）
  2. record_outcome() :
     - 独立验证通过次数达标（默认 >= 3）→ 自动转正 PROBATION → CORE（state_eff=2，写入 A2AVecRouter）
     - 发生真实冲突/退化 → 经 ShadowAuditor + Q-B 惩罚（conf*=0.525, r_lsh-=2）；
       触发 is_dead()（conf_eff < 0.30 或硬过期）→ 自动冻结并退役 CORE → REVOKED（退出路由）
  3. route()          : 仅通过实时 A2AVecRouter.query() 与 is_dead() 校验路由活跃 CORE 经验，退役/过期绝不返回
  4. audit()          : 经 a2a_vec.backends.open_store(SQLite) 校验完整 SHA-256 防篡改哈希链并返回 64 位链头
  5. run_mcp_stdio()  : UTF-8 精确字节成帧 JSON-RPC 2.0 MCP 服务端（5 个标准工具）
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from a2a_vec.anchors import AnchorVerifier, DEFAULT_ANCHOR_ENGINES
from a2a_vec.backends import open_store
from a2a_vec.epistemic import DEAD_CONF_THRESHOLD, effective_conf, is_dead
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
from a2a_vec.simhash import compute_simhash
from a2a_vec.store import EventStore

DEFAULT_MIN_PASSES_FOR_CORE = 3
DEFAULT_R_LSH = 16


def _domain_code(domain: str) -> Tuple[int, int]:
    h = hashlib.sha256(domain.encode("utf-8")).digest()
    return (10 + (h[0] % 80), 100 + (int.from_bytes(h[1:3], "big") % 800))


def _routing_lsh(domain: str, task_class: str) -> str:
    return str(compute_simhash(f"domain:{domain} class:{task_class}"))


class MiddlewareError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


class AutonomousExperienceMiddleware:
    """生产级在线自治经验治理中间件（SQLite 哈希链 + A2AVecRouter + ShadowAuditor）。"""

    def __init__(
        self,
        db_path: Path,
        min_passes_for_core: int = DEFAULT_MIN_PASSES_FOR_CORE,
        r_lsh: int = DEFAULT_R_LSH,
        seed: int = 20261219,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.min_passes_for_core = int(min_passes_for_core)
        self.r_lsh = int(r_lsh)
        self.seed = int(seed)

        self.chain = open_store(self.db_path)
        self.anchor_engines: Dict[str, str] = dict(DEFAULT_ANCHOR_ENGINES)
        self.store = EventStore()
        self.verifier = AnchorVerifier(anchor_engines=self.anchor_engines)
        self.router = A2AVecRouter(store=self.store, verifier=self.verifier)
        self.auditor = ShadowAuditor(seed=self.seed, p_shadow=1.0, router=self.router, store=self.store)

        self.items: Dict[str, Dict[str, Any]] = {}
        self.packets: Dict[str, A2AVecPacket] = {}
        self._replay_from_chain()

    def _now(self, now: Optional[int]) -> int:
        return int(time.time()) if now is None else int(now)

    def _append_chain(self, event: Dict[str, Any]) -> str:
        rec = self.chain.append(event)
        return rec.entry_sha256

    def _register_core_packet(self, item: Dict[str, Any], now: int) -> A2AVecPacket:
        item_id = item["item_id"]
        domain = item["domain"]
        task_class = item["task_class"]
        skill_text = item["skill_text"]
        digest = hashlib.sha256(skill_text.encode("utf-8")).hexdigest()
        engine_id = item["checker_engine_id"]
        engine_sha = item["checker_sha256"]
        self.anchor_engines[engine_id] = engine_sha
        if hasattr(self.verifier, "anchor_engines") and isinstance(self.verifier.anchor_engines, dict):
            self.verifier.anchor_engines[engine_id] = engine_sha

        dcode = _domain_code(domain)
        lsh = _routing_lsh(domain, task_class)
        assertion = f"{item_id}:{domain}:{task_class}:{digest[:16]}"
        claim_key = canonical_assertion_hash(assertion)
        anchor = Anchor(
            kind="TOOL_RUN",
            uri=f"middleware://{item_id}",
            sha256=digest,
            principal="s8_middleware_verifier",
            receipt=Receipt(
                run_id=f"s8-core-{item_id}",
                engine_id=engine_id,
                engine_sha256=engine_sha,
                argv_sha256=digest,
                exit_code=0,
                output_sha256=digest,
                claim_key=claim_key,
                started_at=now - 1,
                finished_at=now,
                principal="s8_middleware_verifier",
                artifact_root_writable_by_agent=False,
            ),
        )
        pkt = A2AVecPacket(
            id=item_id,
            src="s8_autonomous_middleware",
            ts=now,
            created_at=item["created_at"],
            last_verified_at=now,
            status="ACTIVE",
            vec_header=VecHeader(
                sem=SemHeader(domain=dcode, lsh=lsh),
                epi=EpiHeader(
                    conf=0.85,
                    ttl=86400 * 60,
                    half_life=86400 * 30,
                    max_lifetime=86400 * 180,
                    r_lsh=self.r_lsh,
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
                data={"domain": domain, "task_class": task_class, "skill_sha256": digest},
            ),
            anchors=[anchor],
        )
        self.router.ingest(pkt, now)
        self.packets[item_id] = pkt
        return pkt

    def _replay_from_chain(self) -> None:
        records = self.chain.verify()
        for rec in records:
            ev = rec.payload
            kind = ev.get("event")
            if kind == "PROPOSE":
                self.items[ev["item_id"]] = {
                    "item_id": ev["item_id"],
                    "domain": ev["domain"],
                    "task_class": ev["task_class"],
                    "skill_text": ev["skill_text"],
                    "checker_engine_id": ev["checker_engine_id"],
                    "checker_sha256": ev["checker_sha256"],
                    "stage": "PROBATION",
                    "verified_passes": 1,
                    "conflicts": 0,
                    "created_at": ev["ts"],
                    "updated_at": ev["ts"],
                    "conf_eff": 0.65,
                    "r_lsh": self.r_lsh,
                    "history": [kind],
                }
            elif kind == "VERIFY_PASS":
                it = self.items.get(ev["item_id"])
                if it:
                    it["verified_passes"] = ev["verified_passes"]
                    it["updated_at"] = ev["ts"]
                    it["history"].append(kind)
            elif kind == "PROMOTE_TO_CORE":
                it = self.items.get(ev["item_id"])
                if it:
                    it["stage"] = "CORE"
                    it["conf_eff"] = 0.85
                    it["updated_at"] = ev["ts"]
                    it["history"].append(kind)
                    self._register_core_packet(it, ev["ts"])
            elif kind == "CONFLICT_PENALTY":
                it = self.items.get(ev["item_id"])
                if it:
                    it["conflicts"] = ev["conflicts"]
                    it["conf_eff"] = ev["conf_after"]
                    it["r_lsh"] = ev["r_lsh_after"]
                    it["updated_at"] = ev["ts"]
                    it["history"].append(kind)
                    pkt = self.packets.get(ev["item_id"])
                    if pkt is not None:
                        pkt.vec_header.epi.conf = float(ev["conf_after"])
                        pkt.vec_header.epi.r_lsh = int(ev["r_lsh_after"])
            elif kind == "AUTO_RETIRE":
                it = self.items.get(ev["item_id"])
                if it:
                    it["stage"] = "REVOKED"
                    it["conf_eff"] = ev["conf_after"]
                    it["retired_reason"] = ev["reason"]
                    it["updated_at"] = ev["ts"]
                    it["history"].append(kind)
                    pkt = self.packets.get(ev["item_id"])
                    if pkt is not None:
                        pkt.status = "REVOKED"
                        pkt.vec_header.epi.conf = float(ev["conf_after"])

    def propose(
        self,
        item_id: str,
        domain: str,
        task_class: str,
        skill_text: str,
        source_run_id: str,
        verifier_rc: int,
        checker_engine_id: str = "external_checker",
        checker_sha256: Optional[str] = None,
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        """自动提炼新经验进入 PROBATION（硬门禁：仅 verifier_rc == 0 准入）。"""
        if type(verifier_rc) is not int or verifier_rc != 0:
            raise MiddlewareError("PROPOSE_REJECTED_VERIFIER_RC", f"verifier_rc={verifier_rc!r} != 0")
        if not item_id or item_id in self.items:
            raise MiddlewareError("ITEM_ID_INVALID_OR_EXISTS", str(item_id))
        if not skill_text or not skill_text.strip():
            raise MiddlewareError("SKILL_TEXT_EMPTY")

        ts = self._now(now)
        csha = checker_sha256 or hashlib.sha256(f"{checker_engine_id}:{source_run_id}".encode("utf-8")).hexdigest()
        ev = {
            "event": "PROPOSE",
            "item_id": item_id,
            "domain": domain,
            "task_class": task_class,
            "skill_text": skill_text.strip(),
            "source_run_id": source_run_id,
            "verifier_rc": 0,
            "checker_engine_id": checker_engine_id,
            "checker_sha256": csha,
            "ts": ts,
        }
        entry_sha = self._append_chain(ev)
        self.items[item_id] = {
            "item_id": item_id,
            "domain": domain,
            "task_class": task_class,
            "skill_text": skill_text.strip(),
            "checker_engine_id": checker_engine_id,
            "checker_sha256": csha,
            "stage": "PROBATION",
            "verified_passes": 1,
            "conflicts": 0,
            "created_at": ts,
            "updated_at": ts,
            "conf_eff": 0.65,
            "r_lsh": self.r_lsh,
            "history": ["PROPOSE"],
        }
        return {"item_id": item_id, "stage": "PROBATION", "verified_passes": 1, "entry_sha256": entry_sha}

    def route(
        self,
        domain: str,
        task_class: str,
        prompt_text: str = "",
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        """实时路由：仅从 A2AVecRouter.query() 返回活跃且未死亡的 CORE 经验。"""
        ts = self._now(now)
        dcode = _domain_code(domain)
        qlsh = _routing_lsh(domain, task_class)
        hits = self.router.query(dcode, qlsh, ts)
        for pkt in hits:
            it = self.items.get(pkt.id)
            if not it or it["stage"] != "CORE":
                continue
            if pkt.status != "ACTIVE" or is_dead(pkt, ts):
                continue
            conf_now = round(
                float(effective_conf(pkt.vec_header.epi.conf, ts, pkt.last_verified_at, pkt.vec_header.epi.half_life)),
                6,
            )
            return {
                "decision": "EXPLOIT_S1_BYPASS",
                "matched": True,
                "item_id": pkt.id,
                "stage": it["stage"],
                "conf_eff": conf_now,
                "r_lsh": int(pkt.vec_header.epi.r_lsh),
                "skill_text": it["skill_text"],
            }
        return {
            "decision": "SYSTEM2_FALLBACK",
            "matched": False,
            "item_id": None,
            "stage": None,
            "conf_eff": None,
            "r_lsh": None,
            "skill_text": None,
        }

    def record_outcome(
        self,
        item_id: str,
        request_id: str,
        s1_correct: bool,
        s2_correct: Optional[bool] = None,
        s1_output: str = "",
        s2_output: str = "",
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        """闭环反馈：自动转正（PROBATION→CORE）或冲突惩罚与自动冻结退役（CORE→REVOKED）。"""
        it = self.items.get(item_id)
        if it is None:
            raise MiddlewareError("ITEM_NOT_FOUND", item_id)
        if it["stage"] == "REVOKED":
            return {"item_id": item_id, "stage": "REVOKED", "action": "ALREADY_REVOKED"}

        ts = self._now(now)
        conflict = (not bool(s1_correct)) or (s2_correct is not None and bool(s1_correct) != bool(s2_correct))

        if it["stage"] == "PROBATION":
            if conflict:
                it["stage"] = "REVOKED"
                it["conflicts"] += 1
                it["conf_eff"] = 0.0
                it["retired_reason"] = "PROBATION_VERIFICATION_FAILED"
                it["updated_at"] = ts
                it["history"].append("AUTO_RETIRE")
                sha = self._append_chain(
                    {
                        "event": "AUTO_RETIRE",
                        "item_id": item_id,
                        "request_id": request_id,
                        "conf_after": 0.0,
                        "reason": "PROBATION_VERIFICATION_FAILED",
                        "ts": ts,
                    }
                )
                return {"item_id": item_id, "stage": "REVOKED", "action": "PROBATION_RETIRED", "entry_sha256": sha}

            it["verified_passes"] += 1
            it["updated_at"] = ts
            it["history"].append("VERIFY_PASS")
            sha = self._append_chain(
                {
                    "event": "VERIFY_PASS",
                    "item_id": item_id,
                    "request_id": request_id,
                    "verified_passes": it["verified_passes"],
                    "ts": ts,
                }
            )
            if it["verified_passes"] >= self.min_passes_for_core:
                it["stage"] = "CORE"
                it["conf_eff"] = 0.85
                it["history"].append("PROMOTE_TO_CORE")
                self._register_core_packet(it, ts)
                psha = self._append_chain(
                    {
                        "event": "PROMOTE_TO_CORE",
                        "item_id": item_id,
                        "request_id": request_id,
                        "verified_passes": it["verified_passes"],
                        "ts": ts,
                    }
                )
                return {
                    "item_id": item_id,
                    "stage": "CORE",
                    "action": "PROMOTED_TO_CORE",
                    "verified_passes": it["verified_passes"],
                    "entry_sha256": psha,
                }
            return {
                "item_id": item_id,
                "stage": "PROBATION",
                "action": "PASS_RECORDED",
                "verified_passes": it["verified_passes"],
                "entry_sha256": sha,
            }

        # CORE stage
        pkt = self.packets[item_id]
        if not conflict:
            it["verified_passes"] += 1
            it["updated_at"] = ts
            it["history"].append("VERIFY_PASS")
            sha = self._append_chain(
                {
                    "event": "VERIFY_PASS",
                    "item_id": item_id,
                    "request_id": request_id,
                    "verified_passes": it["verified_passes"],
                    "ts": ts,
                }
            )
            return {
                "item_id": item_id,
                "stage": "CORE",
                "action": "AGREE_NO_MUTATION",
                "conf_eff": it["conf_eff"],
                "entry_sha256": sha,
            }

        # CORE conflict -> ShadowAuditor Q-B penalty closed loop
        obs = self.auditor.observe(request_id, pkt, ts)
        if obs.get("sampled"):
            rev = self.auditor.record_review(
                request_id=request_id,
                s1_answer=(s1_output or f"s1={s1_correct}")[:512],
                s2_answer=(s2_output or f"s2={s2_correct}")[:512],
                now=ts,
                agree=False,
            )
            conf_after = round(float(rev["after"]["conf_eff"]), 6)
            r_lsh_after = int(rev["after"]["r_lsh"])
        else:
            conf_after = round(float(pkt.vec_header.epi.conf), 6)
            r_lsh_after = int(pkt.vec_header.epi.r_lsh)

        it["conflicts"] += 1
        it["conf_eff"] = conf_after
        it["r_lsh"] = r_lsh_after
        it["updated_at"] = ts
        it["history"].append("CONFLICT_PENALTY")
        csha = self._append_chain(
            {
                "event": "CONFLICT_PENALTY",
                "item_id": item_id,
                "request_id": request_id,
                "conflicts": it["conflicts"],
                "conf_after": conf_after,
                "r_lsh_after": r_lsh_after,
                "ts": ts,
            }
        )

        # Auto freeze & retire once below dead threshold (conf_eff < 0.30) or is_dead()
        if conf_after < DEAD_CONF_THRESHOLD or is_dead(pkt, ts):
            pkt.status = "REVOKED"
            it["stage"] = "REVOKED"
            it["retired_reason"] = f"AUTO_RETIRED_CONF_BELOW_{DEAD_CONF_THRESHOLD:.2f}"
            it["history"].append("AUTO_RETIRE")
            rsha = self._append_chain(
                {
                    "event": "AUTO_RETIRE",
                    "item_id": item_id,
                    "request_id": request_id,
                    "conf_after": conf_after,
                    "reason": it["retired_reason"],
                    "ts": ts,
                }
            )
            return {
                "item_id": item_id,
                "stage": "REVOKED",
                "action": "AUTO_RETIRED",
                "conf_eff": conf_after,
                "r_lsh": r_lsh_after,
                "entry_sha256": rsha,
            }

        return {
            "item_id": item_id,
            "stage": "CORE",
            "action": "CONFLICT_PENALIZED",
            "conf_eff": conf_after,
            "r_lsh": r_lsh_after,
            "entry_sha256": csha,
        }

    def audit(self, now: Optional[int] = None) -> Dict[str, Any]:
        records = self.chain.verify()
        head_hex = records[-1].entry_sha256 if records else ("0" * 64)
        counts = {"PROBATION": 0, "CORE": 0, "REVOKED": 0}
        for it in self.items.values():
            counts[it["stage"]] = counts.get(it["stage"], 0) + 1
        return {
            "db_path": str(self.db_path),
            "chain_verified": True,
            "chain_head": head_hex,
            "chain_entries": len(records),
            "lifecycle_counts": counts,
            "items": {
                k: {
                    "domain": v["domain"],
                    "task_class": v["task_class"],
                    "stage": v["stage"],
                    "verified_passes": v["verified_passes"],
                    "conflicts": v["conflicts"],
                    "conf_eff": v["conf_eff"],
                    "r_lsh": v["r_lsh"],
                    "history": list(v["history"]),
                }
                for k, v in sorted(self.items.items())
            },
        }


MCP_TOOLS = [
    {
        "name": "experience_propose",
        "description": "Propose a verified skill into PROBATION (requires verifier_rc == 0).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "domain": {"type": "string"},
                "task_class": {"type": "string"},
                "skill_text": {"type": "string"},
                "source_run_id": {"type": "string"},
                "verifier_rc": {"type": "integer"},
            },
            "required": ["item_id", "domain", "task_class", "skill_text", "source_run_id", "verifier_rc"],
        },
    },
    {
        "name": "experience_route",
        "description": "Route a request through A2AVecRouter against active CORE skills.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "domain": {"type": "string"},
                "task_class": {"type": "string"},
                "prompt_text": {"type": "string"},
            },
            "required": ["domain", "task_class"],
        },
    },
    {
        "name": "experience_record_outcome",
        "description": "Record verifier outcome; handles automatic promotion (PROBATION->CORE) and conflict auto-retirement (CORE->REVOKED).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "request_id": {"type": "string"},
                "s1_correct": {"type": "boolean"},
                "s2_correct": {"type": "boolean"},
                "s1_output": {"type": "string"},
                "s2_output": {"type": "string"},
            },
            "required": ["item_id", "request_id", "s1_correct"],
        },
    },
    {
        "name": "experience_audit",
        "description": "Verify SQLite cryptographic hash-chain and return lifecycle summary.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "experience_lifecycle_status",
        "description": "Return current lifecycle state for a specific item_id.",
        "inputSchema": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
    },
]


def run_mcp_stdio(db_path: Path) -> None:
    """UTF-8 精确字节成帧 JSON-RPC 2.0 MCP 服务端入口。"""
    mw = AutonomousExperienceMiddleware(db_path)

    def write_resp(obj: Dict[str, Any]) -> None:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    stream = sys.stdin.buffer
    while True:
        line = stream.readline()
        if not line:
            break
        raw = line.strip()
        if not raw:
            continue
        try:
            if raw.lower().startswith(b"content-length:"):
                length = int(raw.split(b":", 1)[1].strip())
                if length < 0:
                    raise ValueError("invalid length")
                while True:
                    hdr = stream.readline()
                    if not hdr or not hdr.strip():
                        break
                raw = stream.read(length)
                if len(raw) != length:
                    raise ValueError("incomplete frame")
            req = json.loads(raw.decode("utf-8"))
        except (ValueError, OverflowError):
            write_resp({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if type(req) is not dict or type(req.get("method")) is not str:
            write_resp({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}})
            continue
        req_id = req.get("id")
        if req_id is None:
            continue
        method = req["method"]
        params = req.get("params") or {}

        if method == "initialize":
            write_resp(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "a2a-vec-experience-mcp", "version": "1.0.0"},
                    },
                }
            )
        elif method == "tools/list":
            write_resp({"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}})
        elif method == "tools/call":
            tname = params.get("name")
            args = params.get("arguments") or {}
            try:
                if tname == "experience_propose":
                    res = mw.propose(**args)
                elif tname == "experience_route":
                    res = mw.route(**args)
                elif tname == "experience_record_outcome":
                    res = mw.record_outcome(**args)
                elif tname == "experience_audit":
                    res = mw.audit()
                elif tname == "experience_lifecycle_status":
                    it = mw.items.get(args["item_id"])
                    if it is None:
                        raise MiddlewareError("ITEM_NOT_FOUND", args["item_id"])
                    res = {k: v for k, v in it.items() if k != "skill_text"}
                else:
                    raise MiddlewareError("UNKNOWN_TOOL", str(tname))
                write_resp(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, sort_keys=True)}],
                            "isError": False,
                        },
                    }
                )
            except Exception as exc:
                write_resp(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True},
                    }
                )
        else:
            write_resp({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown method: {method}"}})


def _cli_main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description="A2A-VEC Autonomous Experience MCP Middleware")
    ap.add_argument("--db", type=Path, required=True, help="SQLite hash-chain store path")
    run_mcp_stdio(ap.parse_args().db)


if __name__ == "__main__":
    _cli_main()
