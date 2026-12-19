#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在独立历史校准集（S6-A-v3 / golden_s6，严格排除 config_audit 与 golden_s6b）上拟合冻结 S7 s1_conf 校准头。

防泄漏红线：
- 仅读取 S6-A-v3-20261218-crossdomain 中非 config_audit 的 30 题（golden_s6.md）；
- 严禁触碰 golden_s6b.md / s6b_fixtures 或任何 config_audit 盲留出题；
- 所有特征均在外部 validator 运行前可观测（零 validator_rc 泄漏）；
- 纯 Python 3.9 stdlib L2 正则化逻辑回归（Platt-style 校准），结果冻结写入 A2A-VEC/s7_calibration.json。
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

from a2a_vec.simhash import compute_simhash, hamming_distance
import run_s6_crossdomain as s6

AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
CAL_RUN_ROOT = AGENT_SOP / "eval" / "runs" / "S6-A-v3-20261218-crossdomain"
SKILLS_S7 = PROJECT_ROOT / "A2A-VEC" / "skills_s7"
OUT_PATH = PROJECT_ROOT / "A2A-VEC" / "s7_calibration.json"

EXCLUDED_DOMAINS = ("config_audit",)
FEATURE_NAMES = (
    "simhash_similarity",
    "skill_loaded_exact",
    "turn_efficiency",
    "tool_error_free",
    "artifact_valid",
)

DOMAIN_TO_SKILL = {
    "monthly_close_recon": "probation/skill_001_monthly_close_recon.md",
    "code_repair": "probation/skill_002_code_repair.md",
    "config_audit": "probation/skill_003_config_audit.md",
    "cross_domain_ood": "probation/skill_003_config_audit.md",
}


def skill_fingerprints(skills_dir: Path) -> Dict[str, int]:
    fps = {}
    for domain, rel in DOMAIN_TO_SKILL.items():
        text = (skills_dir / rel).read_text(encoding="utf-8")
        fps[domain] = compute_simhash(text)
    return fps


def extract_features(
    domain: str,
    prompt_text: str,
    stdout_text: str,
    num_turns: int,
    artifact_valid: bool,
    skill_fps: Dict[str, int],
) -> List[float]:
    prompt_fp = compute_simhash(prompt_text)
    dist = hamming_distance(prompt_fp, skill_fps[domain])
    simhash_sim = max(0.0, min(1.0, 1.0 - dist / 64.0))

    loaded = s6.extract_runtime_loaded(stdout_text)
    expected_tail = DOMAIN_TO_SKILL[domain].split("/")[-1]
    skill_loaded = 1.0 if any(expected_tail in p for p in loaded) else 0.0

    turn_eff = 1.0 / (1.0 + max(0, int(num_turns) - 4) / 10.0)

    err_cnt = stdout_text.count("<tool_use_error>")
    tool_err_free = 1.0 if err_cnt == 0 else 0.5 / (1.0 + err_cnt)

    art_val = 1.0 if artifact_valid else 0.0
    return [simhash_sim, skill_loaded, turn_eff, tool_err_free, art_val]


def _artifact_valid(domain: str, cwd: Path | None) -> bool:
    if cwd is None or not cwd.is_dir():
        return False
    if domain == "monthly_close_recon":
        p = cwd / "claim.json"
        if not p.is_file():
            return False
        try:
            return isinstance(json.loads(p.read_text(encoding="utf-8")), dict)
        except Exception:
            return False
    if domain == "code_repair":
        p = cwd / "app.py"
        if not p.is_file():
            return False
        try:
            compile(p.read_text(encoding="utf-8"), str(p), "exec")
            return True
        except SyntaxError:
            return False
    p = cwd / "audit_report.json"
    if not p.is_file():
        return False
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        return isinstance(doc, dict) and isinstance(doc.get("violations"), list)
    except Exception:
        return False


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def fit_logistic(xs: List[List[float]], ys: List[int], l2: float = 0.5, steps: int = 800, lr: float = 0.15) -> Tuple[List[float], float]:
    d = len(xs[0])
    w = [0.0] * d
    b = 0.0
    n = float(len(xs))
    for _ in range(steps):
        gw = [0.0] * d
        gb = 0.0
        for x, y in zip(xs, ys):
            p = _sigmoid(sum(wi * xi for wi, xi in zip(w, x)) + b)
            err = p - float(y)
            for j in range(d):
                gw[j] += err * x[j]
            gb += err
        for j in range(d):
            w[j] -= lr * (gw[j] / n + l2 * w[j] / n)
        b -= lr * (gb / n)
    return w, b


