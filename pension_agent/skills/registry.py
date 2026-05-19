"""Skill 注册表与执行入口。"""
import json
from typing import Any, Callable, Dict

from pension_agent.skills.base import _skill_err
from pension_agent.skills.context import skill_contextual_open_advice
from pension_agent.skills.handlers import (
    skill_analyze_behavior_preference,
    skill_avg_age_of_equity_viewers,
    skill_calculate_future_accumulation,
    skill_calculate_required_reserve,
    skill_calculate_retirement_expense,
    skill_calculate_retirement_time,
    skill_calculate_two_stage_required_reserve,
    skill_check_feasibility_and_adjust,
    skill_count_clients_by_age,
    skill_count_clients_by_gender,
    skill_count_clients_by_risk,
    skill_generate_pension_report,
    skill_get_basic_info,
    skill_predict_purchase_product,
    skill_recommend_longevity_product,
    skill_recommend_max_return_allocation,
    skill_recommend_min_vol_allocation,
    skill_rule_fallback,
)
from pension_agent.state import logger

SKILL_REGISTRY: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "get_basic_info": skill_get_basic_info,
    "count_clients_by_age": skill_count_clients_by_age,
    "count_clients_by_risk": skill_count_clients_by_risk,
    "count_clients_by_gender": skill_count_clients_by_gender,
    "avg_age_of_equity_viewers": skill_avg_age_of_equity_viewers,
    "analyze_behavior_preference": skill_analyze_behavior_preference,
    "predict_purchase_product": skill_predict_purchase_product,
    "calculate_retirement_time": skill_calculate_retirement_time,
    "calculate_retirement_expense": skill_calculate_retirement_expense,
    "calculate_required_reserve": skill_calculate_required_reserve,
    "calculate_two_stage_required_reserve": skill_calculate_two_stage_required_reserve,
    "calculate_future_accumulation": skill_calculate_future_accumulation,
    "check_feasibility_and_adjust": skill_check_feasibility_and_adjust,
    "recommend_max_return_allocation": skill_recommend_max_return_allocation,
    "recommend_min_vol_allocation": skill_recommend_min_vol_allocation,
    "recommend_longevity_product": skill_recommend_longevity_product,
    "generate_pension_report": skill_generate_pension_report,
    "contextual_open_advice": skill_contextual_open_advice,
    "skill_rule_fallback": skill_rule_fallback,
}


def execute_skill(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    handler = SKILL_REGISTRY.get(name)
    if not handler:
        return _skill_err("unknown_skill")
    try:
        logger.info("execute_skill start name=%s args=%s", name, json.dumps(arguments, ensure_ascii=False))
        res = handler(arguments)
        logger.info("execute_skill result name=%s result=%s", name, json.dumps(res, ensure_ascii=False))
        if not isinstance(res, dict):
            return _skill_err("invalid_skill_result")
        if res.get("ok") is True:
            answer = str(res.get("answer") or "").strip()
            if not answer:
                return _skill_err("empty_answer")
            return res
        if res.get("ok") is False:
            err_code = str(res.get("error") or "")
            if err_code == "client_not_found":
                return {"ok": True, "answer": "用户不存在", "data": {}}
            if err_code == "missing_user_id":
                return {"ok": True, "answer": "无法回答", "data": {}}
            return res
        return _skill_err("invalid_skill_result")
    except Exception:
        logger.exception("execute_skill failed name=%s", name)
        return _skill_err("skill_execution_failed")
