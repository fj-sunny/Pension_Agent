"""产品 SQL 与权限。"""
from typing import Any, Dict, List

from pension_agent.config.constants import PRODUCTS, RISK_ORDER
from pension_agent.utils.text import normalize_question

def product_case_sql() -> str:
    return """
    CASE
        WHEN rsk_lvl IN ('R4','R5') AND prod_typ='基金' THEN '权益类产品'
        WHEN rsk_lvl='R2' AND prod_typ IN ('基金','理财') THEN '短债类产品'
        WHEN rsk_lvl='R3' AND prod_typ IN ('基金','理财') THEN '固收+产品'
        WHEN prod_sub_typ='一般性' AND prod_typ='存款' THEN '定期存款'
        WHEN prod_sub_typ='现金' THEN '现金理财'
        WHEN prod_sub_typ IN ('税延养老年金','养老年金') THEN '年金险'
        ELSE '其他'
    END
    """


def product_sql_condition(product_name: str) -> str:
    mapping = {
        "权益类产品": "rsk_lvl IN ('R4','R5') AND prod_typ='基金'",
        "短债类产品": "rsk_lvl='R2' AND prod_typ IN ('基金','理财')",
        "固收+产品": "rsk_lvl='R3' AND prod_typ IN ('基金','理财')",
        "定期存款": "prod_sub_typ='一般性' AND prod_typ='存款'",
        "现金理财": "prod_sub_typ='现金'",
        "年金险": "prod_sub_typ IN ('税延养老年金','养老年金')",
    }
    return mapping.get(product_name, "")


def parse_product_from_text(text: str) -> str:
    text_n = normalize_question(text)
    if "权益类产品" in text_n or "权益产品" in text_n or "权益类" in text_n:
        return "权益类产品"
    if "短债类产品" in text_n or "短债产品" in text_n or "短债类" in text_n:
        return "短债类产品"
    if "固收+产品" in text_n or "固收产品" in text_n:
        return "固收+产品"
    if "定期存款" in text_n or "定存" in text_n:
        return "定期存款"
    if "现金理财" in text_n or "现金类" in text_n:
        return "现金理财"
    if "年金险" in text_n or "养老年金" in text_n:
        return "年金险"
    return ""
def allowed_products(client_risk: str) -> List[str]:
    risk_rank = RISK_ORDER.get(client_risk, 1)
    products: List[str] = []
    for name, info in PRODUCTS.items():
        prod_risk = str(info.get("risk", "R1"))
        if RISK_ORDER.get(prod_risk, 1) <= risk_rank:
            products.append(name)
    return products
