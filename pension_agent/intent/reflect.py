"""答案数值校验。"""
import json
import logging
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from pension_agent.analytics.products import allowed_products
from pension_agent.config.constants import PRODUCTS, RISK_ORDER
from pension_agent.services.allocation import feasibility_adjustment, max_return_allocation, min_vol_allocation
from pension_agent.services.retirement import (
    expense_at_retirement,
    future_accumulation,
    future_accumulation_detail,
    required_reserve,
    required_reserve_detail,
    required_reserve_two_stage_detail,
    retirement_time_text,
)
from pension_agent.state import logger
from pension_agent.utils.helpers import _normalize_rate, _to_int
from pension_agent.utils.text import normalize_question


REFLECT_NUMERIC_INTENTS = frozenset({
    "retirement_expense",
    "required_reserve",
    "two_stage_required_reserve",
    "future_accumulation",
    "feasibility_adjustment",
    "min_vol_allocation",
    "max_return_allocation",
    "retirement_time",
})


def _first_int_in_text(text: str) -> Optional[int]:
    m = re.search(r"-?\d+", str(text or ""))
    return int(m.group(0)) if m else None


def reflect_numeric_answer(
    intent: str,
    client: Dict[str, Any],
    answer: str,
    data: Dict[str, Any],
    params: Dict[str, Any],
) -> tuple[str, Dict[str, Any]]:
    """轻量二次校验：不向用户暴露 trace；失败则用 detail 重组答案。"""
    trace: Dict[str, Any] = {"intent": intent, "passed": True, "calculation_trace": {}}
    if intent not in REFLECT_NUMERIC_INTENTS:
        return str(answer or ""), trace

    p = params or {}
    inflation = _normalize_rate(p.get("inflation"), 0.02)
    invest_rate = _normalize_rate(p.get("invest_rate"), 0.02)
    annual_rate = _normalize_rate(p.get("annual_rate"), invest_rate)
    life_exp = _to_int(p.get("life_expectancy"), 80)
    stage = p.get("two_stage_inflation") if isinstance(p.get("two_stage_inflation"), dict) else {}
    first_years = _to_int(stage.get("first_years"), 10)
    first_inflation = _normalize_rate(stage.get("first_inflation"), 0.02)
    second_inflation = _normalize_rate(stage.get("second_inflation"), 0.03)

    try:
        if intent == "retirement_time":
            canonical = retirement_time_text(client)
            if normalize_question(str(answer or "")) != normalize_question(canonical):
                trace["passed"] = False
                trace["calculation_trace"]["canonical"] = canonical
                return canonical, trace
            return answer, trace

        if intent == "retirement_expense":
            val = int(round(expense_at_retirement(client, inflation=inflation)))
            trace["calculation_trace"]["expense_retire"] = val
            if _first_int_in_text(answer) != val:
                trace["passed"] = False
                return f"{val}元", trace
            return answer, trace

        if intent == "required_reserve":
            det = required_reserve_detail(
                client,
                life_expectancy=life_exp,
                invest_rate=invest_rate,
                pre_inflation=inflation,
                post_inflation=inflation,
            )
            val = int(det["required"])
            trace["calculation_trace"]["detail"] = det
            if _first_int_in_text(answer) != val:
                trace["passed"] = False
                return f"{val}元", trace
            return answer, trace

        if intent == "two_stage_required_reserve":
            det = required_reserve_two_stage_detail(
                client,
                first_years=first_years,
                first_inflation=first_inflation,
                second_inflation=second_inflation,
                life_expectancy=life_exp,
                invest_rate=invest_rate,
            )
            val = int(det["required"])
            trace["calculation_trace"]["two_stage_detail"] = det
            if _first_int_in_text(answer) != val:
                trace["passed"] = False
                return f"{val}元", trace
            return answer, trace

        if intent == "future_accumulation":
            det = future_accumulation_detail(client, annual_rate=annual_rate)
            total = int(det["total"])
            trace["calculation_trace"]["future_detail"] = det
            if total != int(round(det["fv_asset"] + det["fv_surplus"])):
                trace["passed"] = False
            if _first_int_in_text(answer) != total:
                trace["passed"] = False
                return f"{total}元", trace
            return answer, trace

        if intent == "feasibility_adjustment":
            need = required_reserve(
                client,
                life_expectancy=life_exp,
                invest_rate=invest_rate,
                post_inflation=inflation,
            )
            have = future_accumulation(client, annual_rate=invest_rate)
            trace["calculation_trace"]["need"] = need
            trace["calculation_trace"]["have"] = have
            canonical = feasibility_adjustment(
                client,
                life_expectancy=life_exp,
                inflation=inflation,
                invest_rate=invest_rate,
            )
            ans = str(answer or "").strip()
            if have >= need and not ans.startswith("能"):
                trace["passed"] = False
                return canonical, trace
            if have < need and not ans.startswith("不能"):
                trace["passed"] = False
                return canonical, trace
            return answer, trace

        if intent == "max_return_allocation":
            canonical = max_return_allocation(client)
            client_risk = str(client.get("Rsk_Cd") or "")
            allowed = allowed_products(client_risk)
            best = max(allowed, key=lambda x: float(PRODUCTS[x]["annual_return"])) if allowed else ""
            trace["calculation_trace"]["best_allowed"] = best
            if best and best not in str(answer):
                trace["passed"] = False
                return canonical, trace
            return answer, trace

        if intent == "min_vol_allocation":
            canonical = min_vol_allocation(
                client,
                life_expectancy=life_exp,
                inflation=inflation,
                invest_rate=invest_rate,
            )
            req = required_reserve(
                client,
                life_expectancy=life_exp,
                invest_rate=invest_rate,
                post_inflation=inflation,
            )
            client_risk = str(client.get("Rsk_Cd") or "")
            products = allowed_products(client_risk)
            trace["calculation_trace"]["required_gap"] = req
            ok_pct = True
            if req > 0 and products:
                candidates: List[Dict[str, Any]] = []
                for product in products:
                    ar = float(PRODUCTS[product]["annual_return"])
                    full_fv = future_accumulation(client, annual_rate=ar)
                    if full_fv >= req and full_fv > 0:
                        candidates.append({"product": product, "risk": str(PRODUCTS[product]["risk"]), "full_fv": full_fv})
                if candidates:
                    candidates.sort(
                        key=lambda x: (RISK_ORDER.get(x["risk"], 99), float(PRODUCTS[str(x["product"])]["annual_return"]))
                    )
                    main = candidates[0]
                    main_p = str(main["product"])
                    mfv = int(main["full_fv"])
                    main_pct = int(math.ceil(req / mfv * 100)) if mfv else 0
                    main_pct = min(max(main_pct, 0), 100)
                    m = re.search(re.escape(main_p) + r"配置(\d+)%", str(answer))
                    if m and int(m.group(1)) != main_pct:
                        ok_pct = False
            if not ok_pct or normalize_question(str(answer)) != normalize_question(canonical):
                trace["passed"] = False
                return canonical, trace
            return answer, trace

    except Exception:
        logger.exception("reflect_numeric_answer failed intent=%s", intent)
        trace["passed"] = False
        trace["error"] = "reflect_failed"

    return str(answer or ""), trace
