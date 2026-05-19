"""资产配置。"""
import math
from typing import Any, Dict, List, Optional, Tuple

from pension_agent.analytics.products import allowed_products
from pension_agent.config.constants import PRODUCTS, RISK_ORDER
from pension_agent.services.retirement import future_accumulation, required_reserve
from pension_agent.utils.helpers import _normalize_rate, _to_int

def max_return_allocation(client: Dict[str, Any]) -> str:
    client_risk = str(client.get("Rsk_Cd") or "")
    products = allowed_products(client_risk)
    if not products:
        return ""
    best = max(products, key=lambda p: float(PRODUCTS[p]["annual_return"]))
    return f"{best}配置100%"


def parse_allocation_parts(alloc: str) -> List[Tuple[str, int]]:
    parts: List[Tuple[str, int]] = []
    if not alloc:
        return parts
    for seg in re.split(r"[;；]", alloc):
        seg = seg.strip()
        if not seg:
            continue
        for name in ["固收+产品", "权益类产品", "短债类产品", "定期存款", "现金理财", "年金险"]:
            escaped = name.replace("+", r"\+")
            m = re.search(escaped + r"配置(\d+)%", seg)
            if m:
                parts.append((name, int(m.group(1))))
                break
    return parts


def format_allocation_parts(parts: List[Tuple[str, int]]) -> str:
    return "；".join([f"{p}配置{pct}%" for p, pct in parts if pct > 0])


def min_vol_allocation(
    client: Dict[str, Any],
    life_expectancy: int = 80,
    inflation: float = 0.02,
    invest_rate: float = 0.02,
) -> str:
    required_gap = required_reserve(
        client,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
        post_inflation=inflation,
    )
    client_risk = str(client.get("Rsk_Cd") or "")
    products = allowed_products(client_risk)
    if not products:
        return "当前风险承受范围内暂无产品可单独满足养老目标，建议提高每月结余或调整养老目标"

    candidates: List[Dict[str, Any]] = []
    for product in products:
        annual_return = float(PRODUCTS[product]["annual_return"])
        full_fv = future_accumulation(client, annual_rate=annual_return)
        if full_fv >= required_gap and full_fv > 0:
            candidates.append(
                {
                    "product": product,
                    "risk": str(PRODUCTS[product]["risk"]),
                    "annual_return": annual_return,
                    "full_fv": full_fv,
                }
            )

    if not candidates:
        return "当前风险承受范围内暂无产品可单独满足养老目标，建议提高每月结余或调整养老目标"

    candidates.sort(
        key=lambda x: (RISK_ORDER.get(x["risk"], 99), float(x["annual_return"]))
    )
    main = candidates[0]
    main_product = str(main["product"])
    main_full_fv = int(main["full_fv"])

    if required_gap <= 0:
        main_pct = 0
    else:
        main_pct = int(math.ceil(required_gap / main_full_fv * 100))
        main_pct = min(max(main_pct, 0), 100)

    remain = 100 - main_pct

    parts: List[Tuple[str, int]] = []

    if main_pct > 0:
        parts.append((main_product, main_pct))

    if remain > 0:
        liquidity_pct = min(10, remain)
        annuity_pct = remain - liquidity_pct

        if liquidity_pct > 0:
            parts.append(("现金理财", liquidity_pct))

        if annuity_pct > 0:
            parts.append(("年金险", annuity_pct))

    return format_allocation_parts(parts)


def feasibility_adjustment(
    client: Dict[str, Any],
    life_expectancy: int = 80,
    inflation: float = 0.02,
    invest_rate: float = 0.02,
) -> str:
    need = required_reserve(
        client,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
        post_inflation=inflation,
    )
    have = future_accumulation(client, annual_rate=invest_rate)
    if have >= need:
        return "能"

    client_risk = str(client.get("Rsk_Cd") or "")
    products = allowed_products(client_risk)
    candidates: List[Dict[str, Any]] = []
    for product in products:
        annual_return = float(PRODUCTS[product]["annual_return"])
        fv = future_accumulation(client, annual_rate=annual_return)
        candidates.append(
            {
                "product": product,
                "risk": str(PRODUCTS[product]["risk"]),
                "annual_return": annual_return,
                "fv": fv,
            }
        )
    candidates.sort(key=lambda x: (RISK_ORDER.get(x["risk"], 99), float(x["annual_return"])))

    for item in candidates:
        if int(item["fv"]) >= need:
            return f"不能，需要改为投资{item['product']}"
    return "不能，建议提高每月结余或调整养老目标"
