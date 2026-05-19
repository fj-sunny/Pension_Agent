"""数值工具。"""
from typing import Any

def _normalize_rate(value: Any, default: float) -> float:
    try:
        v = float(value)
    except Exception:
        return float(default)
    if v > 1:
        v = v / 100.0
    return float(v)
def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(round(float(value)))
    except Exception:
        return default
