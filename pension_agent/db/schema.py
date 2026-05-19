"""表结构探测。"""
from typing import List

from pension_agent.config.settings import ACTION_TABLE
from pension_agent.db.connection import fetch_all

def get_table_columns(table_name: str) -> List[str]:
    cache_key = str(table_name or "")
    if not cache_key:
        return []
    cached = _TABLE_COLUMNS_CACHE.get(cache_key)
    if cached is not None:
        return cached
    rows = fetch_all(f"SHOW COLUMNS FROM {table_name}")
    cols: List[str] = []
    for row in rows:
        field = row.get("Field")
        if field:
            cols.append(str(field))
    _TABLE_COLUMNS_CACHE[cache_key] = cols
    return cols


def get_action_type_col() -> str:
    cols = set(get_table_columns(ACTION_TABLE))
    if "act_typ" in cols:
        return "act_typ"
    if "action_typ" in cols:
        return "action_typ"
    return "action_typ"


def get_action_time_col() -> str:
    cols = set(get_table_columns(ACTION_TABLE))
    if "acs_tm" in cols:
        return "acs_tm"
    if "action_time" in cols:
        return "action_time"
    if "create_time" in cols:
        return "create_time"
    return "acs_tm"
