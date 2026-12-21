"""Offline normalizer from frozen s7_router_engine.py lines 111-126. No model imports."""
import ast
import json


def canonicalize_artifact(domain: str, text: str) -> str:
    """P1-2：结构化规范化产出（JSON 排序键 / Python AST 规范化），消除纯格式空白噪音。"""
    raw = (text or "").strip()
    if not raw:
        return ""
    if domain == "code_repair":
        try:
            tree = ast.parse(raw)
            return ast.dump(tree, include_attributes=False)
        except SyntaxError:
            return raw
    try:
        obj = json.loads(raw)
        return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except json.JSONDecodeError:
        return raw
