"""文本与用户 ID。"""
import re
from typing import Optional

from pension_agent.utils.helpers import _to_int

def extract_user_id(q: str) -> Optional[str]:
    text = q or ""
    patterns = [
        r"[Vv]\s*([0-9]{6})",
        r"(?:ID\s*是|id\s*是|客户ID\s*[:：]?|客户id\s*[:：]?|编号)\s*([0-9]{6})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return f"V{match.group(1)}"
    return None


def infer_basic_field(question: str) -> str:
    text = normalize_question(question)
    if any(k in text for k in ["基本情况", "基础信息", "客户画像", "全部信息", "所有信息", "基本信息", "详细信息", "个人信息", "客户信息", "基本资料"]):
        return "all"
    if any(k in text for k in ["企业年金", "第二支柱", "年金一次性", "企业补充养老"]):
        return "enterprise_ann"
    if any(k in text for k in ["月收入是多少", "每月收入多少", "收入是多少", "月收入", "月薪", "每月工资", "工资是多少", "每月赚多少"]):
        return "income"
    if any(k in text for k in ["月支出是多少", "每月支出多少", "当前支出多少", "消费支出是多少", "月支出", "每月花多少", "月花费", "每月消费", "月消费", "每月开销"]):
        return "expend"
    if any(k in text for k in ["净资产是多少", "当前资产是多少", "现有资产是多少", "资产有多少", "净资产", "总资产", "资产是多少"]):
        return "net_asset"
    if any(k in text for k in ["每月结余", "月结余", "每个月能剩", "每月能剩", "收入减支出", "可结余", "结余多少", "结余", "每月能存多少", "月剩余", "每月存多少", "能剩多少"]):
        return "surplus"
    if any(k in text for k in ["养老金", "退休金", "社保", "每月可领", "退休后每月收入", "退休金是多少", "养老金是多少", "社保金额"]):
        return "pension"
    if any(k in text for k in ["性别是什么", "是男是女", "性别", "什么性别", "男还是女", "是男还是女"]):
        return "gender"
    if any(k in text for k in ["风险等级", "风险评级", "风险承受能力", "风险偏好等级", "风险级别", "风险水平", "风险"]):
        return "risk"
    if any(k in text for k in ["年龄", "几岁", "多大", "多少岁", "当前年龄", "现在年龄", "岁数", "今年多大"]):
        return "age"
    return "all"


def normalize_question(q: str) -> str:
    text = (q or "")
    text = text.replace("\u3000", " ")
    text = text.replace("v", "V")
    symbol_map = {
        "：": ":",
        "，": ",",
        "。": ".",
        "（": "(",
        "）": ")",
        "【": "[",
        "】": "]",
        "、": ",",
        "；": ";",
        "？": "?",
        "！": "!",
        "＋": "+",
        "％": "%",
    }
    for old, new in symbol_map.items():
        text = text.replace(old, new)
    text = re.sub(r"固收\s*\+\s*产品", "固收+产品", text)
    text = re.sub(r"固收加产品", "固收+产品", text)
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[,:;\.\?\!\(\)\[\]\"'<>《》]", "", text)
    text = re.sub(r"[的了呢啦]", "", text)
    return text
