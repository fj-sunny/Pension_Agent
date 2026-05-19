"""进程内共享状态与日志。"""
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)
_LOG_LEVEL_NAME = str(os.getenv("AGENT_LOG_LEVEL", "WARNING")).upper()
_LOG_LEVEL = getattr(logging, _LOG_LEVEL_NAME, logging.WARNING)
if not logging.getLogger().handlers:
    logging.basicConfig(
        level=_LOG_LEVEL,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
logger.setLevel(_LOG_LEVEL)

GLOBAL_MEMORY: Dict[str, Any] = {
    "_session": {
        "last_user_id": None,
        "last_intent": None,
        "last_answer": None,
        "last_data": {},
        "last_client_ids": [],
    },
    "users": {},
}
_MEMORY_LOADED = False

CLIENT_CACHE: Dict[str, Optional[Dict[str, Any]]] = {}
BEHAVIOR_CACHE: Dict[str, str] = {}
BEHAVIOR_COUNT_CACHE: Dict[str, Dict[str, Any]] = {}
_TABLE_COLUMNS_CACHE: Dict[str, List[str]] = {}
