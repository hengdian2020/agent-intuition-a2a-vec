"""Join adverse-event telemetry to paired records; missing observations stay unknown."""
from pathlib import Path
from .m3.integrity import verify_dependencies
from .m3.record_loader import load_eval_records, _read_index
from .m3.metrics import compute_metrics

FLAGS = ("timeout", "http_429", "truncated", "false_positive", "device_excluded")


def report(records_path, pairs_path, telemetry_path=None):
    verify_dependencies()
    records = load_eval_records(str(records_path),str(pairs_path))
    if not records:
        raise ValueError("no evaluation records")
    rows = _read_index(Path(telemetry_path),"telemetry") if telemetry_path else {}
    ids = {r.request_id for r in records}
    if telemetry_path and set(rows) != ids:
        raise ValueError("telemetry ID mismatch")
    for row in rows.values():
        if set(row)-set(FLAGS)-{"request_id"} or any(row.get(f) is not None and type(row[f]) is not bool for f in FLAGS):
            raise ValueError("unknown or malformed telemetry")
    def stats(flag):
        values = [rows.get(i,{}).get(flag) for i in ids]
        known = len(values)-values.count(None)
        count = values.count(True)
        return dict(count=count if known else None, known=known, missing=len(ids)-known,
                    rate=count/known if known else None,
                    affected=sorted(i for i in ids if rows.get(i,{}).get(flag) is True))
    bad = {k:stats(k) for k in FLAGS}
    exclusions = {i for v in bad.values() for i in v["affected"]}
    valid = [r for r in records if r.request_id not in exclusions]
    summary = compute_metrics(valid)
    issues = list(summary["blocking_reasons"])
    if exclusions:
        issues.append("ADVERSE_RECORDS_EXCLUDED")
    if any(r["missing"] for r in bad.values()):
        issues.append("TELEMETRY_INCOMPLETE")
    return dict(total=len(records), adverse=bad, adverse_excluded=len(exclusions),
                excluded_ids=sorted(exclusions), synthetic_total=sum(r.synthetic for r in records),
                m3=summary, blockers=issues, eligible_for_review=not issues and summary["graduation_eligible"],
                release_approved=False)
