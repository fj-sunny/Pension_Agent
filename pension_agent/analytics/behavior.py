"""行为分析。"""
from typing import Any, Dict, List, Optional

from pension_agent.analytics.products import product_case_sql, product_sql_condition
from pension_agent.config.settings import ACTION_TABLE
from pension_agent.db.connection import fetch_all, fetch_one
from pension_agent.db.schema import get_action_time_col, get_action_type_col
from pension_agent.state import BEHAVIOR_CACHE, BEHAVIOR_COUNT_CACHE, CLIENT_CACHE

def aggregate_behavior_stat(q: str) -> str:
    text = normalize_question(q)
    product_name = parse_product_from_text(q)
    if not product_name:
        return ""
    prod_cond = product_sql_condition(product_name)
    if not prod_cond:
        return ""

    n = extract_view_count_threshold(q)
    if n is None:
        n = 1

    action_type_col = get_action_type_col()
    act_filter = ""
    if "浏览" in text:
        act_filter = f"AND {action_type_col} IN ('浏览详情','浏览持仓')"
    elif "购买" in text:
        act_filter = f"AND {action_type_col}='购买'"
    elif "收藏" in text:
        act_filter = f"AND {action_type_col}='收藏'"

    target = parse_avg_target_field(q)
    if not target:
        target = ("Age", "岁")
    field, unit = target

    sql = f"""
    WITH T AS (
        SELECT user_id, COUNT(*) AS cnt
        FROM {ACTION_TABLE}
        WHERE {prod_cond} {act_filter}
        GROUP BY user_id
        HAVING cnt >= %s
    )
    SELECT AVG(b.{field}) AS avg_val
    FROM T JOIN {BASE_TABLE} b ON b.User_ID = T.user_id
    """
    row = fetch_one(sql, (n,))
    if not row or row.get("avg_val") is None:
        return ""
    return f"{int(round(float(row['avg_val'])))} {unit}"
def behavior_preference(user_id: str) -> str:
    cached = BEHAVIOR_CACHE.get(user_id)
    if cached is not None:
        return cached
    product_case = product_case_sql()
    sql = f"""
    SELECT
        {product_case} AS product,
        COUNT(*) AS cnt
    FROM {ACTION_TABLE}
    WHERE user_id=%s
      AND prod_typ NOT IN ('非财富')
    GROUP BY product
    HAVING product <> '其他'
    ORDER BY cnt DESC
    LIMIT 1
    """
    row = fetch_one(sql, (user_id,))
    if not row:
        BEHAVIOR_CACHE[user_id] = ""
        return ""
    product = row.get("product")
    answer = "" if product is None else str(product)
    BEHAVIOR_CACHE[user_id] = answer
    return answer


def behavior_preference_with_count(user_id: str) -> Dict[str, Any]:
    cached = BEHAVIOR_COUNT_CACHE.get(user_id)
    if isinstance(cached, dict):
        return dict(cached)
    product_case = product_case_sql()
    sql = f"""
    SELECT product, COUNT(*) AS cnt
    FROM (
      SELECT {product_case} AS product
      FROM {ACTION_TABLE}
      WHERE user_id=%s AND prod_typ NOT IN ('非财富')
    ) T
    WHERE product <> '其他'
    GROUP BY product
    ORDER BY cnt DESC
    LIMIT 1
    """
    row = fetch_one(sql, (user_id,))
    if not row:
        empty = {"product": "", "count": 0}
        BEHAVIOR_COUNT_CACHE[user_id] = dict(empty)
        return empty
    product = "" if row.get("product") is None else str(row["product"])
    count = 0 if row.get("cnt") is None else int(row["cnt"])
    result = {"product": product, "count": count}
    BEHAVIOR_COUNT_CACHE[user_id] = dict(result)
    return result


def purchase_prediction(user_id: str, client: Optional[Dict[str, Any]] = None) -> str:
    product_case = product_case_sql()
    action_type_col = get_action_type_col()
    action_time_col = get_action_time_col()

    sql = f"""
    SELECT
        {product_case} AS product,
        SUM(
            (CASE
                WHEN {action_type_col}='购买' THEN 5
                WHEN {action_type_col}='收藏' THEN 3
                WHEN {action_type_col}='浏览持仓' THEN 2
                WHEN {action_type_col}='浏览详情' THEN 1
                ELSE 0
            END)
            * (CASE
                WHEN {action_time_col} IS NULL THEN 1
                ELSE POWER(0.985, GREATEST(TIMESTAMPDIFF(DAY, {action_time_col}, NOW()), 0))
            END)
        ) AS total_score,
        SUM(CASE WHEN {action_type_col}='购买' THEN 1 ELSE 0 END) AS buy_cnt,
        COUNT(*) AS cnt,
        MAX({action_time_col}) AS last_time
    FROM {ACTION_TABLE}
    WHERE user_id=%s
      AND prod_typ <> '非财富'
    GROUP BY product
    HAVING product <> '其他'
    ORDER BY total_score DESC, buy_cnt DESC, cnt DESC, last_time DESC
    LIMIT 1
    """
    row = fetch_one(sql, (user_id,))
    if row and row.get("product"):
        return str(row["product"])

    if client is None:
        client = get_client(user_id)
    risk = "" if not client else str(client.get("Rsk_Cd") or "")

    # 无用户行为时：风险等级 + 全局热门产品兜底
    hot_sql = f"""
    SELECT
        {product_case} AS product,
        COUNT(*) AS cnt
    FROM {ACTION_TABLE}
    WHERE prod_typ <> '非财富'
    GROUP BY product
    HAVING product <> '其他'
    ORDER BY cnt DESC
    LIMIT 10
    """
    hot_rows = fetch_all(hot_sql)
    hot_products = [str(r.get("product") or "") for r in hot_rows if r.get("product")]
    allowed = allowed_products(risk)
    for p in hot_products:
        if p in allowed:
            return p

    if risk in ("R1", "R2"):
        return "现金理财"
    if risk == "R3":
        return "固收+产品"
    if risk in ("R4", "R5"):
        return "权益类产品"
    return "现金理财"
