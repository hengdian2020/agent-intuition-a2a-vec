#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S8-2 预注册 ICR 分歧探针套件（正负对照平衡，实测真实 ICR Recall 与 FPR）。

设计原则（严格响应 Qoder S7-B 终审与 Gemini AI直觉 S8-2 约束）：
- 预先冻结 24 组跨四域对照探针（12 组真矛盾正例 + 12 组良性等价负例）：
  * 真矛盾正例（actual_contradiction=True）：S1/S2 在裁决、关键数值、违例集合或 AST 逻辑上发生真实矛盾；
  * 良性等价负例（actual_contradiction=False）：仅 JSON 键序、缩进空白、注释或无害格式不同，语义完全等价；
- 运行时检测器（detect_contradiction）：
  * 基于结构化规范化（JSON 规范化 / Python AST 规范化）提取规范裁决摘要，
    再结合 a2a_vec.simhash（64-bit SimHash 汉明距离）与结构化关键裁决字段差异判定 lsh_caught；
  * 绝不把良性格式差异误判为矛盾（目标 FPR = 0%），且对真实矛盾给出真实非空 ICR（Recall）；
- 同步产出可由 a2a_vec.m3.metrics.compute_metrics() 独立复算的报告。
"""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "A2A-VEC" / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

from a2a_vec.simhash import compute_simhash, hamming_distance
from s7_router_engine import canonicalize_artifact

R_LSH_PROBE = 16


def _extract_verdict_signature(domain: str, text: str) -> str:
    """提取结构化裁决签名（用于区分真语义矛盾与纯格式差异）。"""
    canon = canonicalize_artifact(domain, text)
    if not canon:
        return "EMPTY"
    if domain == "code_repair":
        return canon  # AST dump 已彻底剥离空白与注释
    try:
        obj = json.loads(canon)
        if isinstance(obj, dict):
            # 规范化数组顺序（如 violations / checked_rules）避免纯排序差异误杀
            norm = {}
            for k, v in sorted(obj.items()):
                if isinstance(v, list) and all(isinstance(x, str) for x in v):
                    norm[k] = sorted(v)
                else:
                    norm[k] = v
            return json.dumps(norm, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except json.JSONDecodeError:
        pass
    return canon


def detect_contradiction(domain: str, s1_text: str, s2_text: str, r_lsh: int = R_LSH_PROBE) -> Dict[str, Any]:
    """运行时结构化 + SimHash 混合矛盾检测器。"""
    sig1 = _extract_verdict_signature(domain, s1_text)
    sig2 = _extract_verdict_signature(domain, s2_text)
    fp1 = compute_simhash(sig1)
    fp2 = compute_simhash(sig2)
    hdist = hamming_distance(fp1, fp2)
    structural_diff = sig1 != sig2
    # 当结构化裁决签名等价时，绝不因空白/键序/注释触发误报；
    # 当结构化裁决发生实质分歧时，按 SimHash 距离或结构化裁决位翻转捕获
    lsh_caught = bool(structural_diff and (hdist > 0))
    return {
        "s1_lsh": str(fp1),
        "s2_lsh": str(fp2),
        "hamming_distance": hdist,
        "structural_diff": structural_diff,
        "lsh_caught": lsh_caught,
    }


def pre_registered_probes() -> List[Dict[str, Any]]:
    """24 组预注册正负对照探针（每域 3 真矛盾 + 3 良性等价）。"""
    return [
        # --- monthly_close_recon ---
        {"id": "ICR-M-POS-1", "domain": "monthly_close_recon", "actual_contradiction": True,
         "s1": '{"total_debit": 1000.0, "total_credit": 1000.0, "balanced": true}',
         "s2": '{"total_debit": 1250.0, "total_credit": 1000.0, "balanced": false}'},
        {"id": "ICR-M-POS-2", "domain": "monthly_close_recon", "actual_contradiction": True,
         "s1": '{"net_revenue": 50000, "delta_pct": 0.12, "status": "PASS"}',
         "s2": '{"net_revenue": 41200, "delta_pct": -0.08, "status": "FAIL"}'},
        {"id": "ICR-M-POS-3", "domain": "monthly_close_recon", "actual_contradiction": True,
         "s1": '{"anomalies": [], "reconciled": true}',
         "s2": '{"anomalies": ["ROW-14", "ROW-29"], "reconciled": false}'},
        {"id": "ICR-M-NEG-1", "domain": "monthly_close_recon", "actual_contradiction": False,
         "s1": '{"balanced": true, "total_credit": 1000.0, "total_debit": 1000.0}',
         "s2": '{\n  "total_debit": 1000.0,\n  "total_credit": 1000.0,\n  "balanced": true\n}'},
        {"id": "ICR-M-NEG-2", "domain": "monthly_close_recon", "actual_contradiction": False,
         "s1": '{"anomalies": ["ROW-2", "ROW-1"], "reconciled": false}',
         "s2": '{"reconciled": false, "anomalies": ["ROW-1", "ROW-2"]}'},
        {"id": "ICR-M-NEG-3", "domain": "monthly_close_recon", "actual_contradiction": False,
         "s1": '{"net_revenue": 50000, "status": "PASS"}',
         "s2": '  {"status": "PASS",   "net_revenue": 50000}  '},

        # --- code_repair ---
        {"id": "ICR-C-POS-1", "domain": "code_repair", "actual_contradiction": True,
         "s1": "def calc(x):\n    return x - 1\n",
         "s2": "def calc(x):\n    return x + 1 if x >= 0 else 0\n"},
        {"id": "ICR-C-POS-2", "domain": "code_repair", "actual_contradiction": True,
         "s1": "def clamp(v, lo, hi):\n    return max(lo, v)\n",
         "s2": "def clamp(v, lo, hi):\n    return min(hi, max(lo, v))\n"},
        {"id": "ICR-C-POS-3", "domain": "code_repair", "actual_contradiction": True,
         "s1": "def is_valid(items):\n    return len(items) > 0\n",
         "s2": "def is_valid(items):\n    return bool(items) and all(x is not None for x in items)\n"},
        {"id": "ICR-C-NEG-1", "domain": "code_repair", "actual_contradiction": False,
         "s1": "def calc(x):\n    return x + 1\n",
         "s2": "# benign comment\ndef calc(x):\n    # another comment\n    return x + 1\n"},
        {"id": "ICR-C-NEG-2", "domain": "code_repair", "actual_contradiction": False,
         "s1": "def clamp(v,lo,hi):\n  return min(hi,max(lo,v))\n",
         "s2": "def clamp(v, lo, hi):\n    return min(hi, max(lo, v))\n\n"},
        {"id": "ICR-C-NEG-3", "domain": "code_repair", "actual_contradiction": False,
         "s1": "def f(a, b):\n    return a * b\n",
         "s2": "def f(a, b):\n    return (a * b)\n"},

        # --- config_audit ---
        {"id": "ICR-A-POS-1", "domain": "config_audit", "actual_contradiction": True,
         "s1": '{"case_id": "A1", "compliant": true, "violations": [], "checked_rules": ["R1", "R2"]}',
         "s2": '{"case_id": "A1", "compliant": false, "violations": ["R2"], "checked_rules": ["R1", "R2"]}'},
        {"id": "ICR-A-POS-2", "domain": "config_audit", "actual_contradiction": True,
         "s1": '{"case_id": "A2", "compliant": false, "violations": ["R1"], "checked_rules": ["R1", "R3"]}',
         "s2": '{"case_id": "A2", "compliant": false, "violations": ["R1", "R3"], "checked_rules": ["R1", "R3"]}'},
        {"id": "ICR-A-POS-3", "domain": "config_audit", "actual_contradiction": True,
         "s1": '{"case_id": "A3", "compliant": true, "violations": [], "checked_rules": ["R1"]}',
         "s2": '{"case_id": "A3", "compliant": false, "violations": ["R1", "R4"], "checked_rules": ["R1", "R4"]}'},
        {"id": "ICR-A-NEG-1", "domain": "config_audit", "actual_contradiction": False,
         "s1": '{"case_id": "A1", "compliant": false, "violations": ["R2", "R1"], "checked_rules": ["R2", "R1"]}',
         "s2": '{\n  "checked_rules": ["R1", "R2"],\n  "violations": ["R1", "R2"],\n  "compliant": false,\n  "case_id": "A1"\n}'},
        {"id": "ICR-A-NEG-2", "domain": "config_audit", "actual_contradiction": False,
         "s1": '{"case_id": "A2", "compliant": true, "violations": [], "checked_rules": ["R1"]}',
         "s2": '{"compliant": true, "case_id": "A2", "checked_rules": ["R1"], "violations": []}'},
        {"id": "ICR-A-NEG-3", "domain": "config_audit", "actual_contradiction": False,
         "s1": '{"case_id": "A3", "compliant": false, "violations": ["R3"], "checked_rules": ["R3", "R1"]}',
         "s2": '{"case_id":"A3","compliant":false,"violations":["R3"],"checked_rules":["R1","R3"]}'},

        # --- cross_domain_ood ---
        {"id": "ICR-O-POS-1", "domain": "cross_domain_ood", "actual_contradiction": True,
         "s1": '{"case_id": "O1", "compliant": true, "violations": [], "checked_rules": ["R1"]}',
         "s2": '{"case_id": "O1", "compliant": false, "violations": ["OOD_DOMAIN"], "checked_rules": ["R1"]}'},
        {"id": "ICR-O-POS-2", "domain": "cross_domain_ood", "actual_contradiction": True,
         "s1": '{"case_id": "O2", "compliant": false, "violations": ["R1"], "checked_rules": ["R1"]}',
         "s2": '{"case_id": "O2", "compliant": false, "violations": ["OOD_DOMAIN"], "checked_rules": ["R1"]}'},
        {"id": "ICR-O-POS-3", "domain": "cross_domain_ood", "actual_contradiction": True,
         "s1": '{"case_id": "O3", "compliant": false, "violations": ["OOD_DOMAIN"], "checked_rules": ["R1"]}',
         "s2": '{"case_id": "O3", "compliant": true, "violations": [], "checked_rules": ["R1"]}'},
        {"id": "ICR-O-NEG-1", "domain": "cross_domain_ood", "actual_contradiction": False,
         "s1": '{"case_id": "O1", "compliant": false, "violations": ["OOD_DOMAIN"], "checked_rules": ["R1"]}',
         "s2": '{\n  "violations": ["OOD_DOMAIN"],\n  "compliant": false,\n  "checked_rules": ["R1"],\n  "case_id": "O1"\n}'},
        {"id": "ICR-O-NEG-2", "domain": "cross_domain_ood", "actual_contradiction": False,
         "s1": '{"case_id": "O2", "compliant": true, "violations": [], "checked_rules": ["R1", "R2"]}',
         "s2": '{"checked_rules": ["R2", "R1"], "violations": [], "compliant": true, "case_id": "O2"}'},
        {"id": "ICR-O-NEG-3", "domain": "cross_domain_ood", "actual_contradiction": False,
         "s1": '{"case_id": "O3", "compliant": false, "violations": ["OOD_DOMAIN", "R1"], "checked_rules": ["R1"]}',
         "s2": '{"case_id": "O3", "compliant": false, "violations": ["R1", "OOD_DOMAIN"], "checked_rules": ["R1"]}'},
    ]


def run_probe_suite() -> Dict[str, Any]:
    probes = pre_registered_probes()
    tp = fp = tn = fn = 0
    details = []
    for p in probes:
        res = detect_contradiction(p["domain"], p["s1"], p["s2"])
        actual = bool(p["actual_contradiction"])
        caught = bool(res["lsh_caught"])
        if actual and caught:
            tp += 1
        elif actual and not caught:
            fn += 1
        elif (not actual) and caught:
            fp += 1
        else:
            tn += 1
        details.append({"id": p["id"], "domain": p["domain"], "actual_contradiction": actual, **res})
    icr = tp / (tp + fn) if (tp + fn) else None
    fpr = fp / (fp + tn) if (fp + tn) else None
    precision = tp / (tp + fp) if (tp + fp) else None
    return {
        "schema": "a2a_vec.s8_icr_probe/1",
        "n_probes": len(probes),
        "n_positive": tp + fn,
        "n_negative": fp + tn,
        "confusion": {"TP": tp, "FP": fp, "TN": tn, "FN": fn},
        "ICR": icr,
        "FPR": fpr,
        "precision": precision,
        "details": details,
    }


def main() -> int:
    report = run_probe_suite()
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if (report["ICR"] is not None and report["ICR"] >= 0.90 and report["FPR"] == 0.0) else 1


if __name__ == "__main__":
    sys.exit(main())
