"""M3 §2.2 / E12 seven-metric calculator (Python 3.9.6, pure stdlib).

Metrics (all stratified by ``exploit`` / ``explore`` / ``overall``; optional
``domain`` / ``problem_class`` strata are emitted when records carry them):

    IHR      = N_bypass / N_total
    TCR      = 1 - sum(tokens_hybrid) / sum(tokens_sys2_only)
    IA       = N_correct_bypass / N_bypass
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

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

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
    False for explore; an explore record may never claim a System-1 bypass.

    The ``packet_*`` fields are the provenance of the hit packet at decision
    time and are mandatory for explore records so the E12 guard is auditable.
    """

    request_id: str
    mode: str
    packet_id: Optional[str] = None
    bypass: Optional[bool] = None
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

        if self.bypass is None:
            self.bypass = mode == EXPLOIT
        else:
            self.bypass = bool(self.bypass)
        if mode == EXPLORE and self.bypass:
            raise ValueError("EXPLORE_RECORD_CANNOT_BYPASS_SYSTEM1")

        if self.s1_conf is not None and not (0.0 <= float(self.s1_conf) <= 1.0):
            raise ValueError("s1_conf must be in [0.0, 1.0]")
        for name in ("tokens_hybrid", "tokens_sys2_only"):
            value = getattr(self, name)
            if value is not None and int(value) < 0:
                raise ValueError("%s must be >= 0" % name)
        for name in ("latency_hybrid_ms", "latency_sys2_ms"):
            value = getattr(self, name)
            if value is not None and float(value) < 0.0:
                raise ValueError("%s must be >= 0" % name)
        if self.packet_conf_eff is not None and not (
            0.0 <= float(self.packet_conf_eff) <= 1.0
        ):
            raise ValueError("packet_conf_eff must be in [0.0, 1.0]")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "mode": self.mode,
            "packet_id": self.packet_id,
            "bypass": self.bypass,
            "s1_correct": self.s1_correct,
            "s2_correct": self.s2_correct,
            "s1_conf": self.s1_conf,
            "tokens_hybrid": self.tokens_hybrid,
            "tokens_sys2_only": self.tokens_sys2_only,
            "latency_hybrid_ms": self.latency_hybrid_ms,
            "latency_sys2_ms": self.latency_sys2_ms,
            "ood": self.ood,
            "ood_intercepted": self.ood_intercepted,
            "actual_contradiction": self.actual_contradiction,
            "lsh_caught": self.lsh_caught,
            "packet_state_eff": self.packet_state_eff,
            "packet_status": self.packet_status,
            "packet_conf_eff": self.packet_conf_eff,
            "packet_expired": self.packet_expired,
            "domain": self.domain,
            "problem_class": self.problem_class,
            "pair_sha256": self.pair_sha256,
            "synthetic": self.synthetic,
        }


def _ratio(numerator: int, denominator: int) -> Optional[float]:
    if denominator == 0:
        return None
    return round(float(numerator) / float(denominator), 12)


