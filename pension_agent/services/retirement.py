"""退休测算。"""
import math
from typing import Any, Dict

from pension_agent.config.constants import CURRENT_MONTH, CURRENT_YEAR, MAX_DELAY_MONTHS, POLICY_START_MONTH, POLICY_START_YEAR
from pension_agent.utils.helpers import _normalize_rate, _to_int

def retirement_age_months(age: int, gender: str) -> int:
    age_int = int(round(float(age)))
    gender_text = str(gender or "")
    base_age_years = 60 if gender_text == "男" else 55

    birth_year = CURRENT_YEAR - age_int
    base_retire_year = birth_year + base_age_years

    months_since_policy_start = (
        (base_retire_year - POLICY_START_YEAR) * 12
        + (CURRENT_MONTH - POLICY_START_MONTH)
        + 1
    )
    if months_since_policy_start <= 0:
        delay_months = 0
    else:
        delay_months = (months_since_policy_start + 3) // 4
        if delay_months > MAX_DELAY_MONTHS:
            delay_months = MAX_DELAY_MONTHS

    return base_age_years * 12 + delay_months


def months_to_retire(client: Dict[str, Any]) -> int:
    age = client.get("Age")
    gender = client.get("Gender")
    if age is None or gender is None:
        return 0
    current_age_months = int(round(float(age))) * 12
    retire_age_m = retirement_age_months(int(round(float(age))), str(gender))
    remain = retire_age_m - current_age_months
    return remain if remain > 0 else 0


def retirement_time_text(client: Dict[str, Any]) -> str:
    remain_months = months_to_retire(client)
    years = remain_months // 12
    months = remain_months % 12

    if years > 0 and months > 0:
        return f"{years}年{months}个月"
    if years > 0:
        return f"{years}年"
    return f"{months}个月"


def expense_at_retirement(client: Dict[str, Any], inflation: float = 0.02) -> int:
    monthly_expend = client.get("Monthly_Expend")
    if monthly_expend is None:
        return 0
    n_months = months_to_retire(client)
    future_expense = float(monthly_expend) * ((1 + inflation / 12) ** n_months)
    return int(round(future_expense))


def required_reserve(
    client: Dict[str, Any],
    life_expectancy: int = 80,
    invest_rate: float = 0.02,
    post_inflation: float = 0.02,
) -> int:
    detail = required_reserve_detail(
        client=client,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
        pre_inflation=post_inflation,
        post_inflation=post_inflation,
    )
    return int(detail["required"])


def required_reserve_detail(
    client: Dict[str, Any],
    life_expectancy: int = 80,
    invest_rate: float = 0.02,
    pre_inflation: float = 0.02,
    post_inflation: float = 0.02,
) -> Dict[str, int]:
    age = client.get("Age")
    gender = client.get("Gender")
    if age is None or gender is None:
        return {
            "retire_age_months": 0,
            "post_months": 0,
            "expense_retire": 0,
            "living_pv": 0,
            "pension_pv": 0,
            "enterprise_ann": 0,
            "required": 0,
        }

    retire_age_m = retirement_age_months(int(round(float(age))), str(gender))
    post_months = life_expectancy * 12 - retire_age_m
    enterprise_ann_int = int(round(float(client.get("Enterprise_Ann") or 0)))
    if post_months <= 0:
        return {
            "retire_age_months": int(retire_age_m),
            "post_months": 0,
            "expense_retire": 0,
            "living_pv": 0,
            "pension_pv": 0,
            "enterprise_ann": enterprise_ann_int,
            "required": 0,
        }

    expense_retire = int(round(expense_at_retirement(client, inflation=pre_inflation)))
    monthly_pension = float(client.get("Pension") or 0)

    ratio = (1 + post_inflation / 12) / (1 + invest_rate / 12)
    living_pv = sum(expense_retire * (ratio**k) for k in range(post_months))
    pension_pv = sum(
        monthly_pension / ((1 + post_inflation / 12) ** k) for k in range(post_months)
    )
    required_raw = living_pv - pension_pv - enterprise_ann_int
    required_int = max(0, int(round(required_raw)))

    return {
        "retire_age_months": int(retire_age_m),
        "post_months": int(post_months),
        "expense_retire": int(expense_retire),
        "living_pv": int(round(living_pv)),
        "pension_pv": int(round(pension_pv)),
        "enterprise_ann": int(enterprise_ann_int),
        "required": int(required_int),
    }


