"""Anchor verification and anti-transplant / anti-self-authorship checks (E1 / E1-a)."""

from typing import Dict, List, Optional, Set, Tuple

from a2a_vec.schema import Anchor, Payload, canonical_assertion_hash

# Registered trusted verification engines: engine_id -> expected script sha256
DEFAULT_ANCHOR_ENGINES: Dict[str, str] = {
    "check_claim_v1": "sha256_check_claim_v1_registered",
    "check_recon_v1": "sha256_check_recon_v1_registered",
    "compiler_lean4": "sha256_compiler_lean4_registered",
    "api_probe_v1": "sha256_api_probe_v1_registered",
}


class AnchorVerifier:
    def __init__(
        self,
        anchor_engines: Optional[Dict[str, str]] = None,
        disputed_bindings: Optional[Set[Tuple[str, str]]] = None,
    ) -> None:
        self.anchor_engines = (
            dict(anchor_engines) if anchor_engines is not None else dict(DEFAULT_ANCHOR_ENGINES)
        )
        # E8-a: (anchor_sha256, claim_key) pairs marked DISPUTED after arbitration downgrade
        self.disputed_bindings: Set[Tuple[str, str]] = (
            set(disputed_bindings) if disputed_bindings is not None else set()
        )

    def mark_disputed(self, anchor_sha256: str, claim_key: str) -> None:
        self.disputed_bindings.add((anchor_sha256, claim_key))

    def verify_anchors(
        self,
        anchors: List[Anchor],
        payload: Payload,
    ) -> Tuple[str, List[Anchor], List[str]]:
        """
        Returns (verdict, valid_machine_anchors, flags):
          - verdict: "OK" | "REJECT_INVALID_ANCHOR"
          - valid_machine_anchors: deduplicated trusted machine-measured anchors
          - flags: audit flags (e.g. "UNTRUSTED_OR_MISSING_RECEIPT", "INFERENCE_ONLY")
        """
        flags: List[str] = []
        seen_keys: Set[Tuple[str, str, str]] = set()
        valid_machine: List[Anchor] = []
        has_model_only = False

        expected_claim_key = payload.claim_key or f"fact:{canonical_assertion_hash(payload.assertion)}"

        for anc in anchors:
            dedup_key = (anc.kind, anc.uri, anc.sha256)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            if anc.kind == "MODEL":
                has_model_only = True
                continue

            # Disputed binding check (E8-a)
            if (anc.sha256, expected_claim_key) in self.disputed_bindings:
                flags.append("DISPUTED_BINDING_IGNORED")
                continue

            # Three-piece trusted machine anchor requirement (E1-a)
            rec = anc.receipt
            if rec is None:
                # Fail-closed: missing receipt downgrades to state_eff=1 rather than accepting
                flags.append("MISSING_RECEIPT_DOWNGRADED")
                continue

            if (type(rec.exit_code) is not int or type(rec.started_at) is not int
                    or type(rec.finished_at) is not int or rec.started_at > rec.finished_at
                    or type(rec.artifact_root_writable_by_agent) is not bool):
                return "REJECT_INVALID_ANCHOR", [], ["INVALID_RECEIPT"]
            if rec.artifact_root_writable_by_agent:
                flags.append("AGENT_WRITABLE_ARTIFACT_DOWNGRADED")
                continue

            expected_engine_sha = self.anchor_engines.get(rec.engine_id)
            if expected_engine_sha is None or rec.engine_sha256 != expected_engine_sha:
                # Untrusted engine (e.g., agent self-authored write_file/run_python) -> downgrade
                flags.append("UNTRUSTED_ENGINE_DOWNGRADED")
                continue

            if rec.exit_code != 0:
                return "REJECT_INVALID_ANCHOR", [], ["ANCHOR_NONZERO_EXIT"]

            # Anti-transplant binding check: receipt output_sha256 and claim_key must match
            if rec.output_sha256 != anc.sha256:
                return "REJECT_INVALID_ANCHOR", [], ["OUTPUT_SHA256_MISMATCH"]

            if rec.claim_key != expected_claim_key:
                return "REJECT_INVALID_ANCHOR", [], ["CLAIM_KEY_TRANSPLANT_MISMATCH"]

            valid_machine.append(anc)

        if has_model_only and not valid_machine:
            flags.append("INFERENCE_ONLY")

        return "OK", valid_machine, flags
