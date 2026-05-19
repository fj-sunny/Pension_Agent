"""客户查询。"""
from typing import Any, Dict, Optional

from pension_agent.config.settings import BASE_TABLE
from pension_agent.db.connection import fetch_one
from pension_agent.state import CLIENT_CACHE

def get_client(user_id: str) -> Optional[Dict[str, Any]]:
    if user_id in CLIENT_CACHE:
        cached = CLIENT_CACHE.get(user_id)
        return dict(cached) if isinstance(cached, dict) else cached
    sql = f"""
    SELECT
        User_ID, Age, Gender, Rsk_Cd, Net_Asset,
        Monthly_Income, Monthly_Expend, Pension, Enterprise_Ann
    FROM {BASE_TABLE}
    WHERE User_ID=%s
    LIMIT 1
    """
    row = fetch_one(sql, (user_id,))
    CLIENT_CACHE[user_id] = dict(row) if isinstance(row, dict) else row
    return row