def expense_with_two_stage_inflation(
    client: Dict[str, Any],
    first_years: int = 10,
    first_inflation: float = 0.02,
    second_inflation: float = 0.03,
) -> float:
    monthly_expend = float(client.get("Monthly_Expend") or 0)
    total_months = months_to_retire(client)
    first_months = min(first_years * 12, total_months)
    remaining_months = max(0, total_months - first_months)
    return (
        monthly_expend
        * ((1 + first_inflation / 12) ** first_months)
        * ((1 + second_inflation / 12) ** remaining_months)
    )


def required_reserve_two_stage_detail(
    client: Dict[str, Any],
    first_years: int = 10,
    first_inflation: float = 0.02,
    second_inflation: float = 0.03,
    life_expectancy: int = 80,
    invest_rate: float = 0.02,
) -> Dict[str, Any]:
    age = client.get("Age")
    gender = client.get("Gender")
    if age is None or gender is None:
        return {
            "required": 0,
            "expense_retire": 0.0,
            "post_months": 0,
            "first_years": int(first_years),
            "first_inflation": float(first_inflation),
            "second_inflation": float(second_inflation),
            "life_expectancy": int(life_expectancy),
            "invest_rate": float(invest_rate),
        }

    retire_age_m = retirement_age_months(int(round(float(age))), str(gender))
    post_months = life_expectancy * 12 - retire_age_m
    if post_months <= 0:
        return {
            "required": 0,
            "expense_retire": 0.0,
            "post_months": 0,
            "first_years": int(first_years),
            "first_inflation": float(first_inflation),
            "second_inflation": float(second_inflation),
            "life_expectancy": int(life_expectancy),
            "invest_rate": float(invest_rate),
        }

    expense_retire = expense_with_two_stage_inflation(
        client,
        first_years=first_years,
        first_inflation=first_inflation,
        second_inflation=second_inflation,
    )
    monthly_pension = float(client.get("Pension") or 0)
    enterprise_ann = float(client.get("Enterprise_Ann") or 0)

    ratio = (1 + second_inflation / 12) / (1 + invest_rate / 12)
    living_pv = sum(expense_retire * (ratio**k) for k in range(post_months))
    pension_pv = sum(
        monthly_pension / ((1 + second_inflation / 12) ** k) for k in range(post_months)
    )
    required_raw = living_pv - pension_pv - enterprise_ann
    required_int = 0 if required_raw < 0 else int(round(required_raw))
    return {
        "required": int(required_int),
        "expense_retire": float(expense_retire),
        "living_pv": int(round(living_pv)),
        "pension_pv": int(round(pension_pv)),
        "post_months": int(post_months),
        "first_years": int(first_years),
        "first_inflation": float(first_inflation),
        "second_inflation": float(second_inflation),
        "life_expectancy": int(life_expectancy),
        "invest_rate": float(invest_rate),
        "enterprise_ann": int(round(enterprise_ann)),
    }


def required_reserve_two_stage_inflation(
    client: Dict[str, Any],
    first_years: int = 10,
    first_inflation: float = 0.02,
    second_inflation: float = 0.03,
    life_expectancy: int = 80,
    invest_rate: float = 0.02,
) -> int:
    return int(
        required_reserve_two_stage_detail(
            client,
            first_years=first_years,
            first_inflation=first_inflation,
            second_inflation=second_inflation,
            life_expectancy=life_expectancy,
            invest_rate=invest_rate,
        )["required"]
    )


def future_accumulation(client: Dict[str, Any], annual_rate: float = 0.02) -> int:
    return int(future_accumulation_detail(client, annual_rate=annual_rate)["total"])


def future_accumulation_detail(client: Dict[str, Any], annual_rate: float = 0.02) -> Dict[str, int]:
    net_asset = float(client.get("Net_Asset") or 0)
    income = float(client.get("Monthly_Income") or 0)
    expend = float(client.get("Monthly_Expend") or 0)
    monthly_surplus = income - expend
    months = months_to_retire(client)
    r = annual_rate / 12

    fv_asset = net_asset * ((1 + r) ** months)
    if abs(r) < 1e-12:
        fv_surplus = monthly_surplus * months
    else:
        fv_surplus = monthly_surplus * (((1 + r) ** months - 1) / r)

    total = fv_asset + fv_surplus
    return {
        "months": int(months),
        "fv_asset": int(round(fv_asset)),
        "fv_surplus": int(round(fv_surplus)),
        "total": int(round(total)),
    }
