"""Conservative artifact comparison. Differences request review, never auto-retirement.

This is independent of both frozen S7 and S8 scoring rules. Support only
explicitly declared unordered fields. Do not attempt to prove program equivalence.
"""
import ast
from decimal import Decimal
import json

from .hard_rule.store_lock import _unique, _invalid_number

UNORDERED = {
    "config_audit": {"violations", "checked_rules"},
    "cross_domain_ood": {"violations", "checked_rules"},
    "monthly_close_recon": {"anomalies", "unmatched_keys"},
}


def _norm(value):
    if type(value) is dict:
        return ("object", tuple((k, _norm(v)) for k, v in sorted(value.items())))
    if type(value) is list:
        return ("array", tuple(_norm(v) for v in value))
    # Distinguish true/false from 1/0.
    return (type(value).__name__, value)


def _read(domain, text):
    if type(text) is not str or not text.strip() or len(text) > 262144:
        raise ValueError("invalid comparison input")
    if domain == "code_repair":
        tree = ast.parse(text.strip())
        if not tree.body:
            raise ValueError("empty program")
        return ast.dump(tree, include_attributes=False)
    if domain not in UNORDERED:
        raise ValueError("unknown comparison domain")
    data = json.loads(text, object_pairs_hook=_unique, parse_constant=_invalid_number,
                      parse_float=Decimal, parse_int=Decimal)
    if type(data) is not dict or not data:
        raise ValueError("expected non-empty object")
    for k in UNORDERED[domain].intersection(data):
        vals = data[k]
        if type(vals) is not list or not all(type(x) is str for x in vals):
            raise ValueError("expected strings")
        if len(set(vals)) != len(vals):
            raise ValueError("ambiguous repetition")
        data[k] = sorted(vals)
    return _norm(data)


def compare_for_review(domain, left, right):
    try:
        equal = _read(domain, left) == _read(domain, right)
    except (SyntaxError, ValueError, TypeError, RecursionError, ArithmeticError):
        return "UNASSESSABLE"
    return "SAME_STRUCTURE" if equal else "REVIEW"
