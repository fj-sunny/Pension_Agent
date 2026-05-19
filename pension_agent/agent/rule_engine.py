"""规则引擎。"""
import re
from typing import Any, Dict, Optional

from pension_agent.agent.helpers import _has_aggregate_pattern
from pension_agent.agent.rule_support import _apply_reflect, _runtime_memory_for_report
from pension_agent.analytics.behavior import aggregate_behavior_stat, behavior_preference, purchase_prediction
from pension_agent.analytics.parsers import aggregate_avg_age_equity_view, aggregate_avg_field, aggregate_count_general
from pension_agent.intent.detector import detect_intent
from pension_agent.intent.router import ensure_client_or_not_found, understand_question
from pension_agent.memory.store import _build_runtime_assumptions, get_user_memory
from pension_agent.services.allocation import feasibility_adjustment, max_return_allocation, min_vol_allocation
from pension_agent.services.client import get_client
from pension_agent.services.report import basic_all_summary, generate_report
from pension_agent.services.retirement import (
    expense_at_retirement, future_accumulation, required_reserve,
    required_reserve_two_stage_inflation, retirement_time_text,
)
from pension_agent.skills.context import skill_contextual_open_advice
from pension_agent.utils.helpers import _normalize_rate, _to_int
from pension_agent.memory.store import resolve_user_id
from pension_agent.utils.text import extract_user_id, normalize_question

