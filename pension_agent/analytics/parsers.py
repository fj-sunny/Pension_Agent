"""聚合统计。"""
import re
from typing import Any, List, Optional, Tuple

from pension_agent.analytics.products import parse_product_from_text, product_case_sql, product_sql_condition
from pension_agent.config.settings import ACTION_TABLE, BASE_TABLE
from pension_agent.db.connection import fetch_all, fetch_one
from pension_agent.db.schema import get_action_time_col, get_action_type_col
from pension_agent.utils.text import normalize_question

def parse_age_condition(q: str) -> Optional[tuple[str, int]]:
    text = normalize_question(q)
    match = re.search(r"(\d+)\s*岁", text)
    if match:
        value = int(match.group(1))
    else:
        # 兼容不带“岁”的表达，尽量避免误匹配用户ID等长数字
        match2 = re.search(r"(?<![VR])(\d{1,3})(?!\d)", text)
        if not match2:
            return None
        value = int(match2.group(1))

    if ("大于等于" in text) or ("不低于" in text) or ("不少于" in text) or ("至少" in text) or ("及以上" in text) or ("以上" in text) or ("满" in text and "不满" not in text):
        return ">=", value
    if ("大于" in text) or ("超过" in text) or ("高于" in text):
        return ">", value
    if ("小于等于" in text) or ("不超过" in text) or ("不高于" in text) or ("至多" in text) or ("及以下" in text) or ("以下" in text):
        return "<=", value
    if ("小于" in text) or ("低于" in text) or ("不满" in text) or ("不到" in text):
        return "<", value
    if ("等于" in text) or ("刚好" in text) or ("恰好" in text):
        return "=", value
    return None


def parse_risk_code(q: str) -> Optional[str]:
    text = normalize_question(q)
    m = re.search(r"(R[1-5])", text)
    return m.group(1) if m else None


def parse_gender(q: str) -> Optional[str]:
    text = normalize_question(q)
    if any(k in text for k in ["女性客户", "女客户", "性别为女", "女客户", "女性", "性别是女", "性别女", "女生", "女人"]):
        if "男" not in text or "女" in text.split("男")[0]:
            return "女"
    if any(k in text for k in ["男性客户", "男客户", "性别为男", "男客户", "男性", "性别是男", "性别男", "男生", "男人"]):
        if "女" not in text or "男" in text.split("女")[0]:
            return "男"
    if "女" in text and "男" not in text:
        return "女"
    if "男" in text and "女" not in text:
        return "男"
    return None


def parse_field_threshold(q: str) -> Optional[tuple[str, str, int]]:
    text = normalize_question(q)
    field = ""
    if "月收入" in text or "每月收入" in text:
        field = "Monthly_Income"
    elif "月支出" in text or "每月支出" in text:
        field = "Monthly_Expend"
    elif "净资产" in text:
        field = "Net_Asset"
    if not field:
        return None

    num_match = re.search(r"(?<![VR])(\d{3,})", text)
    if not num_match:
        return None
    value = int(num_match.group(1))

    if ("大于等于" in text) or ("不低于" in text) or ("不少于" in text) or ("至少" in text):
        return field, ">=", value
    if ("大于" in text) or ("超过" in text) or ("高于" in text):
        return field, ">", value
    if ("小于等于" in text) or ("不超过" in text) or ("不高于" in text) or ("至多" in text):
        return field, "<=", value
    if ("小于" in text) or ("低于" in text):
        return field, "<", value
    return None


