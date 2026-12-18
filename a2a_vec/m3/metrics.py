"""M3 §2.2 / E12 seven-metric calculator (Python 3.9.6, pure stdlib).

Metrics (all stratified by ``exploit`` / ``explore`` / ``overall``; optional
``domain`` / ``problem_class`` strata are emitted when records carry them):

    IHR      = N_bypass / N_total
    TCR      = 1 - sum(tokens_hybrid) / sum(tokens_sys2_only)
    IA       = N_correct_bypass / N_labelled_bypass
    Regret   = P(S1 wrong AND S2 right)
    ECE      = sum_m |B_m|/n * |acc(B_m) - conf(B_m)|      (default 10 bins)
    OOD-IR   = N_ood_intercepted / N_ood
    ICR      = N_caught_by_lsh / N_actual_contradictions
    P95 latency reduction is attached as an auxiliary value, not one of the 7.

Hard rules encoded here:

* A zero denominator returns ``None`` -- never a fabricated 0/1.
* ``explore`` records are refused (``MetricsRefused``) when their source
  packet is frozen / suspended / unverified (``state_eff < 2``) / expired or
  metabolised (``conf_eff < 0.30``).  E12 forbids exploring those packets.
* Qoder R2 anti-graduation gate: this calculator never hard-codes an
  acceptance threshold and never decides "graduated".  It only emits
  ``graduation_eligible`` + machine-readable ``blocking_reasons``; synthetic
  data, insufficient samples, missing strata or contaminated strata force
  ``graduation_eligible = False``.
"""

import math
import sys
from dataclasses import dataclass, fields

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from a2a_vec.m3.pair_provenance import SHA256_RE

_AUTO_BYPASS = object()  # legacy direct constructors only. Explicit None means unknown.
EXPLOIT = "exploit"
EXPLORE = "explore"
OVERALL = "overall"
STRATA = (EXPLOIT, EXPLORE, OVERALL)

METRIC_KEYS = ("IHR", "TCR", "IA", "Regret", "ECE", "OOD_IR", "ICR")
AUX_P95_KEY = "P95_LATENCY_REDUCTION"

DEFAULT_ECE_BINS = 10
DEFAULT_MIN_SAMPLES = 30
DEFAULT_MIN_DOMAIN_SAMPLES = 30
DEFAULT_MIN_CLASS_SAMPLES = 30
DEAD_CONF_THRESHOLD = 0.30

_MODE_ALIASES = {
    "system1": EXPLOIT,
    "system_1": EXPLOIT,
    "s1": EXPLOIT,
    "exploit_system1": EXPLOIT,
    "system2": EXPLORE,
    "system_2": EXPLORE,
    "s2": EXPLORE,
    "explore_system2": EXPLORE,
}


class MetricsRefused(ValueError):
    """The sample set violates E12 (e.g. exploring a frozen/expired packet).

    The calculator refuses to compute rather than emit a poisoned metric.
    """

    def __init__(self, code: str, violations: Sequence[Dict[str, Any]]) -> None:
        self.code = code
        self.violations = list(violations)
        super().__init__(
            "%s: %d explore record(s) violate the E12 exploration guard"
            % (code, len(self.violations))
        )