def rule_run(inf: str, plan: Optional[Dict[str, Any]] = None) -> str:
    q = (inf or "").strip()
    if plan is None:
        plan = understand_question(q)
    intent = str(plan.get("intent") or detect_intent(q))
    nq = normalize_question(q)

    if plan.get("is_aggregate"):
        user_id = None
        if intent == "aggregate_count":
            return aggregate_count_general(q)
        if intent == "aggregate_avg_age_equity_view":
            return aggregate_avg_age_equity_view(q)
        if intent == "aggregate_behavior_stat":
            return aggregate_behavior_stat(q)
        if intent == "aggregate_avg_field":
            return aggregate_avg_field(q)
        return aggregate_count_general(q)

    user_id = plan.get("user_id")
    if not user_id:
        user_id = extract_user_id(q) or resolve_user_id(q)
    if not user_id:
        if _has_aggregate_pattern(nq):
            return aggregate_count_general(q)
        return ""

    memory = get_user_memory(user_id)
    assumptions = _build_runtime_assumptions(q, memory)
    runtime_memory, _ = _runtime_memory_for_report(q, user_id)

    client, err = ensure_client_or_not_found(user_id)
    if err == "用户不存在":
        return "用户不存在"

    if intent == "behavior_preference":
        return behavior_preference(user_id)

    if intent == "purchase_prediction":
        return purchase_prediction(user_id, client=client)

    if intent == "longevity_product":
        return "年金险"

    assert client is not None

    if intent == "report":
        return generate_report(client, memory=runtime_memory)

    if intent == "open_advice":
        result = skill_contextual_open_advice({"question": q, "user_id": user_id})
        if result.get("ok") is True:
            return str(result.get("answer") or "")
        return "用户不存在" if str(result.get("error") or "") == "client_not_found" else ""

    if intent == "enterprise_ann":
        enterprise_ann = client.get("Enterprise_Ann")
        val = int(round(float(enterprise_ann or 0)))
        return f"{val}元"

    if intent == "basic_income":
        income = client.get("Monthly_Income")
        return "" if income is None else f"{int(round(float(income)))}元"

    if intent == "basic_expend":
        expend = client.get("Monthly_Expend")
        return "" if expend is None else f"{int(round(float(expend)))}元"

    if intent == "basic_net_asset":
        net_asset = client.get("Net_Asset")
        return "" if net_asset is None else f"{int(round(float(net_asset)))}元"

    if intent == "basic_gender":
        gender = client.get("Gender")
        return "" if gender is None else str(gender)

    if intent == "basic_all":
        return basic_all_summary(client)

    if intent == "max_return_allocation":
        ans = max_return_allocation(client)
        return _apply_reflect(intent, client, ans, assumptions)

    if intent == "min_vol_allocation":
        ans = min_vol_allocation(
            client,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            inflation=_normalize_rate(assumptions["inflation"], 0.02),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
        return _apply_reflect(intent, client, ans, assumptions)

    if intent == "feasibility_adjustment":
        ans = feasibility_adjustment(
            client,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            inflation=_normalize_rate(assumptions["inflation"], 0.02),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
        return _apply_reflect(intent, client, ans, assumptions)

    if intent == "basic_age":
        age = client.get("Age")
        return "" if age is None else f"{int(round(float(age)))}岁"

    if intent == "monthly_surplus":
        income = client.get("Monthly_Income")
        expend = client.get("Monthly_Expend")
        if income is None or expend is None:
            return ""
        surplus = float(income) - float(expend)
        return f"{int(round(surplus))}元"

    if intent == "basic_risk":
        rsk = client.get("Rsk_Cd")
        return "" if rsk is None else str(rsk)

    if intent == "basic_pension":
        pension = client.get("Pension")
        return "" if pension is None else f"{int(round(float(pension)))}元"

    if intent == "retirement_time":
        ans = retirement_time_text(client)
        return _apply_reflect(intent, client, ans, assumptions)

    if intent == "retirement_expense":
        ans = f"{expense_at_retirement(client, inflation=_normalize_rate(assumptions['inflation'], 0.02))}元"
        return _apply_reflect(intent, client, ans, assumptions)

    if intent == "two_stage_required_reserve":
        stage = assumptions.get("two_stage_inflation") or {}
        first_years = _to_int(stage.get("first_years"), 10)
        first_inflation = _normalize_rate(stage.get("first_inflation"), 0.02)
        second_inflation = _normalize_rate(stage.get("second_inflation"), 0.03)
        if not stage:
            years_m = re.search(r"(\d+)\s*年后", q) or re.search(r"前\s*(\d+)\s*年", q)
            if years_m:
                first_years = int(years_m.group(1))
            rate_m = re.search(r"(?:提升到|升到|提高到|变为|调到|涨到|升至)\D{0,3}(\d+(?:\.\d+)?)%", q)
            if rate_m:
                second_inflation = _normalize_rate(rate_m.group(1), 0.03)
        reflect_assume = dict(assumptions)
        reflect_assume["two_stage_inflation"] = {
            "first_years": first_years,
            "first_inflation": first_inflation,
            "second_inflation": second_inflation,
        }
        val = required_reserve_two_stage_inflation(
            client,
            first_years=first_years,
            first_inflation=first_inflation,
            second_inflation=second_inflation,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
        ans = f"{val}元"
        return _apply_reflect(intent, client, ans, reflect_assume)

    if intent == "required_reserve":
        ans = f"{required_reserve(client, life_expectancy=_to_int(assumptions['life_expectancy'], 80), invest_rate=_normalize_rate(assumptions['invest_rate'], 0.02), post_inflation=_normalize_rate(assumptions['inflation'], 0.02))}元"
        return _apply_reflect(intent, client, ans, assumptions)

    if intent == "future_accumulation":
        ans = f"{future_accumulation(client, annual_rate=_normalize_rate(assumptions['annual_rate'], 0.02))}元"
        return _apply_reflect(intent, client, ans, assumptions)

    # --- Aggressive fallback for unknown intent ---
    if any(k in nq for k in ["建议书", "规划书", "报告", "养老方案", "养老规划"]):
        return generate_report(client, memory=runtime_memory)
    if ("退休" in nq) and any(k in nq for k in ["积攒", "积累", "准备", "储备", "缺口"]):
        ans = f"{required_reserve(client, life_expectancy=_to_int(assumptions['life_expectancy'], 80), invest_rate=_normalize_rate(assumptions['invest_rate'], 0.02), post_inflation=_normalize_rate(assumptions['inflation'], 0.02))}元"
        return _apply_reflect("required_reserve", client, ans, assumptions)
    if "退休" in nq and any(k in nq for k in ["多久", "时间", "几年", "什么时候", "年龄", "几岁"]):
        ans = retirement_time_text(client)
        return _apply_reflect("retirement_time", client, ans, assumptions)
    if ("退休" in nq) and any(k in nq for k in ["花", "支出", "消费", "开销"]) and "积" not in nq:
        ans = f"{expense_at_retirement(client, inflation=_normalize_rate(assumptions['inflation'], 0.02))}元"
        return _apply_reflect("retirement_expense", client, ans, assumptions)
    if ("退休" in nq) and any(k in nq for k in ["攒", "积累", "存", "有多少钱"]):
        ans = f"{future_accumulation(client, annual_rate=_normalize_rate(assumptions['annual_rate'], 0.02))}元"
        return _apply_reflect("future_accumulation", client, ans, assumptions)
    if ("配置" in nq or "方案" in nq) and ("养老" in nq or "退休" in nq):
        ans = min_vol_allocation(
            client,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            inflation=_normalize_rate(assumptions["inflation"], 0.02),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
        return _apply_reflect("min_vol_allocation", client, ans, assumptions)
    if "行为" in nq or "偏好" in nq or "浏览" in nq:
        return behavior_preference(user_id)
    if "收益最大" in nq or "最大收益" in nq:
        ans = max_return_allocation(client)
        return _apply_reflect("max_return_allocation", client, ans, assumptions)
    if "最小化风险" in nq or "风险最小" in nq or "稳健" in nq:
        ans = min_vol_allocation(
            client,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            inflation=_normalize_rate(assumptions["inflation"], 0.02),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
        return _apply_reflect("min_vol_allocation", client, ans, assumptions)
    if "达成" in nq or "够不够" in nq or "能否" in nq:
        ans = feasibility_adjustment(
            client,
            life_expectancy=_to_int(assumptions["life_expectancy"], 80),
            inflation=_normalize_rate(assumptions["inflation"], 0.02),
            invest_rate=_normalize_rate(assumptions["invest_rate"], 0.02),
        )
        return _apply_reflect("feasibility_adjustment", client, ans, assumptions)
    if "购买" in nq and "预测" in nq or "最可能" in nq:
        return purchase_prediction(user_id, client=client)
    if "年金" in nq and "企业" in nq:
        return f"{int(round(float(client.get('Enterprise_Ann') or 0)))}元"
    if "收入" in nq and "支出" not in nq:
        return f"{_to_int(client.get('Monthly_Income'))}元"
    if "支出" in nq and "收入" not in nq and "退休" not in nq:
        return f"{_to_int(client.get('Monthly_Expend'))}元"
    if "性别" in nq:
        return str(client.get("Gender") or "")
    if "风险" in nq:
        return str(client.get("Rsk_Cd") or "")
    if "年龄" in nq or "几岁" in nq or "多大" in nq:
        return f"{_to_int(client.get('Age'))}岁"
    if "结余" in nq or "存多少" in nq:
        return f"{_to_int(client.get('Monthly_Income')) - _to_int(client.get('Monthly_Expend'))}元"
    if "退休金" in nq or "养老金" in nq or "社保" in nq:
        return f"{_to_int(client.get('Pension'))}元"

    return ""
