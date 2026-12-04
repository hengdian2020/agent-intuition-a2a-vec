"""Epistemic state derivation, dual-clock expiry, and thermodynamic decay (E1-a / E2 / E3)."""

from typing import List, Tuple

from a2a_vec.anchors import AnchorVerifier
from a2a_vec.schema import A2AVecPacket, Anchor, EpiHeader

DEAD_CONF_THRESHOLD = 0.30


def effective_conf(conf_base: float, now: int, last_verified_at: int, half_life: int) -> float:
    if now <= last_verified_at:
        return conf_base
    dt = now - last_verified_at
    return conf_base * (2.0 ** (-float(dt) / float(half_life)))


def is_hard_expired(pkt: A2AVecPacket, now: int) -> bool:
    hard_deadline = min(pkt.ts + pkt.vec_header.epi.ttl, pkt.created_at + pkt.vec_header.epi.max_lifetime)
    return now > hard_deadline


def is_dead(pkt: A2AVecPacket, now: int) -> bool:
    if is_hard_expired(pkt, now):
        return True
    c_eff = effective_conf(
        pkt.vec_header.epi.conf,
        now,
        pkt.last_verified_at,
        pkt.vec_header.epi.half_life,
    )
    return c_eff < DEAD_CONF_THRESHOLD


def authority_key(pkt: A2AVecPacket, now: int) -> Tuple[int, float]:
    """E2 lexicographic authority key: (state_eff, conf_eff)."""
    c_eff = effective_conf(
        pkt.vec_header.epi.conf,
        now,
        pkt.last_verified_at,
        pkt.vec_header.epi.half_life,
    )
    return (pkt.vec_header.epi.state_eff, c_eff)


def derive_state_and_apply(
    pkt: A2AVecPacket,
    verifier: AnchorVerifier,
    now: int,
) -> Tuple[str, List[str]]:
    """
    Shared invariant function for all write paths (INGEST / UPDATE / DEDUP / ARBITRATION).
    Mutates pkt.vec_header.epi.state_eff, conf cap, n_independent, and last_verified_at.
    Returns (status_code, flags).
    """
    flags: List[str] = []
    epi: EpiHeader = pkt.vec_header.epi

    if epi.state_claimed == 3:
        flags.append("STATE3_UNAVAILABLE")

    verdict, valid_machine, anchor_flags = verifier.verify_anchors(pkt.anchors, pkt.payload)
    flags.extend(anchor_flags)
    if verdict != "OK":
        return verdict, flags

    # Deduplicate independent sources by principal
    principals = {
        a.receipt.principal if a.receipt else a.principal
        for a in valid_machine
    }
    n_indep = len(principals)
    pkt.n_independent = n_indep

    if n_indep == 0:
        epi.state_eff = 1
        epi.conf = min(epi.conf, 0.85)
        if "INFERENCE_ONLY" not in flags:
            flags.append("NO_ANCHOR")
        # No valid machine anchor -> last_verified_at bound to now
        pkt.last_verified_at = now
    else:
        epi.state_eff = 2
        epi.conf = min(epi.conf, 0.95)
        if n_indep >= 2:
            flags.append("QUORUM_TRUE")
        # E1-a anti-clock-laundering: bound last_verified_at to min(now, max(finished_at))
        max_finished = max(a.receipt.finished_at for a in valid_machine if a.receipt is not None)
        pkt.last_verified_at = min(now, max_finished)

    # E2-a: reject inbound packet if already expired/dead
    if is_dead(pkt, now):
        return "REJECT_EXPIRED", flags

    return "OK", flags