@dataclass
class EvalRecord:
    """One request's evaluation record.

    ``mode`` is the gate stratum.  ``bypass`` defaults to True for exploit and
    False for explore on direct construction. JSONL and explicit None preserve
    unknown bypass. An explore record may never claim a System-1 bypass.

    The ``packet_*`` fields are the provenance of the hit packet at decision
    time and are mandatory for explore records so the E12 guard is auditable.
    """

    request_id: str
    mode: str
    packet_id: Optional[str] = None
    bypass: Optional[bool] = _AUTO_BYPASS
    s1_correct: Optional[bool] = None
    s2_correct: Optional[bool] = None
    s1_conf: Optional[float] = None
    tokens_hybrid: Optional[int] = None
    tokens_sys2_only: Optional[int] = None
    latency_hybrid_ms: Optional[float] = None
    latency_sys2_ms: Optional[float] = None
    ood: Optional[bool] = None
    ood_intercepted: Optional[bool] = None
    actual_contradiction: Optional[bool] = None
    lsh_caught: Optional[bool] = None
    packet_state_eff: Optional[int] = None
    packet_status: Optional[str] = None
    packet_conf_eff: Optional[float] = None
    packet_expired: Optional[bool] = None
    # C2: optional provenance dimensions.  ``domain`` follows the schema
    # domain code (e.g. (12, 405)); ``problem_class`` is a task-class label.
    domain: Optional[Any] = None
    problem_class: Optional[Any] = None
    # C2/R-A: execution-side provenance; metrics only consumes this value.
    pair_sha256: str = ""
    # C2/R-B: record-level synthetic marker, independent of the batch flag.
    synthetic: bool = False

    def __post_init__(self) -> None:
        mode = str(self.mode).strip().lower()
        mode = _MODE_ALIASES.get(mode, mode)
        if mode not in (EXPLOIT, EXPLORE):
            raise ValueError("mode must be exploit or explore, got %r" % (self.mode,))
        self.mode = mode

        if not isinstance(self.request_id, str) or not self.request_id.strip():
            raise ValueError("REQUEST_ID_MISSING")
        if self.bypass is _AUTO_BYPASS:
            self.bypass = mode == EXPLOIT
        for name in ("bypass", "s1_correct", "s2_correct", "ood", "ood_intercepted",
                     "actual_contradiction", "lsh_caught", "packet_expired", "synthetic"):
            value = getattr(self, name)
            if type(value) is not bool and (value is not None or name == "synthetic"):
                raise ValueError("%s must be boolean" % name)
        if mode == EXPLORE and self.bypass:
            raise ValueError("EXPLORE_RECORD_CANNOT_BYPASS_SYSTEM1")
        for name in ("tokens_hybrid", "tokens_sys2_only", "packet_state_eff"):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("%s must be a nonnegative integer" % name)
        for name in ("s1_conf", "packet_conf_eff", "latency_hybrid_ms", "latency_sys2_ms"):
            value = getattr(self, name)
            if value is None:
                continue
            if type(value) not in (int, float) or not 0 <= value <= sys.float_info.max:
                raise ValueError("%s must be nonnegative and finite" % name)
            if "conf" in name and value > 1:
                raise ValueError("%s must be in [0.0, 1.0]" % name)

    def to_dict(self) -> Dict[str, Any]:
        return {f.name: getattr(self, f.name) for f in fields(self)}


def _ratio(numerator: int, denominator: int) -> Optional[float]:
    if denominator == 0:
        return None
    return round(float(numerator) / float(denominator), 12)


