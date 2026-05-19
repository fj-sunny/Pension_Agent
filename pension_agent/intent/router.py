"""问题结构化。"""
from typing import Any, Dict, Optional

from pension_agent.intent.detector import detect_intent, is_aggregate_intent, is_user_specific_intent
from pension_agent.memory.store import (
    _build_runtime_assumptions,
    extract_temporary_assumptions,
    get_user_memory,
    is_aggregate_question,
    resolve_user_id,
)
from pension_agent.services.client import get_client
from pension_agent.utils.text import extract_user_id, normalize_question

def ensure_client_or_not_found(user_id: Optional[str]) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not user_id or not str(user_id).strip():
        return None, "missing_user_id"
    client = get_client(str(user_id).strip())
    if not client:
        return None, "用户不存在"
    return client, None


def _basic_field_for_intent(intent: str) -> Optional[str]:
    return {
        "basic_age": "age",
        "basic_gender": "gender",
        "basic_risk": "risk",
        "basic_income": "income",
        "basic_expend": "expend",
        "basic_net_asset": "net_asset",
        "monthly_surplus": "surplus",
        "basic_pension": "pension",
        "enterprise_ann": "enterprise_ann",
        "basic_all": "all",
    }.get(intent)


def understand_question(question: str) -> Dict[str, Any]:
    """结构化理解：优先规则识别 15 类核心题型，供 rule_run / execute_skill 共用。"""
    raw = question or ""
    intent = detect_intent(raw)
    nq = normalize_question(raw)
    uid: Optional[str] = extract_user_id(raw)
    if not uid and not is_aggregate_question(raw):
        uid = resolve_user_id(raw)
    elif is_aggregate_question(raw):
        uid = None

    is_aggregate = is_aggregate_intent(intent)
    field = _basic_field_for_intent(intent)
    temp = extract_temporary_assumptions(raw)
    memory_uid = uid
    mem = get_user_memory(memory_uid) if memory_uid else {}
    runtime = _build_runtime_assumptions(raw, mem)
    params: Dict[str, Any] = {
        "inflation": runtime.get("inflation"),
        "invest_rate": runtime.get("invest_rate"),
        "annual_rate": runtime.get("annual_rate"),
        "life_expectancy": runtime.get("life_expectancy"),
        "two_stage_inflation": runtime.get("two_stage_inflation") or {},
    }
    if temp:
        params["temporary"] = temp

    confidence = 0.95 if intent != "unknown" else 0.25
    need_client = is_user_specific_intent(intent) and not is_aggregate

    if intent == "aggregate_count" and ("年龄" in nq or "岁" in nq):
        params["aggregate_subtype"] = "aggregate_count_age"
    elif intent == "aggregate_avg_age_equity_view":
        params["aggregate_subtype"] = "aggregate_avg_age_equity_view"
    plan: Dict[str, Any] = {
        "intent": intent,
        "user_id": uid,
        "is_aggregate": is_aggregate,
        "field": field,
        "params": params,
        "confidence": confidence,
        "need_client": need_client,
    }
    return plan