def _percentile(values: Sequence[float], q: float) -> Optional[float]:
    """Nearest-rank percentile; deterministic, no interpolation."""
    if not values:
        return None
    ordered = sorted(float(v) for v in values)
    rank = int(-(-len(ordered) * q // 1))  # ceil(n*q) without math.ceil ambiguity
    if rank < 1:
        rank = 1
    if rank > len(ordered):
        rank = len(ordered)
    return ordered[rank - 1]


def _ece(
    pairs: Sequence[Tuple[float, bool]],
    bins: int,
) -> Optional[float]:
    if not pairs:
        return None
    buckets: List[List[Tuple[float, bool]]] = [[] for _ in range(bins)]
    for conf, correct in pairs:
        index = min(bins - 1, int(float(conf) * bins))
        buckets[index].append((float(conf), bool(correct)))
    total = len(pairs)
    error = 0.0
    for bucket in buckets:
        if not bucket:
            continue
        accuracy = sum(1 for _, ok in bucket if ok) / float(len(bucket))
        mean_conf = sum(conf for conf, _ in bucket) / float(len(bucket))
        error += (len(bucket) / float(total)) * abs(accuracy - mean_conf)
    return round(error, 12)


def _metrics_for(records: Sequence[EvalRecord], ece_bins: int) -> Dict[str, Optional[float]]:
    n_total = len(records)
    bypass = [r for r in records if r.bypass]

    token_pairs = [
        (int(r.tokens_hybrid), int(r.tokens_sys2_only))
        for r in records
        if r.tokens_hybrid is not None and r.tokens_sys2_only is not None
    ]
    token_denominator = sum(pair[1] for pair in token_pairs)
    tcr = None
    if token_pairs and token_denominator > 0:
        token_numerator = sum(pair[0] for pair in token_pairs)
        tcr = round(1.0 - float(token_numerator) / float(token_denominator), 12)

    ia = _ratio(
        sum(1 for r in bypass if r.s1_correct is True),
        sum(1 for r in bypass if r.s1_correct is not None),
    )

    regret_denominator = sum(
        1
        for r in records
        if r.s1_correct is not None and r.s2_correct is not None
    )
    regret_numerator = sum(
        1
        for r in records
        if r.s1_correct is False and r.s2_correct is True
    )
    regret = _ratio(regret_numerator, regret_denominator)

    ece_pairs = [
        (float(r.s1_conf), bool(r.s1_correct))
        for r in records
        if r.s1_conf is not None and r.s1_correct is not None
    ]
    ece = _ece(ece_pairs, ece_bins)

    ood_denominator = sum(1 for r in records if r.ood is True)
    ood_ir = _ratio(
        sum(1 for r in records if r.ood is True and r.ood_intercepted is True),
        ood_denominator,
    )

    contradiction_denominator = sum(
        1 for r in records if r.actual_contradiction is True
    )
    icr = _ratio(
        sum(
            1
            for r in records
            if r.actual_contradiction is True and r.lsh_caught is True
        ),
        contradiction_denominator,
    )

    hybrid_latencies = [
        float(r.latency_hybrid_ms)
        for r in records
        if r.latency_hybrid_ms is not None
    ]
    sys2_latencies = [
        float(r.latency_sys2_ms)
        for r in records
        if r.latency_sys2_ms is not None
    ]
    p95_hybrid = _percentile(hybrid_latencies, 0.95)
    p95_sys2 = _percentile(sys2_latencies, 0.95)
    p95_reduction = None
    if p95_hybrid is not None and p95_sys2 is not None and p95_sys2 > 0.0:
        p95_reduction = round(1.0 - p95_hybrid / p95_sys2, 12)

    return {
        "IHR": _ratio(len(bypass), n_total),
        "TCR": tcr,
        "IA": ia,
        "Regret": regret,
        "ECE": ece,
        "OOD_IR": ood_ir,
        "ICR": icr,
        AUX_P95_KEY: p95_reduction,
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
    missing = 0
    for record in records:
        value = getattr(record, attribute)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing += 1
            continue
        key = str(value)
        groups.setdefault(key, []).append(record)
    out: Dict[str, Dict[str, Any]] = {}
    for key in sorted(groups):
        subset = groups[key]
        out[key] = {
            "n": len(subset),
            "metrics": _metrics_for(subset, ece_bins),
        }
    return out, missing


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
    if int(ece_bins) < 1:
        raise ValueError("ece_bins must be >= 1")
    if int(min_samples_per_stratum) < 0:
        raise ValueError("min_samples_per_stratum must be >= 0")
    if int(min_samples_per_domain) < 0:
        raise ValueError("min_samples_per_domain must be >= 0")
    if int(min_samples_per_class) < 0:
        raise ValueError("min_samples_per_class must be >= 0")

    bins = int(ece_bins)
    threshold = int(min_samples_per_stratum)
    domain_threshold = int(min_samples_per_domain)
    class_threshold = int(min_samples_per_class)
    sample: List[EvalRecord] = list(records)

    violations: List[Dict[str, Any]] = []
    contaminated = 0
    pair_sha_missing = 0
    synthetic_records: List[Dict[str, Any]] = []
    clean: List[EvalRecord] = []
    for record in sample:
        if record.synthetic:
            synthetic_records.append(
                {
                    "request_id": record.request_id,
                    "reason": "SYNTHETIC_RECORD",
                }
            )
            continue
        if not isinstance(record.pair_sha256, str) or not record.pair_sha256.strip():
            pair_sha_missing += 1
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
        strata[name] = {
            "n": len(subset),
            "metrics": _metrics_for(subset, bins),
        }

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
    if domain_missing:
        blocking.append("DOMAIN_STRATUM_MISSING:%d" % domain_missing)
    if class_missing:
        blocking.append("CLASS_STRATUM_MISSING:%d" % class_missing)
    for key, item in sorted(domain_strata.items()):
        if item["n"] < domain_threshold:
            blocking.append(
                "INSUFFICIENT_DOMAIN_SAMPLES:%s(%d<%d)"
                % (key, item["n"], domain_threshold)
            )
    for key, item in sorted(class_strata.items()):
        if item["n"] < class_threshold:
            blocking.append(
                "INSUFFICIENT_CLASS_SAMPLES:%s(%d<%d)"
                % (key, item["n"], class_threshold)
            )
    for key in METRIC_KEYS:
        if overall_metrics[key] is None:
            blocking.append("ZERO_DENOMINATOR:overall:%s" % key)

    # C2: make the None-propagation rule explicit and machine-readable.
    # ``overall`` is always recomputed from the pooled clean records; it is
    # never an average of strata.  A per-stratum None is not imputed and does
    # not by itself poison the overall value; only an undefined *overall*
    # metric blocks graduation (the caller still sees every stratum gap).
    zero_denominator = {
        name: [key for key in METRIC_KEYS if strata[name]["metrics"][key] is None]
        for name in STRATA
    }
    return {
        "n_records": len(clean),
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