def parse_filter_conditions(q: str) -> List[tuple[str, str, Any]]:
    text = normalize_question(q)
    conds: List[tuple[str, str, Any]] = []

    risk = parse_risk_code(q)
    if risk:
        conds.append(("Rsk_Cd", "=", risk))

    gender = parse_gender(q)
    if gender:
        conds.append(("Gender", "=", gender))

    if ("年龄" in text) or ("岁" in text):
        age_cond = parse_age_condition(q)
        if age_cond:
            age_op, age_val = age_cond
            conds.append(("Age", age_op, age_val))

    # 支持收入/支出/净资产等阈值条件，多条件以 AND 组合
    patterns = [
        ("Monthly_Income", [r"(?:月收入|每月收入)\D*(大于等于|不低于|不少于|至少|大于|超过|高于|小于等于|不超过|不高于|至多|小于|低于)\D*(\d+)"]),
        ("Monthly_Expend", [r"(?:月支出|每月支出)\D*(大于等于|不低于|不少于|至少|大于|超过|高于|小于等于|不超过|不高于|至多|小于|低于)\D*(\d+)"]),
        ("Net_Asset", [r"(?:净资产)\D*(大于等于|不低于|不少于|至少|大于|超过|高于|小于等于|不超过|不高于|至多|小于|低于)\D*(\d+)"]),
    ]
    op_map = {
        "大于等于": ">=",
        "不低于": ">=",
        "不少于": ">=",
        "至少": ">=",
        "大于": ">",
        "超过": ">",
        "高于": ">",
        "小于等于": "<=",
        "不超过": "<=",
        "不高于": "<=",
        "至多": "<=",
        "小于": "<",
        "低于": "<",
    }
    for field, pats in patterns:
        matched = False
        for pat in pats:
            m = re.search(pat, text)
            if m:
                op_txt, num_txt = m.group(1), m.group(2)
                op = op_map.get(op_txt)
                if op:
                    conds.append((field, op, int(num_txt)))
                    matched = True
                    break
        if matched:
            continue

    # Also handle "以上"/"以下" for field thresholds
    for field_name, keywords in [
        ("Monthly_Income", ["月收入", "每月收入", "收入"]),
        ("Monthly_Expend", ["月支出", "每月支出", "支出"]),
        ("Net_Asset", ["净资产", "资产"]),
    ]:
        already_has = any(c[0] == field_name for c in conds)
        if already_has:
            continue
        for kw in keywords:
            pat = kw + r"\D{0,5}(\d{3,})"
            m = re.search(pat, text)
            if m:
                val = int(m.group(1))
                if "以上" in text or "及以上" in text:
                    conds.append((field_name, ">=", val))
                elif "以下" in text or "及以下" in text:
                    conds.append((field_name, "<=", val))
                break

    return conds


def aggregate_count_general(q: str) -> str:
    """Unified count handler for any combination of conditions."""
    conds = parse_filter_conditions(q)
    if not conds:
        text = normalize_question(q)
        if re.search(r"R[1-5]", text):
            risk = parse_risk_code(q)
            if risk:
                conds.append(("Rsk_Cd", "=", risk))
        gender = parse_gender(q)
        if gender:
            conds.append(("Gender", "=", gender))
        age_cond = parse_age_condition(q)
        if age_cond:
            conds.append(("Age", age_cond[0], age_cond[1]))

    if not conds:
        sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE}"
        row = fetch_one(sql)
        if not row or row.get("cnt") is None:
            return ""
        return f"{int(row['cnt'])}个"

    where_parts: List[str] = []
    params: List[Any] = []
    for field, op, value in conds:
        if op == "=":
            where_parts.append(f"{field}=%s")
        else:
            where_parts.append(f"{field} {op} %s")
        params.append(value)

    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE " + " AND ".join(where_parts)
    row = fetch_one(sql, tuple(params))
    if not row or row.get("cnt") is None:
        return ""
    return f"{int(row['cnt'])}个"


def aggregate_count_risk(q: str) -> str:
    risk = parse_risk_code(q)
    if not risk:
        return ""
    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE Rsk_Cd=%s"
    row = fetch_one(sql, (risk,))
    if not row or row.get("cnt") is None:
        return ""
    return f"{int(row['cnt'])}个"


def aggregate_count_gender(q: str) -> str:
    gender = parse_gender(q)
    if not gender:
        return ""
    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE Gender=%s"
    row = fetch_one(sql, (gender,))
    if not row or row.get("cnt") is None:
        return ""
    return f"{int(row['cnt'])}个"


