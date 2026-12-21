"""Local evaluation middleware, revision 1.1.0.

Direct Python writers are trusted supervisors. Default MCP proposals are
unverified and contribute zero passes. No untrusted MCP client may promote
an item with its own self-rating. The router packet is an internal projection
of supervisor claims, not a signature or proof of external verification.
Use a new database. Old records have no unambiguous replay semantics.
"""
from __future__ import annotations

import copy
import hashlib
import math
import re
import threading
from functools import wraps
from a2a_vec.hard_rule.store_lock import (GENESIS_SHA256, LockedChainStore,
                                            _unique, _invalid_number)
from a2a_vec import __version__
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
DEFAULT_MAX_RESUMES = 2
_ALLOWED_PRECONDITION_OPS = frozenset({"eq", "ne", "in", "not_in", "gt", "ge", "lt", "le", "intervals_touch"})
_ALLOWED_ATTRIBUTIONS = frozenset({"EXPERIENCE_DEFECT", "EXECUTION_TRANSIENT", "PRECONDITION_GAP"})
_ALLOWED_REVIEW_VERDICTS = frozenset({"REVOKE", "RESUME_TO_PROBATION"})


def _is_finite_number(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def _validate_precondition(precondition: Any) -> Optional[Dict[str, Any]]:
    if precondition is None:
        return None
    if type(precondition) is not dict:
        raise MiddlewareError("INVALID_PRECONDITION", "precondition must be a dict")
    if set(precondition) - {"required_fields", "predicates"}:
        raise MiddlewareError("INVALID_PRECONDITION", "unexpected keys in precondition")
    req_raw = precondition.get("required_fields", [])
    preds_raw = precondition.get("predicates", [])
    if type(req_raw) is not list or type(preds_raw) is not list:
        raise MiddlewareError("INVALID_PRECONDITION", "required_fields and predicates must be lists")
    req_fields: List[str] = []
    seen_req = set()
    for f in req_raw:
        _text("required_field", f)
        if f in seen_req:
            raise MiddlewareError("INVALID_PRECONDITION", f"duplicate required_field: {f}")
        seen_req.add(f)
        req_fields.append(f)
    preds: List[Dict[str, Any]] = []
    for idx, pr in enumerate(preds_raw):
        if type(pr) is not dict:
            raise MiddlewareError("INVALID_PRECONDITION", f"predicate[{idx}] must be a dict")
        op = pr.get("op")
        field = pr.get("field")
        if type(op) is not str or op not in _ALLOWED_PRECONDITION_OPS:
            raise MiddlewareError("INVALID_PRECONDITION_OP", repr(op))
        _text("predicate.field", field)
        if op == "intervals_touch":
            if set(pr) - {"op", "field"}:
                raise MiddlewareError("INVALID_PRECONDITION", f"predicate[{idx}] unexpected keys")
            preds.append({"op": op, "field": field})
        else:
            if set(pr) - {"op", "field", "value"} or "value" not in pr:
                raise MiddlewareError("INVALID_PRECONDITION", f"predicate[{idx}] requires field and value")
            val = pr["value"]
            if op in ("in", "not_in"):
                if type(val) is not list or not all(
                    v is None or type(v) in (str, bool) or _is_finite_number(v) for v in val
                ):
                    raise MiddlewareError("INVALID_PRECONDITION", f"predicate[{idx}] value must be list of primitives")
            elif op in ("gt", "ge", "lt", "le"):
                if not _is_finite_number(val):
                    raise MiddlewareError("INVALID_PRECONDITION", f"predicate[{idx}] numeric value required")
            else:
                if not (val is None or type(val) in (str, bool) or _is_finite_number(val)):
                    raise MiddlewareError("INVALID_PRECONDITION", f"predicate[{idx}] primitive value required")
            preds.append({"op": op, "field": field, "value": copy.deepcopy(val)})
    return {"required_fields": req_fields, "predicates": preds}


def _evaluate_precondition(precondition: Optional[Dict[str, Any]], context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if precondition is None:
        return {"status": "NOT_REQUIRED", "missing_fields": [], "failed_predicates": []}
    if context is None:
        missing = list(precondition.get("required_fields", []))
        if not missing:
            missing = sorted({p["field"] for p in precondition.get("predicates", [])})
        return {"status": "MISSING_CONTEXT", "missing_fields": missing or ["context"], "failed_predicates": []}
    missing_fields: List[str] = []
    for f in precondition.get("required_fields", []):
        if f not in context or context[f] is None:
            missing_fields.append(f)
    if missing_fields:
        return {"status": "MISSING_CONTEXT", "missing_fields": missing_fields, "failed_predicates": []}
    failed: List[str] = []
    for idx, pr in enumerate(precondition.get("predicates", [])):
        op = pr.get("op")
        field = pr.get("field")
        if field not in context or context[field] is None:
            missing_fields.append(field)
            continue
        actual = context[field]
        if op not in _ALLOWED_PRECONDITION_OPS:
            failed.append(f"{idx}:unknown_op:{op}")
            continue
        if op == "intervals_touch":
            if type(actual) not in (list, tuple) or len(actual) < 2:
                failed.append(f"{idx}:{field}:intervals_touch:invalid_shape")
                continue
            parsed = []
            iv_missing = False
            iv_bad = False
            for j, iv in enumerate(actual):
                if type(iv) not in (list, tuple) or len(iv) != 2:
                    iv_bad = True
                    break
                s, e = iv[0], iv[1]
                if s is None:
                    missing_fields.append(f"{field}[{j}].start")
                    iv_missing = True
                if e is None:
                    missing_fields.append(f"{field}[{j}].end")
                    iv_missing = True
                if iv_missing:
                    continue
                if not (_is_finite_number(s) and _is_finite_number(e)) or s >= e:
                    iv_bad = True
                    break
                parsed.append((float(s), float(e)))
            if iv_missing:
                continue
            if iv_bad:
                failed.append(f"{idx}:{field}:intervals_touch:invalid_interval")
                continue
            parsed.sort(key=lambda x: (x[0], x[1]))
            if not all(parsed[j][1] == parsed[j + 1][0] for j in range(len(parsed) - 1)):
                failed.append(f"{idx}:{field}:intervals_touch")
        elif op == "eq":
            exp = pr["value"]
            ok = (type(actual) is bool and type(exp) is bool and actual == exp) or (
                _is_finite_number(actual) and _is_finite_number(exp) and float(actual) == float(exp)
            ) or (type(actual) is type(exp) and actual == exp)
            if not ok:
                failed.append(f"{idx}:{field}:eq")
        elif op == "ne":
            exp = pr["value"]
            same = (type(actual) is bool and type(exp) is bool and actual == exp) or (
                _is_finite_number(actual) and _is_finite_number(exp) and float(actual) == float(exp)
            ) or (type(actual) is type(exp) and actual == exp)
            if same:
                failed.append(f"{idx}:{field}:ne")
        elif op in ("in", "not_in"):
            exp_list = pr["value"]
            present = any(
                (type(actual) is bool and type(v) is bool and actual == v)
                or (_is_finite_number(actual) and _is_finite_number(v) and float(actual) == float(v))
                or (type(actual) is type(v) and actual == v)
                for v in exp_list
            )
            if (op == "in" and not present) or (op == "not_in" and present):
                failed.append(f"{idx}:{field}:{op}")
        elif op in ("gt", "ge", "lt", "le"):
            exp = pr["value"]
            if not (_is_finite_number(actual) and _is_finite_number(exp)):
                failed.append(f"{idx}:{field}:{op}:type_mismatch")
                continue
            a, b = float(actual), float(exp)
            ok = (a > b) if op == "gt" else ((a >= b) if op == "ge" else ((a < b) if op == "lt" else (a <= b)))
            if not ok:
                failed.append(f"{idx}:{field}:{op}")
    if missing_fields:
        return {"status": "MISSING_CONTEXT", "missing_fields": missing_fields, "failed_predicates": []}
    if failed:
        return {"status": "FAILED", "missing_fields": [], "failed_predicates": failed}
    return {"status": "PASSED", "missing_fields": [], "failed_predicates": []}


def _domain_code(domain: str) -> Tuple[int, int]:
    h = hashlib.sha256(domain.encode("utf-8")).digest()
    return (10 + (h[0] % 80), 100 + (int.from_bytes(h[1:3], "big") % 800))


def _routing_lsh(domain: str, task_class: str) -> str:
    return str(compute_simhash(f"domain:{domain} class:{task_class}"))


class MiddlewareError(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


def _text(name, value, size=256):
    if type(value) is not str or not value.strip() or value != value.strip() or len(value)>size:
        raise MiddlewareError("INVALID_TEXT", name)
    value.encode("utf-8")
    if size==256 and any(ord(c)<32 for c in value):
        raise MiddlewareError("INVALID_IDENTIFIER", name)


def _reading(fn):
    @wraps(fn)
    def read(self, *args, **kwargs):
        with self._mutex:
            self._sync()
            return fn(self, *args, **kwargs)
    return read


def _writing(fn):
    @wraps(fn)
    def write(self, *args, **kwargs):
        with self._mutex:
            self._sync()
            # Compute against a private replay. No live state is published before
            # the transaction commits. A concurrent writer invalidates the head.
            draft = copy.copy(self)
            draft._restore(self._records)
            draft._staged = []
            result = fn(draft, *args, **kwargs)
            if draft._staged:
                saved = self.chain.append_many(draft._staged, expected_head=self._head)
                self._restore(self._records + tuple(saved))
            return result
    return write


class AutonomousExperienceMiddleware:
    """Small, trusted local stores. Every read verifies the complete chain."""

    def __init__(self, db_path: Path, min_passes_for_core: int = DEFAULT_MIN_PASSES_FOR_CORE,
                 r_lsh: int = DEFAULT_R_LSH, seed: int = 20261219,
                 *, expected_head: Optional[str] = None,
                 pause_on_first_conflict: bool = False,
                 max_resumes: int = DEFAULT_MAX_RESUMES) -> None:
        if type(min_passes_for_core) is not int or min_passes_for_core < 2:
            raise MiddlewareError("MIN_PASSES_MUST_BE_AT_LEAST_TWO")
        if type(r_lsh) is not int or not 2 <= r_lsh <= 64 or type(seed) is not int:
            raise MiddlewareError("INVALID_ROUTING_PARAMETERS")
        if type(pause_on_first_conflict) is not bool:
            raise MiddlewareError("INVALID_PAUSE_FLAG")
        if type(max_resumes) is not int or not 0 <= max_resumes <= 10:
            raise MiddlewareError("INVALID_MAX_RESUMES")
        self.db_path = Path(db_path)
        self.min_passes_for_core, self.r_lsh, self.seed = min_passes_for_core, r_lsh, seed
        self.pause_on_first_conflict = pause_on_first_conflict
        self.max_resumes = max_resumes
        self._policy = dict(
            schema="audit-v1.1.0",
            passes=min_passes_for_core,
            radius=r_lsh,
            seed=seed,
            pause_on_first_conflict=pause_on_first_conflict,
            max_resumes=max_resumes,
        )
        self._mutex = threading.RLock()
        self.chain = open_store(self.db_path)
        self._restore(self.chain.verify(expected_head=expected_head))

    def _sync(self):
        records = self.chain.verify()
        n = len(self._records)
        if len(records)<n or (n and records[n-1].entry_sha256 != self._head):
            raise MiddlewareError("LEDGER_ROLLBACK_OR_REPLACEMENT")
        if len(records)>n:
            fresh = copy.copy(self)
            fresh._restore(records)
            self.__dict__.update(fresh.__dict__)

    def _restore(self, records):
        self._records = records
        self._head = records[-1].entry_sha256 if records else GENESIS_SHA256
        self._seen = {}
        self.anchor_engines = dict(DEFAULT_ANCHOR_ENGINES)
        self.store = EventStore()
        self.verifier = AnchorVerifier(anchor_engines=self.anchor_engines)
        self.router = A2AVecRouter(store=self.store, verifier=self.verifier)
        self.auditor = ShadowAuditor(seed=self.seed, p_shadow=1.0, router=self.router, store=self.store)
        self.items, self.packets = {}, {}
        self._replay_from_chain(records)

    def _now(self, now):
        if now is None:
            return int(time.time())
        if type(now) is not int or not 0 <= now <= 253402300799:
            raise MiddlewareError("INVALID_TIME")
        return now

    def _append_chain(self, event):
        event["policy"] = self._policy
        self._staged.append(event)
        return LockedChainStore.make_records(self._records, self._staged)[-1].entry_sha256

    def _register_core_packet(self, item: Dict[str, Any], now: int) -> A2AVecPacket:
        item_id = item["item_id"]
        existing = self.packets.get(item_id)
        if existing is not None:
            existing.status = "ACTIVE"
            existing.last_verified_at = now
            existing.vec_header.epi.conf = 0.85
            existing.vec_header.epi.r_lsh = self.r_lsh
            return existing
        domain = item["domain"]
        task_class = item["task_class"]
        skill_text = item["skill_text"]
        digest = hashlib.sha256(skill_text.encode("utf-8")).hexdigest()
        # Each local binding is scoped by item. A later proposal must not
        # overwrite a built-in engine or a different item's verification context.
        engine_id = "projection_" + hashlib.sha256(item_id.encode()).hexdigest()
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
        result = self.router.ingest(pkt, now)
        if result["status"] != "INGESTED_OK" or pkt.vec_header.epi.state_eff < 2:
            raise MiddlewareError("UNVERIFIED_ROUTER_INGEST", result["status"])
        self.packets[item_id] = pkt
        return pkt

    def _replay_from_chain(self, records) -> None:
        for rec in records:
            ev = rec.payload
            if ev.get("policy") != self._policy:
                raise MiddlewareError("INCOMPATIBLE_LEDGER", "use a fresh store with matching policy")
            kind = ev.get("event")
            if kind not in {"PROPOSE","VERIFY_PASS","PROMOTE_TO_CORE","CONFLICT_PENALTY","AUTO_RETIRE","REVIEW_PAUSED"}:
                raise MiddlewareError("UNRECOGNIZED_EVENT")
            if kind == "PROPOSE":
                self._seen[(ev["item_id"], ev["source_run_id"])] = "PROPOSAL"
            elif kind == "REVIEW_PAUSED":
                key = (ev["item_id"], "review:" + ev["review_id"])
                if key in self._seen:
                    raise MiddlewareError("DUPLICATE_EVIDENCE")
                self._seen[key] = ev["review_digest"]
            elif "feedback" in ev:
                key = (ev["item_id"], ev["request_id"])
                if key in self._seen:
                    raise MiddlewareError("DUPLICATE_EVIDENCE")
                self._seen[key] = ev["feedback"]
            if kind == "PROPOSE":
                self.items[ev["item_id"]] = {
                    "item_id": ev["item_id"],
                    "domain": ev["domain"],
                    "task_class": ev["task_class"],
                    "skill_text": ev["skill_text"],
                    "precondition": copy.deepcopy(ev.get("precondition")),
                    "checker_engine_id": ev["checker_engine_id"],
                    "checker_sha256": ev["checker_sha256"],
                    "stage": "PROBATION",
                    "verified_passes": ev["initial_passes"],
                    "proposal_source": ev["source"],
                    "engine_digest_source": ev["engine_digest_source"],
                    "conflicts": 0,
                    "resume_count": 0,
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
                        pkt.vec_header.epi.conf = float(ev["base_after"])
                        pkt.vec_header.epi.r_lsh = int(ev["r_lsh_after"])
                    if ev.get("paused") is True:
                        it["stage"] = "PAUSED"
                        it["paused_reason"] = ev.get("paused_reason", "PAUSE_ON_FIRST_CONFLICT")
                        it["history"].append("PAUSED_ON_CONFLICT")
                        if pkt is not None:
                            pkt.status = "FROZEN"
            elif kind == "AUTO_RETIRE":
                it = self.items.get(ev["item_id"])
                if it:
                    it["stage"] = "REVOKED"
                    it["conf_eff"] = ev["conf_after"]
                    it["retired_reason"] = ev["reason"]
                    it["conflicts"] = ev["conflicts"]
                    it["updated_at"] = ev["ts"]
                    it["history"].append(kind)
                    pkt = self.packets.get(ev["item_id"])
                    if pkt is not None:
                        pkt.status = "REVOKED"
                        pkt.vec_header.epi.conf = float(ev["conf_after"])
            elif kind == "REVIEW_PAUSED":
                it = self.items.get(ev["item_id"])
                if it:
                    it["updated_at"] = ev["ts"]
                    it["last_review"] = {
                        "review_id": ev["review_id"],
                        "attribution": ev["attribution"],
                        "verdict": ev["verdict"],
                        "evidence_summary": ev["evidence_summary"],
                        "action": ev["action"],
                        "ts": ev["ts"],
                    }
                    pkt = self.packets.get(ev["item_id"])
                    if ev["action"] == "RESUMED_TO_PROBATION":
                        it["stage"] = "PROBATION"
                        it["verified_passes"] = 0
                        it["resume_count"] = int(ev["resume_count"])
                        it["paused_reason"] = None
                        it["history"].append("RESUMED_TO_PROBATION")
                        if pkt is not None:
                            pkt.status = "FROZEN"
                    else:
                        it["stage"] = "REVOKED"
                        it["retired_reason"] = ev["reason"]
                        it["history"].append("REVOKED_BY_REVIEW")
                        if pkt is not None:
                            pkt.status = "REVOKED"

    @_writing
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
        *, supervisor_verified: bool = True,
        precondition: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Only direct host attestations count toward promotion. A proposed text is supplied by the caller."""
        if type(verifier_rc) is not int or verifier_rc != 0:
            raise MiddlewareError("PROPOSE_REJECTED_VERIFIER_RC", f"verifier_rc={verifier_rc!r} != 0")
        for field, value in (("item_id",item_id),("domain",domain),("task_class",task_class),
                             ("source_run_id",source_run_id),("checker_engine_id",checker_engine_id)):
            _text(field, value)
        if type(supervisor_verified) is not bool:
            raise MiddlewareError("INVALID_SUPERVISOR_FLAG")
        if type(skill_text) is not str or len(skill_text)>32768:
            raise MiddlewareError("INVALID_SKILL")
        if checker_engine_id in DEFAULT_ANCHOR_ENGINES:
            raise MiddlewareError("RESERVED_ENGINE")
        if checker_sha256 is not None and (type(checker_sha256) is not str or not re.fullmatch("[0-9a-f]{64}",checker_sha256)):
            raise MiddlewareError("INVALID_CHECKER_SHA256")
        if not item_id or item_id in self.items:
            raise MiddlewareError("ITEM_ID_INVALID_OR_EXISTS", str(item_id))
        if not skill_text or not skill_text.strip():
            raise MiddlewareError("SKILL_TEXT_EMPTY")
        norm_precond = _validate_precondition(precondition)

        ts = self._now(now)
        csha = checker_sha256 or hashlib.sha256(f"{checker_engine_id}:{source_run_id}".encode("utf-8")).hexdigest()
        ev = {
            "event": "PROPOSE",
            "initial_passes": int(supervisor_verified),
            "source": "trusted_host" if supervisor_verified else "pending_client",
            "engine_digest_source": "host_supplied" if checker_sha256 else "local_placeholder",
            "item_id": item_id,
            "domain": domain,
            "task_class": task_class,
            "skill_text": skill_text.strip(),
            "precondition": norm_precond,
            "source_run_id": source_run_id,
            "verifier_rc": 0 if supervisor_verified else None,
            "checker_engine_id": checker_engine_id,
            "checker_sha256": csha,
            "ts": ts,
        }
        entry_sha = self._append_chain(ev)
        return {"item_id": item_id, "stage": "PROBATION", "verified_passes": ev["initial_passes"], "entry_sha256": entry_sha}

    @_reading
    def route(
        self,
        domain: str,
        task_class: str,
        prompt_text: str = "",
        now: Optional[int] = None,
        *, context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """两阶段实时路由：先精确检索活跃 CORE 候选，再执行 fail-closed 前置条件门控。"""
        ts = self._now(now)
        _text("domain",domain)
        _text("task_class",task_class)
        if type(prompt_text) is not str:
            raise MiddlewareError("INVALID_PROMPT")
        if context is not None and type(context) is not dict:
            raise MiddlewareError("INVALID_CONTEXT")
        dcode = _domain_code(domain)
        qlsh = _routing_lsh(domain, task_class)
        hits = self.router.query(dcode, qlsh, ts)
        eligible = []
        for pkt in hits:
            it = self.items.get(pkt.id)
            if not it or it["stage"] != "CORE":
                continue
            if (it["domain"],it["task_class"]) != (domain,task_class):
                continue
            if ts < it["updated_at"] or pkt.vec_header.epi.state_eff < 2:
                continue
            if pkt.status != "ACTIVE" or is_dead(pkt, ts):
                continue
            eligible.append((pkt, it))
        if len(eligible) == 1:
            pkt, it = eligible[0]
            conf_now = round(
                float(effective_conf(pkt.vec_header.epi.conf, ts, pkt.last_verified_at, pkt.vec_header.epi.half_life)),
                6,
            )
            pc = _evaluate_precondition(it.get("precondition"), context)
            if pc["status"] in ("MISSING_CONTEXT", "FAILED"):
                return {
                    "decision": "SYSTEM2_FALLBACK",
                    "reason": "MISSING_CONTEXT" if pc["status"] == "MISSING_CONTEXT" else "PRECONDITION_NOT_MET",
                    "matched": False,
                    "candidate_retrieved": True,
                    "candidate_item_id": pkt.id,
                    "precondition_status": pc["status"],
                    "missing_fields": pc["missing_fields"],
                    "failed_predicates": pc["failed_predicates"],
                    "item_id": None,
                    "stage": None,
                    "conf_eff": None,
                    "r_lsh": None,
                    "skill_text": None,
                }
            return {
                "decision": "EXPLOIT_S1_BYPASS",
                "matched": True,
                "candidate_retrieved": True,
                "candidate_item_id": pkt.id,
                "precondition_status": pc["status"],
                "missing_fields": [],
                "failed_predicates": [],
                "item_id": pkt.id,
                "stage": it["stage"],
                "conf_eff": conf_now,
                "r_lsh": int(pkt.vec_header.epi.r_lsh),
                "skill_text": it["skill_text"],
                "use": "suggestion_only",
                "authority": "trusted_host_feedback",
            }
        return {
            "decision": "SYSTEM2_FALLBACK",
            "reason": "AMBIGUOUS_CORE" if eligible else "NO_ELIGIBLE_CORE",
            "matched": False,
            "candidate_retrieved": bool(eligible),
            "candidate_item_id": None,
            "precondition_status": "NOT_APPLICABLE",
            "missing_fields": [],
            "failed_predicates": [],
            "item_id": None,
            "stage": None,
            "conf_eff": None,
            "r_lsh": None,
            "skill_text": None,
        }

    @_writing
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
        _text("item_id",item_id)
        _text("request_id",request_id)
        if type(s1_correct) is not bool or (s2_correct is not None and type(s2_correct) is not bool):
            raise MiddlewareError("BOOLEAN_REQUIRED")
        if type(s1_output) is not str or type(s2_output) is not str:
            raise MiddlewareError("TEXT_OUTPUT_REQUIRED")
        feedback = hashlib.sha256(json.dumps([s1_correct,s2_correct,s1_output,s2_output],
                                                separators=(",",":")).encode()).hexdigest()
        it = self.items.get(item_id)
        if it is None:
            raise MiddlewareError("ITEM_NOT_FOUND", item_id)
        previous = self._seen.get((item_id, request_id))
        if previous is not None:
            if previous != feedback:
                raise MiddlewareError("EVIDENCE_ID_REUSE")
            return dict(item_id=item_id,stage=it["stage"],action="DUPLICATE_IGNORED",
                        verified_passes=it["verified_passes"])
        if it["stage"] == "REVOKED":
            return {"item_id": item_id, "stage": "REVOKED", "action": "ALREADY_REVOKED"}
        if it["stage"] == "PAUSED":
            return {"item_id": item_id, "stage": "PAUSED", "action": "ALREADY_PAUSED"}

        ts = self._now(now)
        if ts < it["updated_at"]:
            raise MiddlewareError("NON_MONOTONIC_FEEDBACK")
        if it["stage"]=="CORE" and is_dead(self.packets[item_id], ts):
            raise MiddlewareError("EXPIRED_REQUIRES_NEW_ITEM")
        conflict = not s1_correct or s2_correct is False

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
                        "conflicts": it["conflicts"],
                        "feedback": feedback,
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
                    "feedback": feedback,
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
                    "feedback": feedback,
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
        will_retire = conf_after < DEAD_CONF_THRESHOLD or is_dead(pkt, ts)
        will_pause = (not will_retire) and self.pause_on_first_conflict
        csha = self._append_chain(
            {
                "event": "CONFLICT_PENALTY",
                "base_after": float(pkt.vec_header.epi.conf),
                "feedback": feedback,
                "item_id": item_id,
                "request_id": request_id,
                "conflicts": it["conflicts"],
                "conf_after": conf_after,
                "r_lsh_after": r_lsh_after,
                "paused": will_pause,
                "paused_reason": "PAUSE_ON_FIRST_CONFLICT" if will_pause else None,
                "ts": ts,
            }
        )

        # Auto freeze & retire once below dead threshold (conf_eff < 0.30) or is_dead()
        if will_retire:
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
                    "conflicts": it["conflicts"],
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

        if will_pause:
            pkt.status = "FROZEN"
            it["stage"] = "PAUSED"
            it["paused_reason"] = "PAUSE_ON_FIRST_CONFLICT"
            it["history"].append("PAUSED_ON_CONFLICT")
            return {
                "item_id": item_id,
                "stage": "PAUSED",
                "action": "PAUSED_ON_CONFLICT",
                "conf_eff": conf_after,
                "r_lsh": r_lsh_after,
                "entry_sha256": csha,
            }

        return {
            "item_id": item_id,
            "stage": "CORE",
            "action": "CONFLICT_PENALIZED",
            "conf_eff": conf_after,
            "r_lsh": r_lsh_after,
            "entry_sha256": csha,
        }

    @_writing
    def review_paused_item(
        self,
        item_id: str,
        review_id: str,
        attribution: str,
        verdict: str,
        evidence_summary: str,
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        """受控复核暂停条目：仅 trusted_writer 可调用，支持幂等去重、归因分流与回观察期重验。"""
        _text("item_id", item_id)
        _text("review_id", review_id)
        if type(evidence_summary) is not str or not evidence_summary.strip() or len(evidence_summary) > 4096:
            raise MiddlewareError("INVALID_EVIDENCE_SUMMARY")
        if type(attribution) is not str or attribution not in _ALLOWED_ATTRIBUTIONS:
            raise MiddlewareError("INVALID_ATTRIBUTION", repr(attribution))
        if type(verdict) is not str or verdict not in _ALLOWED_REVIEW_VERDICTS:
            raise MiddlewareError("INVALID_REVIEW_VERDICT", repr(verdict))
        if verdict == "RESUME_TO_PROBATION" and attribution != "EXECUTION_TRANSIENT":
            raise MiddlewareError("INVALID_ATTRIBUTION_VERDICT", f"{attribution} cannot resume")
        it = self.items.get(item_id)
        if it is None:
            raise MiddlewareError("ITEM_NOT_FOUND", item_id)
        review_digest = hashlib.sha256(
            json.dumps([attribution, verdict, evidence_summary.strip()], separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        key = (item_id, "review:" + review_id)
        prev = self._seen.get(key)
        if prev is not None:
            if prev != review_digest:
                raise MiddlewareError("CONFLICTING_REVIEW_ID", review_id)
            return {
                "item_id": item_id,
                "stage": it["stage"],
                "action": "DUPLICATE_REVIEW_IGNORED",
                "resume_count": int(it.get("resume_count", 0)),
            }
        if it["stage"] != "PAUSED":
            raise MiddlewareError("ITEM_NOT_PAUSED", it["stage"])
        ts = self._now(now)
        if ts < it["updated_at"]:
            raise MiddlewareError("NON_MONOTONIC_FEEDBACK")

        current_resumes = int(it.get("resume_count", 0))
        if verdict == "RESUME_TO_PROBATION" and current_resumes < self.max_resumes:
            new_resumes = current_resumes + 1
            action = "RESUMED_TO_PROBATION"
            reason = f"REVIEW_RESUMED:{attribution}"
            it["stage"] = "PROBATION"
            it["verified_passes"] = 0
            it["resume_count"] = new_resumes
            it["paused_reason"] = None
            it["updated_at"] = ts
            it["history"].append("RESUMED_TO_PROBATION")
            pkt = self.packets.get(item_id)
            if pkt is not None:
                pkt.status = "FROZEN"
        else:
            new_resumes = current_resumes
            if verdict == "RESUME_TO_PROBATION":
                action = "REVOKED_MAX_RESUMES_EXCEEDED"
                reason = f"MAX_RESUMES_EXCEEDED:{self.max_resumes}"
            else:
                action = "REVOKED_BY_REVIEW"
                reason = f"REVIEW_REVOKED:{attribution}"
            it["stage"] = "REVOKED"
            it["retired_reason"] = reason
            it["updated_at"] = ts
            it["history"].append("REVOKED_BY_REVIEW")
            pkt = self.packets.get(item_id)
            if pkt is not None:
                pkt.status = "REVOKED"

        ev = {
            "event": "REVIEW_PAUSED",
            "item_id": item_id,
            "review_id": review_id,
            "review_digest": review_digest,
            "attribution": attribution,
            "verdict": verdict,
            "evidence_summary": evidence_summary.strip(),
            "action": action,
            "reason": reason,
            "resume_count": new_resumes,
            "ts": ts,
        }
        sha = self._append_chain(ev)
        return {
            "item_id": item_id,
            "stage": it["stage"],
            "action": action,
            "reason": reason,
            "resume_count": new_resumes,
            "entry_sha256": sha,
        }

    def _state(self,it,now):
        if it["stage"] == "CORE" and is_dead(self.packets[it["item_id"]],now):
            return "EXPIRED"
        return it["stage"]

    @_reading
    def lifecycle_status(self, item_id: str, now: Optional[int]=None):
        _text("item_id",item_id)
        it=self.items.get(item_id)
        if it is None:
            raise MiddlewareError("ITEM_NOT_FOUND",item_id)
        result=copy.deepcopy({k:v for k,v in it.items() if k != "skill_text"})
        ts=self._now(now)
        result["stage"]=self._state(it,ts)
        if it["stage"]=="CORE":
            pkt=self.packets[item_id]
            epi=pkt.vec_header.epi
            result["conf_eff"]=round(effective_conf(epi.conf,ts,pkt.last_verified_at,epi.half_life),6)
        return result

    @_reading
    def audit(self, now: Optional[int] = None) -> Dict[str, Any]:
        ts=self._now(now)
        records = self._records
        head_hex = records[-1].entry_sha256 if records else ("0" * 64)
        counts = {"PROBATION": 0, "CORE": 0, "REVOKED": 0}
        for it in self.items.values():
            stage=self._state(it,ts)
            counts[stage] = counts.get(stage, 0) + 1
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
                    "stage": self._state(v,ts),
                    "verified_passes": v["verified_passes"],
                    "conflicts": v["conflicts"],
                    "conf_eff": (round(effective_conf(self.packets[k].vec_header.epi.conf,ts,
                        self.packets[k].last_verified_at,self.packets[k].vec_header.epi.half_life),6)
                        if v["stage"]=="CORE" else v["conf_eff"]),
                    "r_lsh": v["r_lsh"],
                    "proposal_source": v["proposal_source"],
                    "engine_digest_source": v["engine_digest_source"],
                    "history": list(v["history"]),
                }
                for k, v in sorted(self.items.items())
            },
        }


MCP_TOOLS = [
    {
        "name": "experience_propose",
        "description": "Submit a candidate to probation. Default MCP proposals carry zero verified passes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "domain": {"type": "string"},
                "task_class": {"type": "string"},
                "skill_text": {"type": "string"},
                "source_run_id": {"type": "string"},
                "verifier_rc": {"type": "integer"},
                "precondition": {"type": "object"},
            },
            "required": ["item_id", "domain", "task_class", "skill_text", "source_run_id", "verifier_rc"],
        },
    },
    {
        "name": "experience_route",
        "description": "Route a request through A2AVecRouter against active CORE skills with optional precondition context.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "domain": {"type": "string"},
                "task_class": {"type": "string"},
                "prompt_text": {"type": "string"},
                "context": {"type": "object"},
            },
            "required": ["domain", "task_class"],
        },
    },
    {
        "name": "experience_review_paused",
        "description": "Only on an explicitly trusted supervisor transport. Review a PAUSED item to revoke or resume to PROBATION.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "review_id": {"type": "string"},
                "attribution": {"type": "string"},
                "verdict": {"type": "string"},
                "evidence_summary": {"type": "string"},
            },
            "required": ["item_id", "review_id", "attribution", "verdict", "evidence_summary"],
        },
    },
    {
        "name": "experience_record_outcome",
        "description": "Only on an explicitly trusted supervisor transport. Record a distinct, externally verified outcome.",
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


for tool in MCP_TOOLS:
    tool["inputSchema"]["additionalProperties"]=False


def _arguments(name, args):
    schema=next((t["inputSchema"] for t in MCP_TOOLS if t["name"]==name), None)
    if not schema or type(args) is not dict:
        raise MiddlewareError("INVALID_TOOL_OR_ARGUMENTS")
    if set(args)-set(schema["properties"]) or set(schema.get("required",()))-set(args):
        raise MiddlewareError("UNEXPECTED_OR_MISSING_FIELD")
    types={"string":str,"integer":int,"boolean":bool,"object":dict}
    for k,v in args.items():
        if type(v) is not types[schema["properties"][k]["type"]]:
            raise MiddlewareError("INVALID_ARGUMENT_TYPE",k)


def run_mcp_stdio(db_path: Path, *, trusted_writer=False, expected_head=None, pause_on_first_conflict=False) -> None:
    """UTF-8 JSON lines with optional legacy Content-Length input compatibility."""
    mw = AutonomousExperienceMiddleware(
        db_path,
        expected_head=expected_head,
        pause_on_first_conflict=pause_on_first_conflict,
    )

    def write_resp(obj: Dict[str, Any]) -> None:
        sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=True,allow_nan=False) + "\n").encode("utf-8"))
        sys.stdout.flush()

    stream = sys.stdin.buffer
    while True:
        line = stream.readline(1048577)
        if not line:
            break
        if len(line)>1048576:
            write_resp({"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Frame too large"}})
            return
        raw = line.strip()
        if not raw:
            continue
        try:
            if raw.lower().startswith(b"content-length:"):
                length = int(raw.split(b":", 1)[1].strip())
                if not 0 <= length <= 1048576:
                    raise ValueError("invalid length")
                while True:
                    hdr = stream.readline(8193)
                    if len(hdr)>8192:
                        raise ValueError("header too long")
                    if not hdr or not hdr.strip():
                        break
                raw = stream.read(length)
                if len(raw) != length:
                    raise ValueError("incomplete frame")
            req = json.loads(raw.decode("utf-8"),object_pairs_hook=_unique,parse_constant=_invalid_number)
        except (ValueError, OverflowError, RecursionError):
            write_resp({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if (type(req) is not dict or req.get("jsonrpc")!="2.0" or type(req.get("method")) is not str
                or ("id" in req and type(req["id"]) not in (int,str))):
            write_resp({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}})
            continue
        req_id = req.get("id")
        if req_id is None:
            continue
        method = req["method"]
        params = req.get("params",{})
        if type(params) is not dict:
            write_resp({"jsonrpc":"2.0","id":req_id,"error":{"code":-32602,"message":"Invalid params"}})
            continue

        if method == "ping":
            write_resp({"jsonrpc":"2.0","id":req_id,"result":{}})
        elif method == "initialize":
            write_resp(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "a2a-vec-experience-mcp", "version": __version__},
                    },
                }
            )
        elif method == "tools/list":
            write_resp({"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}})
        elif method == "tools/call":
            tname = params.get("name")
            args = params.get("arguments",{})
            try:
                _arguments(tname,args)
                if tname == "experience_propose":
                    res = mw.propose(**args,supervisor_verified=trusted_writer)
                elif tname == "experience_route":
                    res = mw.route(**args)
                elif tname == "experience_record_outcome":
                    if not trusted_writer:
                        raise MiddlewareError("HOST_VERIFICATION_REQUIRED")
                    res = mw.record_outcome(**args)
                elif tname == "experience_review_paused":
                    if not trusted_writer:
                        raise MiddlewareError("HOST_VERIFICATION_REQUIRED")
                    res = mw.review_paused_item(**args)
                elif tname == "experience_audit":
                    res = mw.audit()
                elif tname == "experience_lifecycle_status":
                    res = mw.lifecycle_status(args["item_id"])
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
    ap.add_argument("--trusted-writer", action="store_true", help="ONLY for a trusted supervisor, never a model-facing pipe")
    ap.add_argument("--head", help="externally stored current checkpoint, verified at startup")
    ap.add_argument("--pause-on-first-conflict", action="store_true", help="Pause a CORE skill immediately on first confirmed conflict")
    args=ap.parse_args()
    run_mcp_stdio(
        args.db,
        trusted_writer=args.trusted_writer,
        expected_head=args.head,
        pause_on_first_conflict=args.pause_on_first_conflict,
    )


if __name__ == "__main__":
    _cli_main()