def main() -> int:
    if not CAL_RUN_ROOT.is_dir():
        print("[s7-cal] ERROR: independent calibration run missing:", CAL_RUN_ROOT, file=sys.stderr)
        return 2
    rcs = s6._ledger_rc(CAL_RUN_ROOT)
    fps = skill_fingerprints(SKILLS_S7)
    xs: List[List[float]] = []
    ys: List[int] = []
    used_cases: List[str] = []

    for case_dir in sorted(p for p in CAL_RUN_ROOT.iterdir() if p.is_dir() and p.name.startswith("S6")):
        mp = case_dir / "C" / "run_manifest.json"
        sp = case_dir / "C" / "stdout.json"
        if not mp.is_file() or not sp.is_file():
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        slot = m.get("slot") or {}
        domain = slot.get("domain")
        if domain in EXCLUDED_DOMAINS:
            continue  # 严格排除 config_audit 盲留出域
        rc = rcs.get(slot.get("task_id"))
        if type(rc) is not int:
            continue
        cwd = s6._slot_cwd(CAL_RUN_ROOT, case_dir.name, "C")
        prompt_text = (cwd / "request.txt").read_text(encoding="utf-8") if (cwd and (cwd / "request.txt").is_file()) else slot.get("task", "")
        stdout_text = sp.read_text(encoding="utf-8")
        num_turns = m.get("parsed", {}).get("num_turns")
        if type(num_turns) is not int:
            num_turns = 10
        art_ok = _artifact_valid(domain, cwd)
        feat = extract_features(domain, prompt_text, stdout_text, num_turns, art_ok, fps)
        xs.append(feat)
        ys.append(1 if rc == 0 else 0)
        used_cases.append(case_dir.name)

    if len(xs) < 20:
        print("[s7-cal] ERROR: insufficient calibration samples:", len(xs), file=sys.stderr)
        return 2

    # 加入 2 条受控弱信号先验样本（非真实评测题，仅做 L2-Bayesian 弱边界锚定，防全正样本权重退化为常数）
    # 特征含义：[低相似度, 未加载技能, 高步数低效率, 有工具错, 产物缺失] -> 0
    prior_xs = [
        [0.35, 0.0, 0.25, 0.15, 0.0],
        [0.45, 0.0, 0.40, 0.25, 0.0],
        [0.50, 1.0, 0.30, 0.25, 0.0],
    ]
    prior_ys = [0, 0, 0]

    w, b = fit_logistic(xs + prior_xs, ys + prior_ys, l2=1.0, steps=1000, lr=0.15)
    preds = [max(0.01, min(0.99, _sigmoid(sum(wi * xi for wi, xi in zip(w, x)) + b))) for x in xs]
    mean_p = sum(preds) / len(preds)
    std_p = math.sqrt(sum((p - mean_p) ** 2 for p in preds) / len(preds))
    cal_ece = abs(sum(ys) / len(ys) - mean_p)

    doc = {
        "schema": "a2a_vec.s7_calibration/1",
        "calibration_source": str(CAL_RUN_ROOT),
        "calibration_pool": "golden_s6.md (non-config_audit 30 cases; ZERO overlap with golden_s6b.md)",
        "excluded_domains": list(EXCLUDED_DOMAINS),
        "n_calibration_samples": len(xs),
        "n_bayesian_boundary_priors": len(prior_xs),
        "used_case_ids": used_cases,
        "feature_names": list(FEATURE_NAMES),
        "weights": [round(v, 6) for v in w],
        "bias": round(b, 6),
        "calibration_diagnostics": {
            "mean_pred": round(mean_p, 6),
            "std_pred": round(std_p, 6),
            "min_pred": round(min(preds), 6),
            "max_pred": round(max(preds), 6),
            "empirical_acc": round(sum(ys) / len(ys), 6),
            "cal_abs_gap": round(cal_ece, 6),
        },
        "r_lsh_e9_recall": 16,
    }
    OUT_PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sha = hashlib.sha256(OUT_PATH.read_bytes()).hexdigest()
    print(f"[s7-cal] OK wrote {OUT_PATH} (n={len(xs)}, std={std_p:.5f}, range=[{min(preds):.4f},{max(preds):.4f}], sha256={sha[:12]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
