"""Skill 基础。"""
import re
from typing import Any, Dict, List, Optional

from pension_agent.services.client import get_client
from pension_agent.utils.helpers import _to_int
from pension_agent.memory.store import resolve_user_id
from pension_agent.utils.text import infer_basic_field

def is_complex_question(question: str, results: List[Dict[str, Any]], tool_calls: List[Dict[str, Any]]) -> bool:
    _ = results
    _ = tool_calls
    keywords = [
        "建议书",
        "报告",
        "规划书",
        "解释",
        "分析",
        "为什么",
        "如何",
        "怎么办",
        "方案",
        "配置",
        "建议",
        "对比",
        "原因",
    ]
    text = question or ""
    return any(k in text for k in keywords)


def _skill_ok(answer: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {"ok": True, "answer": str(answer), "data": data or {}}


def _skill_err(error: str) -> Dict[str, Any]:
    return {"ok": False, "answer": "", "error": error}


def _get_skill_client(arguments: Dict[str, Any], question: str = "") -> tuple[Optional[str], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    question_text = str(arguments.get("question") or question or "")
    user_id = _resolve_user_id(arguments, question_text)
    if not user_id:
        return None, None, _skill_err("missing_user_id")
    client = get_client(user_id)
    if not client:
        return user_id, None, _skill_err("client_not_found")
    return user_id, client, None


def _resolve_user_id(arguments: Dict[str, Any], question: str) -> Optional[str]:
    uid = str(arguments.get("user_id") or "").strip()
    if uid:
        m = re.search(r"[Vv]\s*([0-9]{6})", uid)
        if m:
            return f"V{m.group(1)}"
    return resolve_user_id(question)


def normalize_skill_args(name: str, args: Any, question: str) -> Dict[str, Any]:
    normalized: Dict[str, Any] = dict(args) if isinstance(args, dict) else {}
    normalized["question"] = question
    if not str(normalized.get("user_id") or "").strip():
        fallback_uid = resolve_user_id(question)
        if fallback_uid:
            normalized["user_id"] = fallback_uid
    if name == "get_basic_info" and not str(normalized.get("field") or "").strip():
        normalized["field"] = infer_basic_field(question)
    for key in ("inflation", "invest_rate", "annual_rate", "first_inflation", "second_inflation"):
        if key not in normalized:
            continue
        try:
            val = float(normalized[key])
            if val > 1:
                val = val / 100.0
            normalized[key] = val
        except Exception:
            continue
    return normalized
