"""Skill 实现。"""
import re
from typing import Any, Dict

from pension_agent.analytics.behavior import aggregate_behavior_stat, behavior_preference, purchase_prediction
from pension_agent.analytics.parsers import aggregate_avg_age_equity_view, aggregate_avg_field, aggregate_count_general
from pension_agent.intent.detector import detect_intent
from pension_agent.memory.store import get_user_memory, update_memory_from_question
from pension_agent.services.allocation import feasibility_adjustment, max_return_allocation, min_vol_allocation
from pension_agent.services.client import get_client
from pension_agent.services.report import basic_all_summary, generate_report
from pension_agent.services.retirement import (
    expense_at_retirement, future_accumulation, required_reserve,
    required_reserve_two_stage_inflation, retirement_time_text,
)
from pension_agent.skills.base import _get_skill_client, _skill_err, _skill_ok, normalize_skill_args
from pension_agent.skills.context import build_context_pack, compose_open_advice_with_llm, fallback_open_advice
from pension_agent.utils.helpers import _normalize_rate, _to_int

def skill_get_basic_info(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    field = str(arguments.get("field") or "").strip()
    if field == "age":
        return _skill_ok(f"{_to_int(client.get('Age'))}岁", {"user_id": user_id, "field": field})
    if field == "gender":
        return _skill_ok(str(client.get("Gender") or ""), {"user_id": user_id, "field": field})
    if field == "risk":
        return _skill_ok(str(client.get("Rsk_Cd") or ""), {"user_id": user_id, "field": field})
    if field == "income":
        return _skill_ok(f"{_to_int(client.get('Monthly_Income'))}元", {"user_id": user_id, "field": field})
    if field == "expend":
        return _skill_ok(f"{_to_int(client.get('Monthly_Expend'))}元", {"user_id": user_id, "field": field})
    if field == "net_asset":
        return _skill_ok(f"{_to_int(client.get('Net_Asset'))}元", {"user_id": user_id, "field": field})
    if field == "surplus":
        surplus = _to_int(client.get("Monthly_Income")) - _to_int(client.get("Monthly_Expend"))
        return _skill_ok(f"{surplus}元", {"user_id": user_id, "field": field})
    if field == "pension":
        return _skill_ok(f"{_to_int(client.get('Pension'))}元", {"user_id": user_id, "field": field})
    if field == "enterprise_ann":
        return _skill_ok(f"{_to_int(client.get('Enterprise_Ann'))}元", {"user_id": user_id, "field": field})
    if field == "all":
        return _skill_ok(basic_all_summary(client), {"user_id": user_id, "field": field})
    return _skill_err("invalid_field")


def skill_count_clients_by_age(arguments: Dict[str, Any]) -> Dict[str, Any]:
    op = str(arguments.get("op") or "")
    if op not in {">=", ">", "<=", "<"}:
        return _skill_err("invalid_op")
    age = arguments.get("age")
    try:
        age_int = int(age)
    except Exception:
        return _skill_err("invalid_age")
    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE Age {op} %s"
    row = fetch_one(sql, (age_int,))
    if not row or row.get("cnt") is None:
        return _skill_err("query_failed")
    cnt = int(row["cnt"])
    return _skill_ok(f"{cnt}个", {"count": cnt, "op": op, "age": age_int})


def skill_count_clients_by_risk(arguments: Dict[str, Any]) -> Dict[str, Any]:
    risk = str(arguments.get("risk") or "").upper()
    if not re.fullmatch(r"R[1-5]", risk):
        return _skill_err("invalid_risk")
    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE Rsk_Cd=%s"
    row = fetch_one(sql, (risk,))
    if not row or row.get("cnt") is None:
        return _skill_err("query_failed")
    cnt = int(row["cnt"])
    return _skill_ok(f"{cnt}个", {"count": cnt, "risk": risk})


def skill_count_clients_by_gender(arguments: Dict[str, Any]) -> Dict[str, Any]:
    gender = str(arguments.get("gender") or "")
    if gender not in ("男", "女"):
        return _skill_err("invalid_gender")
    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE Gender=%s"
    row = fetch_one(sql, (gender,))
    if not row or row.get("cnt") is None:
        return _skill_err("query_failed")
    cnt = int(row["cnt"])
    return _skill_ok(f"{cnt}个", {"count": cnt, "gender": gender})


def skill_avg_age_of_equity_viewers(arguments: Dict[str, Any]) -> Dict[str, Any]:
    val = arguments.get("min_view_count")
    try:
        n = int(val)
    except Exception:
        return _skill_err("invalid_min_view_count")
    question = f"浏览权益类产品在{n}次及以上的客户，他们的平均年龄是多大？"
    answer = aggregate_avg_age_equity_view(question)
    if not answer:
        return _skill_err("query_failed")
    return _skill_ok(answer, {"min_view_count": n})


def skill_analyze_behavior_preference(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, _, err = _get_skill_client(arguments)
    if err:
        return err
    assert user_id is not None
    ans = behavior_preference(user_id)
    if not ans:
        return _skill_err("query_failed")
    return _skill_ok(ans, {"user_id": user_id})


def skill_predict_purchase_product(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert user_id is not None and client is not None
    ans = purchase_prediction(user_id, client=client)
    if not ans:
        return _skill_err("query_failed")
    return _skill_ok(ans, {"user_id": user_id})


def skill_calculate_retirement_time(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    return _skill_ok(retirement_time_text(client), {"user_id": user_id})


def skill_calculate_retirement_expense(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    val = expense_at_retirement(client, inflation=_normalize_rate(assumptions["inflation"], 0.02))
    return _skill_ok(f"{val}元", {"user_id": user_id, "expense": val})


def skill_calculate_required_reserve(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    life_expectancy = _to_int(arguments.get("life_expectancy"), assumptions["life_expectancy"])
    inflation = _normalize_rate(arguments.get("inflation"), assumptions["inflation"])
    invest_rate = _normalize_rate(arguments.get("invest_rate"), assumptions["invest_rate"])
    val = required_reserve(
        client,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
        post_inflation=inflation,
    )
    return _skill_ok(
        f"{val}元",
        {
            "user_id": user_id,
            "required": val,
            "life_expectancy": life_expectancy,
            "inflation": inflation,
            "invest_rate": invest_rate,
        },
    )


def skill_calculate_two_stage_required_reserve(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    two_stage = assumptions.get("two_stage_inflation") or {}
    first_years = _to_int(arguments.get("first_years"), _to_int(two_stage.get("first_years"), 10))
    first_inflation = _normalize_rate(arguments.get("first_inflation"), _normalize_rate(two_stage.get("first_inflation"), 0.02))
    second_inflation = _normalize_rate(arguments.get("second_inflation"), _normalize_rate(two_stage.get("second_inflation"), 0.03))
    life_expectancy = _to_int(arguments.get("life_expectancy"), assumptions["life_expectancy"])
    invest_rate = _normalize_rate(arguments.get("invest_rate"), assumptions["invest_rate"])
    required_int = required_reserve_two_stage_inflation(
        client,
        first_years=first_years,
        first_inflation=first_inflation,
        second_inflation=second_inflation,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
    )
    return _skill_ok(
        f"{required_int}元",
        {
            "user_id": user_id,
            "required": required_int,
            "first_years": first_years,
            "first_inflation": first_inflation,
            "second_inflation": second_inflation,
            "life_expectancy": life_expectancy,
            "invest_rate": invest_rate,
        },
    )


def skill_calculate_future_accumulation(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    annual_rate = _normalize_rate(arguments.get("annual_rate"), assumptions["annual_rate"])
    val = future_accumulation(client, annual_rate=annual_rate)
    return _skill_ok(f"{val}元", {"user_id": user_id, "total": val, "annual_rate": annual_rate})


def skill_check_feasibility_and_adjust(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    ans = feasibility_adjustment(
        client,
        life_expectancy=_to_int(assumptions["life_expectancy"], 80),
        inflation=_normalize_rate(assumptions["inflation"], 0.02),
        invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
    )
    return _skill_ok(ans, {"user_id": user_id})


def skill_recommend_max_return_allocation(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    if assumptions.get("allocation_preference") == "最小化风险波动":
        ans = min_vol_allocation(
            client,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            inflation=_normalize_rate(assumptions["inflation"], 0.02),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
    else:
        ans = max_return_allocation(client)
    if not ans:
        return _skill_err("allocation_failed")
    return _skill_ok(ans, {"user_id": user_id})


def skill_recommend_min_vol_allocation(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(question, memory)
    ans = min_vol_allocation(
        client,
        life_expectancy=_to_int(assumptions["life_expectancy"], 80),
        inflation=_normalize_rate(assumptions["inflation"], 0.02),
        invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
    )
    if not ans:
        return _skill_err("allocation_failed")
    return _skill_ok(ans, {"user_id": user_id})


def skill_recommend_longevity_product(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, _, err = _get_skill_client(arguments)
    if err:
        return err
    life_expectancy = _to_int(arguments.get("life_expectancy"), 90)
    return _skill_ok("年金险", {"user_id": user_id, "life_expectancy": life_expectancy})


def skill_generate_pension_report(arguments: Dict[str, Any]) -> Dict[str, Any]:
    user_id, client, err = _get_skill_client(arguments)
    if err:
        return err
    assert client is not None
    question = str(arguments.get("question") or "")
    memory = get_user_memory(user_id)
    if _is_hypothetical_question(question):
        runtime_memory = dict(memory)
        assumptions = _build_runtime_assumptions(question, memory)
        le = assumptions.get("life_expectancy")
        if le is not None:
            runtime_memory["life_expectancy_view"] = _to_int(le, 80)
        if assumptions.get("allocation_preference"):
            runtime_memory["allocation_preference"] = assumptions["allocation_preference"]
        runtime_memory["_inflation"] = _normalize_rate(assumptions.get("inflation"), 0.02)
        runtime_memory["_invest_rate"] = _normalize_rate(assumptions.get("invest_rate"), 0.02)
    else:
        assumptions = _build_runtime_assumptions(question, memory)
        runtime_memory = dict(memory)
        if assumptions.get("allocation_preference"):
            runtime_memory["allocation_preference"] = assumptions["allocation_preference"]
        if assumptions.get("life_expectancy"):
            runtime_memory["life_expectancy_view"] = _to_int(assumptions["life_expectancy"], 80)
        runtime_memory["_inflation"] = _normalize_rate(assumptions.get("inflation"), 0.02)
        runtime_memory["_invest_rate"] = _normalize_rate(assumptions.get("invest_rate"), 0.02)
    ans = generate_report(client, memory=runtime_memory)
    if not ans:
        return _skill_err("report_failed")
    return _skill_ok(ans, {"user_id": user_id})


def skill_rule_fallback(arguments: Dict[str, Any]) -> Dict[str, Any]:
    from pension_agent.agent.rule_engine import rule_run

    question = str(arguments.get("question") or "")
    ans = rule_run(question)
    if not ans:
        return _skill_err("fallback_no_answer")
    return _skill_ok(ans, {"route": "rule_fallback"})
