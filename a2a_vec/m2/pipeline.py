#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A2A-VEC M2: five-stage intuition distillation pipeline.

Stages (in order):
  1. state<2 hard gate  -- pure reasoning is never distilled; a state>=2 node
     must carry a non-MODEL anchor with a successful receipt.
  2. trajectory slicing -- CoT/tool log -> DERIVE nodes + refs DAG.
  3. empirical truth gate -- every node in the kept DAG must pass stage 1;
     a node whose refs contain an unverified/failed node is rejected.
  4. path collapse      -- reverse-prune dead-ends (outcome=fail) and all
     descendants that depend on them.
  5. R_lsh/TTL calibration + atomization -- emit CONSTRAINT packets with
     per-domain r_lsh from calibration.json.

Stdlib only; no pydantic/numpy. Python 3.9 compatible.
"""
import hashlib
import json

from typing import Any, Dict, List, Optional, Tuple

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

HARD_ANCHOR_KINDS = ("TOOL_RUN", "API_MEASURE", "COMPILER")
DEFAULT_DOMAIN = (12, 405)
DEFAULT_R_LSH = 10                 # schema default; never used as a profile shortcut
DEFAULT_TTL = 86400
DEFAULT_PROFILE = "recall"


class GateReject(Exception):
    """A node is not eligible for distillation."""


def _anchors(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(node.get("anchors") or [])


def _verified(anchor):
    rc = (anchor.get("receipt") or {}).get("exit_code")
    return anchor.get("kind") in HARD_ANCHOR_KINDS and type(rc) is int and rc == 0


def check_state(node: Dict[str, Any]) -> None:
    state = node.get("state_eff", 0)
    if type(state) is not int or state < 2:
        raise GateReject("STATE_LT_2")
    if not any(map(_verified, _anchors(node))):
        raise GateReject("NO_HARD_ANCHOR")


def _order(nodes):
    # Kahn's algorithm. Repeated references count as parallel edges.
    users = {k: [] for k in nodes}
    degree = {key: len(n["refs"]) for key, n in nodes.items()}
    ready = [k for k in nodes if not degree[k]]
    for key, n in nodes.items():
        for r in n["refs"]:
            if r not in users:
                raise ValueError("ref %s of %s does not exist" % (r, key))
            users[r].append(key)
    for key in ready:
        for user in users[key]:
            degree[user] -= 1
            if not degree[user]:
                ready.append(user)
    if len(ready) != len(nodes):
        raise ValueError("refs DAG cycle at %s" % next(k for k in nodes if degree[k]))
    return ready


def _slice(steps):
    """Stage 2: build DERIVE nodes and a refs DAG; reject unknown/cyclic refs."""
    nodes: Dict[str, Dict[str, Any]] = {}
    for s in steps:
        nid = str(s["id"])
        if nid in nodes:
            raise ValueError("duplicate node id: %s" % nid)
        nodes[nid] = {
            "id": nid,
            "kind": s.get("kind", "claim"),          # claim | tool | observed
            "text": s.get("text", ""),
            "state_eff": s.get("state_eff", 0),
            "anchors": _anchors(s),
            "refs": [str(r) for r in (s.get("refs") or [])],
            "outcome": s.get("outcome", "ok"),        # ok | fail
            "domain": tuple(s.get("domain", DEFAULT_DOMAIN)),
            "claim_key": s.get("claim_key"),
            "conf": float(s.get("conf", 0.9)),
            "temporary": bool(s.get("temporary", s.get("kind", "claim") == "claim")),
        }
    order = _order(nodes)
    referenced = {r for n in nodes.values() for r in n["refs"]}
    roots = sorted(k for k, n in nodes.items() if not n["refs"])
    return {"nodes": nodes, "roots": roots, "leaves": sorted(nodes.keys() - referenced)}, order


def slice_trajectory(steps):
    return _slice(steps)[0]


def _external(node):
    return any(a.get("external", True) is True and _verified(a) for a in node["anchors"])


def truth_gate(dag: Dict[str, Any], *, _topo=None) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """Stage 3: apply the hard gate to every node; reject nodes with bad refs."""
    nodes = dag["nodes"]
    accepted: Dict[str, Any] = {}
    rejected: List[Dict[str, str]] = []
    external = {}
    for key in _topo if _topo is not None else _order(nodes):
        node = nodes[key]
        external[key] = _external(node) or any(external[r] for r in node["refs"])
    for nid in sorted(nodes):
        n = nodes[nid]
        if n["outcome"] == "fail":
            rejected.append({"id": nid, "reason": "DEAD_END"})
            continue
        try:
            check_state(n)
        except GateReject as e:
            rejected.append({"id": nid, "reason": str(e)})
            continue
        bad_refs = [r for r in n["refs"]
                    if nodes[r]["outcome"] == "fail"
                    or type(nodes[r]["state_eff"]) is not int or nodes[r]["state_eff"] < 2]
        if bad_refs:
            rejected.append({"id": nid, "reason": "UNVERIFIED_REF:" + ",".join(bad_refs)})
            continue
        # Qoder M2-b: a closed DERIVE chain whose anchors are all internal to
        # that same chain is self-supporting even when every node has a hard
        # anchor.  Require at least one anchor independent of the closure.
        if not external[nid]:
            rejected.append({"id": nid, "reason": "CLOSURE_NO_EXTERNAL_ANCHOR"})
            continue
        accepted[nid] = n
    return accepted, rejected


def closure_has_external_anchor(nid: str, nodes: Dict[str, Any]) -> bool:
    """True iff the node+ancestor closure contains an external hard anchor.

    `external` defaults to True for TOOL_RUN/API_MEASURE/COMPILER for backward
    compatibility; a producer that wants to model a self-supporting internal
    chain sets `external: false` on those anchors.
    """
    seen = set()
    stack = [nid]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        n = nodes.get(cur)
        if n is None:
            continue
        if _external(n):
            return True
        stack.extend(n["refs"])
    return False


def effective_dedup_radius(candidate_recall_r: int, dedup_merge_r: int) -> int:
    """DEDUP safety: never merge wider than either the candidate recall radius
    or the autonomous-merge radius.  Regression: min(16,10)==10."""
    return int(min(int(candidate_recall_r), int(dedup_merge_r)))


def collapse(dag: Dict[str, Any], accepted: Dict[str, Any], *, _topo=None) -> Tuple[Dict[str, Any], List[str]]:
    """Stage 4: reverse-prune dead-ends and nodes depending on them."""
    nodes = dag["nodes"]
    keep: Dict[str, Any] = {}
    for nid in _topo if _topo is not None else _order(nodes):
        n = accepted.get(nid)
        if n and n["outcome"] != "fail" and all(r in keep for r in n["refs"]):
            keep[nid] = n
    keep = {key: accepted[key] for key in accepted if key in keep}
    pruned = sorted(set(nodes) - set(keep))
    return keep, pruned


def _calibration(path):
    if not path:
        return {"per_domain": {}, "profiles": {}, "default_profile": DEFAULT_PROFILE,
                "global": {"recommended_r_lsh": DEFAULT_R_LSH}}, None
    with open(path, "rb") as f:
        data = f.read()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def load_calibration(path: Optional[str]) -> Dict[str, Any]:
    return _calibration(path)[0]


def r_for_domain(calib: Dict[str, Any], domain: Tuple[int, int],
                 profile: Optional[str] = None) -> int:
    """Read the effective radius from the named profile only.

    calibration.json is the single numeric source.  There is deliberately no
    numeric literal fallback for 16/10: an unknown profile is an error, so a
    typo cannot silently select a radius.
    """
    profiles = calib.get("profiles") or {}
    name = profile or calib.get("default_profile") or DEFAULT_PROFILE
    if profiles:
        if name not in profiles:
            raise ValueError("unknown calibration profile: %s" % name)
        return int(max(0, min(64, int(profiles[name]["r_lsh"]))))
    # legacy calibration without profiles: explicit global value only
    g = calib.get("global", {}).get("recommended_r_lsh", DEFAULT_R_LSH)
    return int(max(0, min(64, int(g))))


def calibration_fingerprint(path: Optional[str]) -> Optional[str]:
    return _calibration(path)[1]


def _to_anchor(a: Dict[str, Any]) -> Anchor:
    r = a.get("receipt") or {}
    rec = None
    if r:
        rec = Receipt(
            run_id=r.get("run_id", "run_m2"),
            engine_id=r.get("engine_id", "engine"),
            engine_sha256=r.get("engine_sha256", "sha"),
            argv_sha256=r.get("argv_sha256", "argv"),
            exit_code=int(r.get("exit_code", 0)),
            output_sha256=r.get("output_sha256", "out"),
            claim_key=r.get("claim_key", "claim"),
            started_at=int(r.get("started_at", 0)),
            finished_at=int(r.get("finished_at", 1)),
            principal=r.get("principal", "default_principal"),
            artifact_root_writable_by_agent=bool(r.get("artifact_root_writable_by_agent", False)),
        )
    return Anchor(kind=a["kind"], uri=a.get("uri", "urn:m2"), sha256=a.get("sha256", "sha"),
                  principal=a.get("principal", "default_principal"), receipt=rec)


def atomize(kept: Dict[str, Any], calib: Dict[str, Any], now: int,
            profile: Optional[str] = None) -> List[A2AVecPacket]:
    """Stage 5: package each surviving node as a CONSTRAINT intuition atom."""
    atoms: List[A2AVecPacket] = []
    for nid in sorted(kept):
        n = kept[nid]
        if n["kind"] == "tool":
            continue
        r = r_for_domain(calib, n["domain"], profile=profile)
        pkt_id = "m2_" + hashlib.sha256(("%s|%s" % (nid, n["text"])).encode("utf-8")).hexdigest()[:12]
        vh = VecHeader(
            sem=SemHeader(domain=n["domain"], lsh=n.get("lsh") or _lsh(n["text"])),
            epi=EpiHeader(conf=min(0.99, max(0.5, n["conf"])), ttl=DEFAULT_TTL,
                          half_life=DEFAULT_TTL // 4, max_lifetime=DEFAULT_TTL * 7,
                          r_lsh=r, state_eff=max(2, n["state_eff"])),
            rel=RelHeader(op="DERIVE", refs=n["refs"]),
            act=ActHeader(op_code="CONSTRAINT", prio=7),
        )
        pkt = A2AVecPacket(
            id=pkt_id, src="m2_distiller", vec_header=vh,
            payload=Payload(assertion=n["text"], claim_key=n.get("claim_key") or ("m2:%s" % nid),
                            polarity="POS"),
            ts=now, created_at=now, last_verified_at=now,
            anchors=[_to_anchor(a) for a in n["anchors"]],
        )
        atoms.append(pkt)
    return atoms


def _lsh(text: str) -> str:
    from a2a_vec.simhash import compute_simhash
    return compute_simhash(text)


def run(steps: List[Dict[str, Any]], calibration_path: Optional[str] = None,
        now: int = 1700000000, profile: Optional[str] = None) -> Dict[str, Any]:
    # Retain rejected nodes in the DAG until dependent nodes have been pruned.
    pre_rejected = []
    for s in steps:
        try:
            check_state(s)
        except GateReject as e:
            pre_rejected.append({"id": str(s["id"]), "reason": str(e)})

    dag, order = _slice(steps)                 # Stage 2
    accepted, rejected = truth_gate(dag, _topo=order)          # Stage 3
    kept, pruned = collapse(dag, accepted, _topo=order)        # Stage 4
    calib, fingerprint = _calibration(calibration_path)
    eff_profile = profile or calib.get("default_profile") or DEFAULT_PROFILE
    atoms = atomize(kept, calib, now, profile=eff_profile)  # Stage 5

    return {
        "stage1_rejected": pre_rejected,
        "stage3_rejected": rejected,
        "kept_ids": sorted(kept),
        "pruned_ids": pruned,
        "atoms": atoms,
        "calibration_used": {
            "path": calibration_path,
            "sha256": fingerprint,
            "profile": eff_profile,
            "r_lsh": r_for_domain(calib, DEFAULT_DOMAIN, profile=eff_profile),
            "ttl": DEFAULT_TTL,
        },
    }


def run_atomic(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    """All-or-nothing wrapper: a mid-pipeline failure returns no atoms."""
    try:
        return run(*args, **kwargs)
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, e), "atoms": [],
                "kept_ids": [], "pruned_ids": []}
