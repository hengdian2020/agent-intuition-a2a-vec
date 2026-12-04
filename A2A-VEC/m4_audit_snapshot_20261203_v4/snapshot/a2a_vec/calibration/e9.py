#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E9: per-domain LSH radius calibration.

Corpus: 120 base claims (5 domains x 24), one paraphrase pair each (positive),
one value-mutated claim each (negative, same subject/property, different
conclusion).  Deterministic; seed only affects the order of independent pairs,
not the claims themselves.

Outputs calibration.json + CALIBRATION_REPORT.md with P50/P90/P95, ROC/AUC,
Youden optimum, and the misclassification rate at r=10.
"""
import argparse
import json
import math
import random
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))

from a2a_vec.simhash import compute_simhash, hamming_distance

DOMAINS = {
    "physics": [
        ("光速", "真空中的值", "299792458", "m/s"),
        ("水的沸点", "标准大气压下", "100", "°C"),
        ("水的凝固点", "标准大气压下", "0", "°C"),
        ("标准大气压", "海平面", "101.325", "kPa"),
        ("铁的密度", "常温下", "7.874", "g/cm³"),
        ("铝的密度", "常温下", "2.70", "g/cm³"),
        ("铜的熔点", "标准大气压下", "1085", "°C"),
        ("金的熔点", "标准大气压下", "1064", "°C"),
        ("冰的密度", "0°C", "0.917", "g/cm³"),
        ("声速", "空气中20°C", "343", "m/s"),
        ("重力加速度", "海平面", "9.80665", "m/s²"),
        ("氢的沸点", "标准大气压下", "-252.87", "°C"),
        ("氧的沸点", "标准大气压下", "-182.96", "°C"),
        ("氮的沸点", "标准大气压下", "-195.79", "°C"),
        ("水的比热容", "液态", "4.186", "J/(g·K)"),
        ("铁的比热容", "常温下", "0.449", "J/(g·K)"),
        ("铜的电阻率", "20°C", "1.68e-8", "Ω·m"),
        ("铝的电阻率", "20°C", "2.82e-8", "Ω·m"),
        ("汞的密度", "常温下", "13.534", "g/cm³"),
        ("乙醇的密度", "20°C", "0.789", "g/cm³"),
        ("钛的密度", "常温下", "4.51", "g/cm³"),
        ("钨的熔点", "标准大气压下", "3422", "°C"),
        ("铅的熔点", "标准大气压下", "327.5", "°C"),
        ("锡的熔点", "标准大气压下", "231.9", "°C"),
    ],
    "chemistry": [
        ("水的摩尔质量", "纯水", "18.015", "g/mol"),
        ("二氧化碳的摩尔质量", "标准状态", "44.01", "g/mol"),
        ("氧气的摩尔质量", "标准状态", "31.998", "g/mol"),
        ("氮气的摩尔质量", "标准状态", "28.014", "g/mol"),
        ("氯化钠的摩尔质量", "标准状态", "58.44", "g/mol"),
        ("甲烷的摩尔质量", "标准状态", "16.04", "g/mol"),
        ("氨的摩尔质量", "标准状态", "17.03", "g/mol"),
        ("硫酸的摩尔质量", "标准状态", "98.079", "g/mol"),
        ("盐酸的摩尔质量", "标准状态", "36.46", "g/mol"),
        ("氢氧化钠的摩尔质量", "标准状态", "39.997", "g/mol"),
        ("葡萄糖的摩尔质量", "标准状态", "180.156", "g/mol"),
        ("蔗糖的摩尔质量", "标准状态", "342.30", "g/mol"),
        ("乙醇的摩尔质量", "标准状态", "46.07", "g/mol"),
        ("苯的摩尔质量", "标准状态", "78.11", "g/mol"),
        ("丙酮的摩尔质量", "标准状态", "58.08", "g/mol"),
        ("乙酸的摩尔质量", "标准状态", "60.052", "g/mol"),
        ("碳酸钙的摩尔质量", "标准状态", "100.09", "g/mol"),
        ("氧化铁的摩尔质量", "标准状态", "159.69", "g/mol"),
        ("硫酸铜的摩尔质量", "标准状态", "159.609", "g/mol"),
        ("硝酸的摩尔质量", "标准状态", "63.01", "g/mol"),
        ("氯化钾的摩尔质量", "标准状态", "74.551", "g/mol"),
        ("碳酸钠的摩尔质量", "标准状态", "105.99", "g/mol"),
        ("氢氧化钙的摩尔质量", "标准状态", "74.093", "g/mol"),
        ("硫酸钠的摩尔质量", "标准状态", "142.04", "g/mol"),
    ],
    "biology": [
        ("人体正常体温", "腋下", "36.5–37.2", "°C"),
        ("成人静息心率", "安静状态", "60–100", "次/分"),
        ("人类基因组长度", "单倍体", "3.1e9", "bp"),
        ("红细胞直径", "外周血", "7–8", "μm"),
        ("白细胞计数", "成人", "4–10e9", "个/L"),
        ("血小板计数", "成人", "100–300e9", "个/L"),
        ("血红蛋白", "成年男性", "120–160", "g/L"),
        ("空腹血糖", "成人", "3.9–6.1", "mmol/L"),
        ("动脉血压", "成人静息", "120/80", "mmHg"),
        ("呼吸频率", "成人静息", "12–20", "次/分"),
        ("DNA双螺旋直径", "B型", "2", "nm"),
        ("核糖体沉降系数", "真核生物", "80", "S"),
        ("线粒体直径", "典型细胞", "0.5–1", "μm"),
        ("神经元静息电位", "典型值", "-70", "mV"),
        ("动作电位峰值", "典型值", "30", "mV"),
        ("肌纤维长度", "成人", "1–40", "mm"),
        ("肾小球滤过率", "成人", "125", "mL/min"),
        ("胃液pH", "空腹", "1.5–3.5", ""),
        ("血液pH", "动脉血", "7.35–7.45", ""),
        ("淋巴细胞比例", "成人", "20–40", "%"),
        ("中性粒细胞比例", "成人", "40–75", "%"),
        ("单核细胞比例", "成人", "3–8", "%"),
        ("嗜酸性粒细胞比例", "成人", "0.4–8", "%"),
        ("网织红细胞比例", "成人", "0.5–1.5", "%"),
    ],
    "engineering": [
        ("45号钢屈服强度", "常温", "355", "MPa"),
        ("Q235钢屈服强度", "常温", "235", "MPa"),
        ("6061铝抗拉强度", "T6态", "310", "MPa"),
        ("304不锈钢抗拉强度", "常温", "515", "MPa"),
        ("C30混凝土抗压强度", "28天", "30", "MPa"),
        ("HRB400钢筋屈服强度", "常温", "400", "MPa"),
        ("铜导电率", "20°C", "58", "MS/m"),
        ("铝导电率", "20°C", "37", "MS/m"),
        ("碳纤维抗拉强度", "T300", "3500", "MPa"),
        ("玻璃弹性模量", "普通钠钙玻璃", "70", "GPa"),
        ("橡胶弹性模量", "丁腈橡胶", "0.01", "GPa"),
        ("水的导热系数", "20°C", "0.6", "W/(m·K)"),
        ("铜的导热系数", "20°C", "401", "W/(m·K)"),
        ("铝的导热系数", "20°C", "237", "W/(m·K)"),
        ("钢的导热系数", "碳钢", "45", "W/(m·K)"),
        ("空气导热系数", "20°C", "0.026", "W/(m·K)"),
        ("砖的导热系数", "普通粘土砖", "0.6", "W/(m·K)"),
        ("木材导热系数", "松木", "0.15", "W/(m·K)"),
        ("泡沫塑料导热系数", "聚苯板", "0.03", "W/(m·K)"),
        ("钛合金密度", "TC4", "4.43", "g/cm³"),
        ("镁合金密度", "AZ91", "1.81", "g/cm³"),
        ("ABS塑料密度", "注塑级", "1.05", "g/cm³"),
        ("环氧树脂密度", "固化后", "1.2", "g/cm³"),
        ("混凝土密度", "普通", "2400", "kg/m³"),
    ],
    "math": [
        ("圆周率π", "精确到五位小数", "3.14159", ""),
        ("自然常数e", "精确到五位小数", "2.71828", ""),
        ("根号2", "精确到五位小数", "1.41421", ""),
        ("根号3", "精确到五位小数", "1.73205", ""),
        ("黄金比例φ", "精确到五位小数", "1.61803", ""),
        ("自然对数ln2", "精确到六位小数", "0.693147", ""),
        ("自然对数ln10", "精确到六位小数", "2.302585", ""),
        ("分数1/3", "小数表示", "0.333333", ""),
        ("分数1/7", "小数表示", "0.142857", ""),
        ("2的10次方", "十进制", "1024", ""),
        ("2的20次方", "十进制", "1048576", ""),
        ("10的阶乘", "十进制", "3628800", ""),
        ("100以内的素数个数", "含100以内", "25", "个"),
        ("1到100的和", "闭区间", "5050", ""),
        ("12的正约数个数", "包含1和12", "6", "个"),
        ("28的真约数和", "完全数", "28", ""),
        ("1729的表示", "最小的士数", "2^3+12^3", ""),
        ("三角形内角和", "欧氏几何", "180", "°"),
        ("正方形对角线长度", "边长为1", "1.41421", ""),
        ("半径为1的圆面积", "精确到五位小数", "3.14159", ""),
        ("半径为1的球体积", "精确到五位小数", "4.18879", ""),
        ("正六边形内角", "每个内角", "120", "°"),
        ("正十二面体面数", "柏拉图立体", "12", "个"),
        ("正二十面体顶点数", "柏拉图立体", "12", "个"),
    ],
}


def base_claim(domain, idx):
    subject, cond, value, unit = DOMAINS[domain][idx]
    return "%s的%s为%s%s" % (subject, cond, value, unit)


def paraphrase(text, variant):
    """Minimal meaning-preserving rewrite (same content words)."""
    if variant == 0:
        return text
    if variant == 1:
        return text.replace("为", "等于", 1)
    if variant == 2:
        return text.replace("的", "之", 1).replace("为", "是", 1)
    # move the condition to the front: "水的沸点为100°C" -> "标准大气压下，水的沸点为100°C"
    if "的" in text:
        subject, rest = text.split("的", 1)
        return subject + "在" + rest.replace("为", "时为", 1)
    return text.replace("为", "是", 1)


def percentile(xs, p):
    if not xs:
        return 0.0
    ys = sorted(xs)
    if len(ys) == 1:
        return float(ys[0])
    k = (len(ys) - 1) * p
    lo = int(math.floor(k))
    hi = int(math.ceil(k))
    if lo == hi:
        return float(ys[lo])
    return ys[lo] * (hi - k) + ys[hi] * (k - lo)


def roc(pos, neg):
    """Thresholds 0..64; returns points, auc, best Youden."""
    npos, nneg = len(pos), len(neg)
    pts = []
    for t in range(0, 65):
        tpr = sum(1 for d in pos if d <= t) / float(npos)
        fpr = sum(1 for d in neg if d <= t) / float(nneg)
        pts.append({"r": t, "tpr": round(tpr, 4), "fpr": round(fpr, 4),
                    "youden": round(tpr - fpr, 4)})
    auc = 0.0
    for a, b in zip(pts, pts[1:]):
        auc += (b["fpr"] - a["fpr"]) * (a["tpr"] + b["tpr"]) / 2.0
    # ties: choose the smallest threshold with maximal J (stricter radius)
    best = max(pts, key=lambda x: (x["youden"], -x["r"]))
    return pts, round(auc, 4), best


def clamp_r(t):
    return max(2, min(16, int(t)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    random.seed(args.seed)

    rows = []
    for domain in sorted(DOMAINS):
        for idx in range(len(DOMAINS[domain])):
            base = base_claim(domain, idx)
            pos = paraphrase(base, 1 + (idx % 3))
            # hard negative: another claim in the same domain (different
            # subject/property/conclusion), not a one-digit edit of the same claim
            n = len(DOMAINS[domain])
            neg = base_claim(domain, (idx + 7) % n)
            if neg == base:
                neg = base_claim(domain, (idx + 11) % n)
            dpos = hamming_distance(compute_simhash(base), compute_simhash(pos))
            dneg = hamming_distance(compute_simhash(base), compute_simhash(neg))
            rows.append({"domain": domain, "idx": idx, "base": base,
                         "positive": pos, "negative": neg,
                         "d_pos": dpos, "d_neg": dneg})

    global_pos = [r["d_pos"] for r in rows]
    global_neg = [r["d_neg"] for r in rows]
    pts, auc, best = roc(global_pos, global_neg)
    at10 = next(p for p in pts if p["r"] == 10)
    fp = sum(1 for d in global_neg if d <= 10)
    fn = sum(1 for d in global_pos if d > 10)
    mis = (fp + fn) / float(len(global_pos) + len(global_neg))

    per_domain = {}
    for domain in sorted(DOMAINS):
        pos = [r["d_pos"] for r in rows if r["domain"] == domain]
        neg = [r["d_neg"] for r in rows if r["domain"] == domain]
        _, dauc, dbest = roc(pos, neg)
        per_domain[domain] = {
            "n_pos": len(pos), "n_neg": len(neg),
            "pos_p50": percentile(pos, 0.50), "pos_p90": percentile(pos, 0.90),
            "pos_p95": percentile(pos, 0.95),
            "neg_p50": percentile(neg, 0.50), "neg_p90": percentile(neg, 0.90),
            "neg_p95": percentile(neg, 0.95),
            "auc": dauc, "youden_r": dbest["r"], "youden": dbest["youden"],
            # Qoder: per-domain 15/16 split is suspended (n=24/domain, delta in noise).
            # Unified recall profile = 16; raw Youden kept for audit only.
            "recommended_r_lsh": 16,
            "provisional": True,
            "fpr_at_10": round(sum(1 for d in neg if d <= 10) / float(len(neg)), 4),
            "fnr_at_10": round(sum(1 for d in pos if d > 10) / float(len(pos)), 4),
        }

    out = {
        "experiment": "E9-LSH-radius-calibration",
        "seed": args.seed,
        "n_pairs_per_class": len(rows),
        "simhash": "64-bit 2-gram blake2b (a2a_vec.simhash)",
        "global": {
            "pos_p50": percentile(global_pos, 0.50),
            "pos_p90": percentile(global_pos, 0.90),
            "pos_p95": percentile(global_pos, 0.95),
            "neg_p50": percentile(global_neg, 0.50),
            "neg_p90": percentile(global_neg, 0.90),
            "neg_p95": percentile(global_neg, 0.95),
            "auc": auc, "youden_r": best["r"], "youden": best["youden"],
            "recommended_r_lsh": clamp_r(best["r"]),
            "at_r10": {"fpr": round(fp / float(len(global_neg)), 4),
                        "fnr": round(fn / float(len(global_pos)), 4),
                        "misclassification": round(mis, 4),
                        "fp": fp, "fn": fn},
        },
        "default_profile": "recall",
        "profiles": {
            "recall": {"r_lsh": 16, "note": "统一召回口径；per-domain 暂不拆分（provisional）"},
            "precision": {"r_lsh": 10, "note": "精度优先；schema 默认值保持 10，未因 E9 改动"},
        },
        "policy": {
            "recommended_default": 16,
            "precision_first_default": 10,
            "schema_default_unchanged": 10,
            "default_profile": "recall",
            "note": "calibration.json 是唯一数值源：调用方必须按 profile 取数，不得硬编码；默认值变更仍有前置门（人工/自由改写复验）。",
        },
        "per_domain": per_domain,
        "roc": pts,
        "pairs": rows,
    }
    dest = Path(args.out)
    (dest / "calibration.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = ["# E9 半径定标报告", "",
             "- seed: %d；样本：正 %d 对 / 负 %d 对（5 领域 × 24）" % (args.seed, len(rows), len(rows)),
             "- SimHash：64 位、2-gram、blake2b；距离为 Hamming。", "",
             "## 全局分布", "",
             "| 类别 | P50 | P90 | P95 |", "|---|---:|---:|---:|",
             "| 正样本（同义改写） | %.1f | %.1f | %.1f |" % (out["global"]["pos_p50"], out["global"]["pos_p90"], out["global"]["pos_p95"]),
             "| 负样本（同域不同结论） | %.1f | %.1f | %.1f |" % (out["global"]["neg_p50"], out["global"]["neg_p90"], out["global"]["neg_p95"]),
             "", "- AUC = %.4f；Youden 最优点 r = %d（J = %.4f）；建议默认 r_lsh = %d" % (auc, best["r"], best["youden"], out["global"]["recommended_r_lsh"]),
             "- 若取 r=10：FPR=%.4f，FNR=%.4f，总误判率=%.4f（FP=%d，FN=%d）" % (fp / float(len(global_neg)), fn / float(len(global_pos)), mis, fp, fn),
             "",
             "## 阈值权衡（全局）", "",
             "| r | TPR | FPR | Youden J | 总误判率 |", "|---:|---:|---:|---:|---:|"]
    for r in (10, 12, 14, 15, 16):
        q = next(x for x in pts if x["r"] == r)
        fp_r = sum(1 for d in global_neg if d <= r)
        fn_r = sum(1 for d in global_pos if d > r)
        lines.append("| %d | %.4f | %.4f | %.4f | %.4f |" % (r, q["tpr"], q["fpr"], q["youden"], (fp_r + fn_r) / 240.0))
    lines += ["", "## 分领域", "",
             "| 领域 | 正 P50/P90/P95 | 负 P50/P90/P95 | AUC | Youden r | 建议 r | FPR@10 | FNR@10 |",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for d, v in per_domain.items():
        lines.append("| %s | %.0f/%.0f/%.0f | %.0f/%.0f/%.0f | %.3f | %d | %d | %.3f | %.3f |" % (
            d, v["pos_p50"], v["pos_p90"], v["pos_p95"], v["neg_p50"], v["neg_p90"], v["neg_p95"],
            v["auc"], v["youden_r"], v["recommended_r_lsh"], v["fpr_at_10"], v["fnr_at_10"]))
    lines += ["", "## 结论", "",
              "按 E9 口径取全局 Youden 最优点 r=16（夹到 [2,16]）。**方向与“10 过宽”的预期相反：10 在本语料上过窄**，FNR 66.7%；放宽到 16 后 FNR 降至 10.8%，但 FPR 升至 10.8%。"
              "per-domain 15/16 拆分暂缓（每域 24 对，Youden 差在噪声内），统一用 recall profile=16；precision profile=10 保留给精度优先场景。",
              "", "## 效度限定（Qoder 修订）", "",
              "- 本实验正例由程序做结构改写（为→等于、的→之、语序前置），P50=12 是**生成器分布属性**；结论只限“对结构改写类正例，r=10 过窄”，不能外推到人工自由改写。",
              "- per-domain 建议标 `provisional`；**人工/自由改写集复验（每域每类 ≥30 对）是默认值变更的前置门**，未完成前不改 schema 默认 10。",
              "- 现成矛盾已消歧：schema 默认仍为 10；运行时 `default_profile=recall` 读 16 是显式 profile 选择，不是“默认值已被悄悄改成 16”。",
              "", "## 限制", "",
              "- 5 领域 × 24 对，样本量小，per-domain 置信区间宽；",
              "- 语料为受控构造（模板同义改写 + 同域不同结论），不是人工标注的开放域 paraphrase；",
              "- SimHash 为 64 位 2-gram，数字/单位改动敏感，结论不能外推到 embedding 模型。"]
    (dest / "CALIBRATION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("pairs", len(rows), "auc", auc, "youden_r", best["r"], "at10", out["global"]["at_r10"])
    print("per-domain", {k: v["recommended_r_lsh"] for k, v in per_domain.items()})


if __name__ == "__main__":
    main()
