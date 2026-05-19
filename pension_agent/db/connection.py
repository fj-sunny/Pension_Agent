"""MySQL 连接。"""
from typing import Any, Dict, List, Optional, Sequence

import pymysql

from pension_agent.config.settings import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER

def get_connection() -> pymysql.connections.Connection:  # type: ignore[name-defined]
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
    )


def fetch_one(sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
    for _ in range(2):
        try:
            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(sql, tuple(params))
                    row = cur.fetchone()
                    return row if row else None
            finally:
                conn.close()
        except pymysql.MySQLError:
            continue
    return None


def fetch_all(sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
    for _ in range(2):
        try:
            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(sql, tuple(params))
                    rows = cur.fetchall()
                    return list(rows) if rows else []
            finally:
                conn.close()
        except pymysql.MySQLError:
            continue
    return []
