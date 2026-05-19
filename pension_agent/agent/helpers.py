"""Agent 杂项。"""

from pension_agent.memory.store import GLOBAL_MEMORY, _default_session, _ensure_memory_shape, load_memory, save_memory
from pension_agent.state import logger

def _has_aggregate_pattern(text: str) -> bool:
    return any(k in text for k in [
        "有多少", "多少个", "几个", "几位", "平均", "客户数", "客户总数",
    ])

def clear_memory() -> None:
    load_memory()
    GLOBAL_MEMORY.clear()
    GLOBAL_MEMORY.update({"_session": _default_session(), "users": {}})
    _ensure_memory_shape()
    try:
        save_memory()
    except Exception:
        logger.exception("clear_memory save failed")
