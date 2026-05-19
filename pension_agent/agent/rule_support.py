"""规则引擎辅助。"""
from typing import Any, Dict, Tuple

from pension_agent.intent.reflect import reflect_numeric_answer
from pension_agent.memory.store import _build_runtime_assumptions, _is_hypothetical_question, get_user_memory
from pension_agent.utils.helpers import _normalize_rate, _to_int

def _reflect_params_from_assumptions(assumptions: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "inflation": assumptions.get("inflation"),
        "invest_rate": assumptions.get("invest_rate"),
        "annual_rate": assumptions.get("annual_rate"),
        "life_expectancy": assumptions.get("life_expectancy"),
        "two_stage_inflation": assumptions.get("two_stage_inflation") or {},
    }


def _apply_reflect(intent: str, client: Dict[str, Any], answer: str, assumptions: Dict[str, Any]) -> str:
    params = _reflect_params_from_assumptions(assumptions)
    out, trace = reflect_numeric_answer(intent, client, answer, {}, params)
    if not trace.get("passed", True):
        logger.debug(
            "reflect_numeric intent=%s trace=%s",
            intent,
            json.dumps(trace, ensure_ascii=False, default=str),
        )
    return out


def _runtime_memory_for_report(q: str, user_id: str) -> tuple[Dict[str, Any], Dict[str, Any]]:
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(q, memory)
    if _is_hypothetical_question(q):
        runtime_memory = dict(memory)
        le = assumptions.get("life_expectancy")
        if le is not None:
            runtime_memory["life_expectancy_view"] = _to_int(le, 80)
        if assumptions.get("allocation_preference"):
            runtime_memory["allocation_preference"] = assumptions["allocation_preference"]
        runtime_memory["_inflation"] = _normalize_rate(assumptions.get("inflation"), 0.02)
        runtime_memory["_invest_rate"] = _normalize_rate(assumptions.get("invest_rate"), 0.02)
        return runtime_memory, assumptions
    runtime_memory = dict(memory)
    if assumptions.get("allocation_preference"):
        runtime_memory["allocation_preference"] = assumptions["allocation_preference"]
    if assumptions.get("life_expectancy"):
        runtime_memory["life_expectancy_view"] = _to_int(assumptions["life_expectancy"], 80)
    runtime_memory["_inflation"] = _normalize_rate(assumptions.get("inflation"), 0.02)
    runtime_memory["_invest_rate"] = _normalize_rate(assumptions.get("invest_rate"), 0.02)
    return runtime_memory, assumptions