def parse_avg_target_field(q: str) -> Optional[tuple[str, str]]:
    text = normalize_question(q)
    if "平均年龄" in text:
        return "Age", "岁"
    if any(k in text for k in ["平均月收入", "平均每月收入", "平均收入"]):
        return "Monthly_Income", "元"
    if any(k in text for k in ["平均月支出", "平均每月支出", "平均支出"]):
        return "Monthly_Expend", "元"
    if "平均净资产" in text:
        return "Net_Asset", "元"
    return None


def aggregate_avg_field(q: str) -> str:
    target = parse_avg_target_field(q)
    if not target:
        return ""
    field, unit = target

    conditions: List[str] = []
    params: List[Any] = []
    for field_name, op, value in parse_filter_conditions(q):
        if op == "=":
            conditions.append(f"{field_name}=%s")
        else:
            conditions.append(f"{field_name} {op} %s")
        params.append(value)

    where_sql = ""
    if conditions:
        where_sql = " WHERE " + " AND ".join(conditions)

    sql = f"SELECT AVG({field}) AS avg_val FROM {BASE_TABLE}{where_sql}"
    row = fetch_one(sql, tuple(params))
    if not row:
        return ""
    avg_val = row.get("avg_val")
    if avg_val is None:
        return ""
    return f"{int(round(float(avg_val)))}{unit}"


def aggregate_count_field_threshold(q: str) -> str:
    conds = parse_filter_conditions(q)
    has_value_threshold = any(c[0] in ("Monthly_Income", "Monthly_Expend", "Net_Asset") for c in conds)
    if not conds or not has_value_threshold:
        return ""
    where_parts: List[str] = []
    params: List[Any] = []
    for field, op, value in conds:
        if op == "=":
            where_parts.append(f"{field}=%s")
        else:
            where_parts.append(f"{field} {op} %s")
        params.append(value)
    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE " + " AND ".join(where_parts)
    row = fetch_one(sql, tuple(params))
    if not row or row.get("cnt") is None:
        return ""
    return f"{int(round(float(row['cnt'])))}个"


def aggregate_count_age(q: str) -> str:
    conds = parse_filter_conditions(q)
    has_age = any(c[0] == "Age" for c in conds)
    if not has_age:
        parsed = parse_age_condition(q)
        if not parsed:
            return ""
        op, age_value = parsed
        conds.append(("Age", op, age_value))

    where_parts: List[str] = []
    params: List[Any] = []
    for field, op, value in conds:
        if op == "=":
            where_parts.append(f"{field}=%s")
        else:
            where_parts.append(f"{field} {op} %s")
        params.append(value)

    sql = f"SELECT COUNT(*) AS cnt FROM {BASE_TABLE} WHERE " + " AND ".join(where_parts)
    row = fetch_one(sql, tuple(params))
    if not row:
        return ""
    cnt = row.get("cnt")
    if cnt is None:
        return ""
    return f"{int(cnt)}个"


def extract_view_count_threshold(q: str) -> Optional[int]:
    match = re.search(r"(\d+)\s*次", q)
    if not match:
        return None
    return int(match.group(1))


def aggregate_avg_age_equity_view(q: str) -> str:
    n = extract_view_count_threshold(q)
    if n is None:
        return ""
    action_type_col = get_action_type_col()
    sql = f"""
    WITH T AS (
        SELECT user_id, COUNT(*) AS view_cnt
        FROM {ACTION_TABLE}
        WHERE {action_type_col} IN ('浏览详情','浏览持仓')
          AND prod_typ='基金'
          AND rsk_lvl IN ('R4','R5')
        GROUP BY user_id
        HAVING view_cnt >= %s
    )
    SELECT AVG(b.Age) AS avg_age
    FROM T JOIN {BASE_TABLE} b ON b.User_ID = T.user_id
    """
    row = fetch_one(sql, (n,))
    if not row:
        return ""
    avg_age = row.get("avg_age")
    if avg_age is None:
        return ""
    return f"{int(round(float(avg_age)))}岁"