def _percentile(values: Sequence[float], q: float) -> Optional[float]:
    """Nearest-rank percentile; deterministic, no interpolation."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(1, min(len(ordered), math.ceil(len(ordered) * q))) - 1]


def _ece(pairs: Sequence[Tuple[float, bool]], bins: int) -> Optional[float]:
    if not pairs:
        return None
    # |B| * |accuracy - confidence| = |sum(correct - confidence)|.
    buckets = {}
    for conf, correct in pairs:
        buckets.setdefault(min(bins - 1, int(conf * bins)), []).append(correct - conf)
    total = math.fsum(abs(math.fsum(bucket)) for bucket in buckets.values())
    return round(total / len(pairs), 12)


def _event_rate(results):
    # Missing outcomes for known events are not negative observations.
    if None in results:
        return None
    return _ratio(sum(results), len(results))


def _reduction(numerator, denominator):
    if not denominator:
        return None
    try:
        value = 1.0 - numerator / denominator
    except OverflowError:
        raise ValueError("METRIC_OVERFLOW") from None
    if not math.isfinite(value):
        raise ValueError("METRIC_OVERFLOW")
    return round(value, 12)


def _stratum(records: Sequence[EvalRecord], ece_bins: int) -> Dict[str, Any]:
    bypass = []
    labelled = []
    regret = []
    calibration = []
    ood = []
    contradictions = []
    hybrid_ms, sys2_ms = [], []
    hybrid_tokens = sys2_tokens = 0
    for r in records:
        bypass.append(r.bypass)
        if r.s1_correct is not None:
            if r.bypass:
                labelled.append(r.s1_correct)
            if r.s2_correct is not None:
                regret.append(not r.s1_correct and r.s2_correct)
            if r.s1_conf is not None:
                calibration.append((r.s1_conf, r.s1_correct))
        if r.ood:
            ood.append(r.ood_intercepted)
        if r.actual_contradiction:
            contradictions.append(r.lsh_caught)
        if r.tokens_hybrid is not None and r.tokens_sys2_only is not None:
            hybrid_tokens += r.tokens_hybrid
            sys2_tokens += r.tokens_sys2_only
        if r.latency_hybrid_ms is not None and r.latency_sys2_ms is not None:
            hybrid_ms.append(r.latency_hybrid_ms)
            sys2_ms.append(r.latency_sys2_ms)
    metrics = {
        "IHR": _event_rate(bypass),
        "TCR": _reduction(hybrid_tokens, sys2_tokens),
        "IA": None if None in bypass else _event_rate(labelled),
        "Regret": _event_rate(regret),
        "ECE": _ece(calibration, ece_bins),
        "OOD_IR": _event_rate(ood),
        "ICR": _event_rate(contradictions),
        AUX_P95_KEY: _reduction(_percentile(hybrid_ms, 0.95), _percentile(sys2_ms, 0.95)),
    }
    return {
        "n": len(records),
        "n_pairs": len({r.pair_sha256.lower() for r in records if r.pair_sha256}),
        "metrics": metrics,
        "missing_measurements": {
            "bypass": bypass.count(None),
            "ood_intercepted": ood.count(None),
            "lsh_caught": contradictions.count(None),
        },
    }


def _explore_violation(record: EvalRecord) -> Optional[str]:
    """Return a reason code if an explore record came from an ineligible packet."""
    if record.packet_status is None:
        return "PROVENANCE_MISSING:packet_status"
    if record.packet_status != "ACTIVE":
        return "PACKET_NOT_ACTIVE:%s" % record.packet_status
    if record.packet_state_eff is None:
        return "PROVENANCE_MISSING:packet_state_eff"
    if int(record.packet_state_eff) < 2:
        return "STATE_LT_2"
    if record.packet_conf_eff is None:
        return "PROVENANCE_MISSING:packet_conf_eff"
    if float(record.packet_conf_eff) < DEAD_CONF_THRESHOLD:
        return "CONF_BELOW_%.2f" % DEAD_CONF_THRESHOLD
    if record.packet_expired is None:
        return "PROVENANCE_MISSING:packet_expired"
    if record.packet_expired:
        return "PACKET_EXPIRED"
    return None


def _dimension_strata(
    records: Sequence[EvalRecord],
    attribute: str,
    ece_bins: int,
) -> Tuple[Dict[str, Dict[str, Any]], int]:
    """Group clean records by a provenance dimension.

    Missing values are counted separately and never silently merged into a
    fabricated ``UNKNOWN`` stratum.  The return shape mirrors ``strata`` so a
    caller can audit both sample counts and per-dimension metrics.
    """
    groups: Dict[str, List[EvalRecord]] = {}
    labels = {}
    missing = 0
    for record in records:
        value = getattr(record, attribute)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing += 1
            continue
        key = str(value)
        if labels.setdefault(key, value) != value:
            raise ValueError("DIMENSION_KEY_COLLISION:%s:%s" % (attribute, key))
        groups.setdefault(key, []).append(record)
    return {k: _stratum(groups[k], ece_bins) for k in sorted(groups)}, missing


def _zero_denominators(stratum):
    missing = stratum["missing_measurements"]
    outcomes = {"IHR": "bypass", "IA": "bypass", "OOD_IR": "ood_intercepted", "ICR": "lsh_caught"}
    return [key for key in METRIC_KEYS if stratum["metrics"][key] is None
            and not missing.get(outcomes.get(key))]


def compute_metrics(
    records: Iterable[EvalRecord],
    ece_bins: int = DEFAULT_ECE_BINS,
    min_samples_per_stratum: int = DEFAULT_MIN_SAMPLES,
    synthetic: bool = False,
    strict_explore: bool = True,
    min_samples_per_domain: int = DEFAULT_MIN_DOMAIN_SAMPLES,
    min_samples_per_class: int = DEFAULT_MIN_CLASS_SAMPLES,
) -> Dict[str, Any]:
    """Compute the seven metrics, stratified, with the R2 anti-graduation gate.

    ``strict_explore=True`` (default) raises :class:`MetricsRefused` on any
    E12 exploration violation.  ``strict_explore=False`` drops contaminated
    records, marks ``STRATUM_CONTAMINATION`` and still forces graduation False.
    """
    for name, value in (("ece_bins", ece_bins), ("min_samples_per_stratum", min_samples_per_stratum),
                        ("min_samples_per_domain", min_samples_per_domain),
                        ("min_samples_per_class", min_samples_per_class)):
        if type(value) is not int or value < (1 if name == "ece_bins" else 0):
            raise ValueError("invalid %s" % name)
    if type(synthetic) is not bool or type(strict_explore) is not bool:
        raise ValueError("synthetic/strict_explore must be boolean")
    bins, threshold = ece_bins, min_samples_per_stratum
    domain_threshold, class_threshold = min_samples_per_domain, min_samples_per_class

    violations: List[Dict[str, Any]] = []
    contaminated = 0
    pair_sha_missing = 0
    synthetic_records: List[Dict[str, Any]] = []
    clean: List[EvalRecord] = []
    seen = set()
    for record in records:
        if record.request_id in seen:
            raise ValueError("DUPLICATE_REQUEST_ID:%s" % record.request_id)
        seen.add(record.request_id)
        if record.synthetic:
            synthetic_records.append(
                {
                    "request_id": record.request_id,
                    "reason": "SYNTHETIC_RECORD",
                }
            )
            continue
        if not record.pair_sha256:
            pair_sha_missing += 1
        elif not isinstance(record.pair_sha256, str) or not SHA256_RE.fullmatch(record.pair_sha256):
            raise ValueError("PAIR_SHA_FORMAT_INVALID:%s" % record.request_id)
        if record.mode == EXPLORE:
            reason = _explore_violation(record)
            if reason is not None:
                violations.append(
                    {
                        "request_id": record.request_id,
                        "packet_id": record.packet_id,
                        "reason": reason,
                    }
                )
                if strict_explore:
                    continue
                contaminated += 1
                continue
        clean.append(record)

    if violations and strict_explore:
        raise MetricsRefused("EXPLORE_SOURCE_VIOLATION", violations)

    strata: Dict[str, Dict[str, Any]] = {}
    for name in STRATA:
        if name == OVERALL:
            subset = clean
        else:
            subset = [r for r in clean if r.mode == name]
        strata[name] = _stratum(subset, bins)

    overall_metrics = strata[OVERALL]["metrics"]
    domain_strata, domain_missing = _dimension_strata(clean, "domain", bins)
    class_strata, class_missing = _dimension_strata(clean, "problem_class", bins)

    blocking: List[str] = []
    if synthetic:
        blocking.append("SYNTHETIC_DATA")
    for item in synthetic_records:
        blocking.append("SYNTHETIC_RECORD:%s" % item["request_id"])
    if pair_sha_missing:
        blocking.append("PAIR_SHA_MISSING:%d" % pair_sha_missing)
    if contaminated:
        blocking.append("STRATUM_CONTAMINATION:%d" % contaminated)
    for name in STRATA:
        count = strata[name]["n"]
        if count == 0:
            blocking.append("STRATUM_MISSING:%s" % name)
        elif count < threshold:
            blocking.append(
                "INSUFFICIENT_SAMPLES:%s(%d<%d)" % (name, count, threshold)
            )
    for label, groups, gaps, floor in (("DOMAIN", domain_strata, domain_missing, domain_threshold),
                                        ("CLASS", class_strata, class_missing, class_threshold)):
        if gaps:
            blocking.append("%s_STRATUM_MISSING:%d" % (label, gaps))
        for key, item in groups.items():
            if item["n_pairs"] < floor:
                blocking.append("INSUFFICIENT_%s_SAMPLES:%s(%d<%d)" %
                                (label, key, item["n_pairs"], floor))
    missing = strata[OVERALL]["missing_measurements"]
    for name, count in missing.items():
        if count:
            blocking.append("MISSING_MEASUREMENT:%s:%d" % (name, count))
    # No per-stratum imputation. Only pooled missing results block eligibility.
    zero_denominator = {name: _zero_denominators(strata[name]) for name in STRATA}
    for key in zero_denominator[OVERALL]:
        blocking.append("ZERO_DENOMINATOR:overall:%s" % key)
    return {
        "n_records": len(clean),
        "missing_measurements": missing,
        "strata": strata,
        "domain_strata": domain_strata,
        "class_strata": class_strata,
        "metrics": overall_metrics,
        "config": {
            "ece_bins": bins,
            "min_samples_per_stratum": threshold,
            "min_samples_per_domain": domain_threshold,
            "min_samples_per_class": class_threshold,
            "synthetic": bool(synthetic),
            "strict_explore": bool(strict_explore),
        },
        "zero_denominator": zero_denominator,
        "zero_denominator_policy": (
            "overall recomputed from pooled clean records; per-stratum None "
            "is not imputed and not propagated; only overall None blocks"
        ),
        "explore_guard": {
            "violations": violations,
            "contaminated_records": contaminated,
        },
        "synthetic_records": synthetic_records,
        "pair_sha_missing": pair_sha_missing,
        # Qoder R2: no acceptance threshold lives in the calculator.
        "acceptance_thresholds_applied": False,
        "graduation_eligible": len(blocking) == 0,
        "blocking_reasons": blocking,
        "policy": "R2_NO_GRADUATION_JUDGEMENT",
    }
