"""业务常量（产品库、时间基准、关键词等）。"""
from typing import Any, Dict

CURRENT_YEAR = 2025
CURRENT_MONTH = 3
POLICY_START_YEAR = 2025
POLICY_START_MONTH = 1
MAX_DELAY_MONTHS = 36

PRODUCTS: Dict[str, Dict[str, Any]] = {
    "现金理财": {"risk": "R1", "annual_return": 0.015},
    "定期存款": {"risk": "R1", "annual_return": 0.020},
    "短债类产品": {"risk": "R2", "annual_return": 0.024},
    "固收+产品": {"risk": "R3", "annual_return": 0.0425},
    "权益类产品": {"risk": "R4", "annual_return": 0.060},
    "年金险": {"risk": "R1", "annual_return": 0.025},
}

RISK_ORDER: Dict[str, int] = {"R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5}

REFERENCE_WORDS = [
    "他",
    "她",
    "该客户",
    "这个客户",
    "这位客户",
    "此客户",
    "刚才的客户",
    "上一个客户",
    "这个人",
    "那他",
    "那她",
]
HYPOTHESIS_WORDS = ["如果", "假如", "假设", "若", "倘若"]
OPINION_WORDS = ["想要", "希望", "认为", "预期", "偏好", "关注", "打算"]
