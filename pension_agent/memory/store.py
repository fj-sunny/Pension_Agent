"""会话与用户记忆。"""
import json
import logging
import os
import re
from typing import Any, Dict, Optional

from pension_agent.config.constants import HYPOTHESIS_WORDS, OPINION_WORDS, REFERENCE_WORDS
from pension_agent.config.settings import MEMORY_PATH
import tempfile


def _effective_memory_path() -> str:
    if MEMORY_PATH:
        return MEMORY_PATH
    return os.path.join(tempfile.gettempdir(), f"pension_agent_memory_{os.getpid()}.json")
from pension_agent.intent.open_advice import is_open_advice_question
from pension_agent.state import GLOBAL_MEMORY, _MEMORY_LOADED, logger
from pension_agent.utils.helpers import _normalize_rate, _to_int
from pension_agent.utils.text import extract_user_id, normalize_question


def _default_session() -> Dict[str, Any]:
    return {
        "last_user_id": None,
        "last_intent": None,
        "last_answer": None,
        "last_data": {},
        "last_client_ids": [],
    }


def _ensure_memory_shape() -> None:
    if not isinstance(GLOBAL_MEMORY, dict):
        return
    session = GLOBAL_MEMORY.get("_session")
    if not isinstance(session, dict):
        GLOBAL_MEMORY["_session"] = _default_session()
    else:
        defaults = _default_session()
        for k, v in defaults.items():
            if k not in session:
                session[k] = v
        if not isinstance(session.get("last_data"), dict):
            session["last_data"] = {}
        if not isinstance(session.get("last_client_ids"), list):
            session["last_client_ids"] = []
    users = GLOBAL_MEMORY.get("users")
    if not isinstance(users, dict):
        GLOBAL_MEMORY["users"] = {}


def load_memory() -> None:
    global _MEMORY_LOADED
    if _MEMORY_LOADED:
        return
    _MEMORY_LOADED = True
    try:
        with open(_effective_memory_path(), "r", encoding="utf-8") as f:
            raw = json.load(f)
            if not isinstance(raw, dict):
                _ensure_memory_shape()
                return
            if "_session" in raw and "users" in raw:
                GLOBAL_MEMORY.clear()
                GLOBAL_MEMORY.update(raw)
                _ensure_memory_shape()
                return
            # 兼容旧结构: {"V500001": {...}}
            users: Dict[str, Any] = {}
            for uid, val in raw.items():
                if isinstance(uid, str) and isinstance(val, dict) and re.fullmatch(r"[Vv]\d{6}", uid):
                    users[uid.upper()] = dict(val)
            GLOBAL_MEMORY.clear()
            GLOBAL_MEMORY.update({"_session": _default_session(), "users": users})
            _ensure_memory_shape()
    except Exception:
        _ensure_memory_shape()
        return


def save_memory() -> None:
    try:
        _ensure_memory_shape()
        path = _effective_memory_path()
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(GLOBAL_MEMORY, f, ensure_ascii=False)
    except Exception:
        logger.exception("save_memory failed")


def get_user_memory(user_id: Optional[str]) -> Dict[str, Any]:
    load_memory()
    if not user_id:
        return {}
    _ensure_memory_shape()
    users = GLOBAL_MEMORY.get("users", {})
    mem = users.get(str(user_id))
    return dict(mem) if isinstance(mem, dict) else {}


def ensure_user_memory(user_id: Optional[str]) -> Dict[str, Any]:
    load_memory()
    _ensure_memory_shape()
    if not user_id:
        return {}
    users = GLOBAL_MEMORY.setdefault("users", {})
    item = users.get(user_id)
    if not isinstance(item, dict):
        users[user_id] = {}
    return users[user_id]


def has_reference_word(question: str) -> bool:
    text = question or ""
    return any(w in text for w in REFERENCE_WORDS)


def is_aggregate_question(question: str) -> bool:
    text = normalize_question(question)
    if has_reference_word(question):
        return False
    aggregate_keys = [
        "有多少客户", "多少客户", "客户有多少", "有多少个客户",
        "有几个客户", "几个客户", "几位客户", "有多少人",
        "一共多少客户", "总共多少客户", "客户总共",
        "平均年龄", "平均收入", "平均月收入", "平均支出", "平均月支出",
        "平均净资产", "平均结余", "平均资产",
        "R1客户", "R2客户", "R3客户", "R4客户", "R5客户",
        "男客户", "女客户", "男性客户", "女性客户",
        "客户数量", "客户总数", "所有客户",
        "有多少男", "有多少女", "多少个男", "多少个女",
    ]
    return any(k in text for k in aggregate_keys)


def resolve_user_id(question: str) -> Optional[str]:
    uid = extract_user_id(question)
    if uid:
        return uid
    if is_aggregate_question(question):
        return None
    if has_reference_word(question) or is_open_advice_question(question):
        session = GLOBAL_MEMORY.get("_session", {})
        last_uid = session.get("last_user_id") if isinstance(session, dict) else None
        if isinstance(last_uid, str) and re.fullmatch(r"[Vv]\d{6}", last_uid):
            return last_uid.upper()
    return None


def enrich_question_with_user_id(question: str, user_id: Optional[str]) -> str:
    q = (question or "").strip()
    if not q:
        return q
    if extract_user_id(q):
        return q
    if is_aggregate_question(q):
        return q
    if user_id:
        return f"客户{user_id}{q}"
    return q


def _is_hypothetical_question(question: str) -> bool:
    text = question or ""
    return any(k in text for k in HYPOTHESIS_WORDS)


def _is_opinion_question(question: str) -> bool:
    text = question or ""
    return any(k in text for k in OPINION_WORDS)


def extract_life_expectancy_value(question: str) -> Optional[int]:
    text = question or ""
    patterns = [
        r"(?:预期未来人均寿命会延长到|未来人均寿命会延长到|人均寿命会延长到|寿命会延长到|寿命延长到|"
        r"预期寿命|人均寿命|寿命到|寿命为|活到)\s*(\d{2,3})\s*岁?",
        r"(?:预期未来人均寿命会延长到|未来人均寿命会延长到|人均寿命会延长到|寿命会延长到|寿命延长到|"
        r"预期寿命|人均寿命|寿命到|寿命为|活到)\D{0,12}(\d{2,3})\s*岁?",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return _to_int(m.group(1), 80)
    return None


def is_pure_life_memory_update(question: str) -> bool:
    text = question or ""
    if _is_hypothetical_question(text):
        return False
    if not extract_user_id(text):
        return False
    if extract_life_expectancy_value(text) is None:
        return False

    question_words = [
        "？", "?",
        "什么", "多少", "怎么", "如何", "能否", "是否",
        "请为", "生成", "建议书", "报告", "方案", "配置", "推荐",
        "缺口", "积攒", "积累", "退休", "购买", "行为", "偏好什么",
    ]
    if any(k in text for k in question_words):
        return False

    opinion_words = ["预期", "认为", "关注", "想要", "希望", "打算"]
    return any(k in text for k in opinion_words)


def extract_temporary_assumptions(question: str) -> Dict[str, Any]:
    text = question or ""
    is_hypo = _is_hypothetical_question(text)
    has_explicit_rate = bool(re.search(r"(?:通胀率|投资回报率|年化收益率|年化|投资收益率|投资回报|回报率)\D{0,5}\d+(?:\.\d+)?%", text))
    if not is_hypo and not has_explicit_rate:
        return {}
    res: Dict[str, Any] = {}

    if any(k in text for k in ["收益最大化", "投资收益最大化", "追求投资收益最大化", "最大化收益", "最大化投资收益"]):
        res["allocation_preference"] = "收益最大化"
    elif any(k in text for k in ["最小化风险波动", "风险最小", "波动最小", "最小化风险", "最小化波动"]):
        res["allocation_preference"] = "最小化风险波动"

    life_value = extract_life_expectancy_value(text)
    if life_value is not None:
        res["life_expectancy"] = life_value

    infl = re.search(r"(?:通胀率|通货膨胀率|通胀)\D{0,5}(\d+(?:\.\d+)?)%", text)
    if infl:
        res["inflation"] = _normalize_rate(infl.group(1), 0.02)

    invest = re.search(r"(?:投资回报率|投资收益率|年化收益率|年化|投资回报|回报率)\D{0,5}(\d+(?:\.\d+)?)%", text)
    if invest:
        res["invest_rate"] = _normalize_rate(invest.group(1), 0.02)

    stage = re.search(r"(\d+)\s*年后", text) or re.search(r"前\s*(\d+)\s*年", text)
    if stage and (("通胀" in text) or (("%" in text) and ("前" in text) and ("后" in text))):
        pcts = re.findall(r"(\d+(?:\.\d+)?)%", text)
        second = re.search(r"(?:提升到|升到|提高到|变为|调到|涨到|升至)\D{0,3}(\d+(?:\.\d+)?)%", text)
        two_stage: Dict[str, Any] = {"first_years": int(stage.group(1))}
        # 场景1：仅“10年后提升到3%” -> 前段默认2%，后段3%
        if len(pcts) == 1:
            two_stage["first_inflation"] = 0.02
            two_stage["second_inflation"] = _normalize_rate(pcts[0], 0.03)
        # 场景2：明确“前10年2%、之后3%” -> 两段分别取值
        elif len(pcts) >= 2:
            two_stage["first_inflation"] = _normalize_rate(pcts[0], 0.02)
            two_stage["second_inflation"] = _normalize_rate(pcts[1], 0.03)
        elif second:
            two_stage["first_inflation"] = 0.02
            two_stage["second_inflation"] = _normalize_rate(second.group(1), 0.03)
        if "first_inflation" in two_stage and "second_inflation" in two_stage:
            res["two_stage_inflation"] = two_stage

    return res


def _build_runtime_assumptions(question: str, memory: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    mem = memory or {}
    temp = extract_temporary_assumptions(question)
    life_expectancy = _to_int(temp.get("life_expectancy"), _to_int(mem.get("life_expectancy_view"), 80))
    inflation = _normalize_rate(temp.get("inflation"), 0.02)
    invest_rate = _normalize_rate(temp.get("invest_rate"), 0.02)
    annual_rate = invest_rate
    allocation_preference = str(temp.get("allocation_preference") or mem.get("allocation_preference") or "")
    return {
        "life_expectancy": life_expectancy,
        "inflation": inflation,
        "invest_rate": invest_rate,
        "annual_rate": annual_rate,
        "allocation_preference": allocation_preference,
        "two_stage_inflation": temp.get("two_stage_inflation") if isinstance(temp.get("two_stage_inflation"), dict) else {},
        "temporary": temp,
    }


def update_memory_from_question(question: str) -> None:
    uid = extract_user_id(question)
    if not uid:
        return
    if _is_hypothetical_question(question):
        return

    mem = ensure_user_memory(uid)
    changed = False
    text = question or ""

    is_opinion = _is_opinion_question(question)

    if "消费水平不下降" in text or "维持消费水平" in text or "维持当前消费" in text:
        mem["retirement_goal"] = "消费水平不下降"
        changed = True

    if is_opinion and any(k in text for k in ["收益最大化", "投资收益最大化", "追求收益最大化", "最大化投资收益"]):
        mem["allocation_preference"] = "收益最大化"
        concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
        if "关注投资收益" not in concerns:
            concerns.append("关注投资收益")
            mem["concerns"] = concerns
        changed = True
    elif is_opinion and any(k in text for k in ["最小化风险波动", "风险最小", "波动最小", "最小化风险"]):
        mem["allocation_preference"] = "最小化风险波动"
        concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
        if "关注风险波动" not in concerns:
            concerns.append("关注风险波动")
            mem["concerns"] = concerns
        changed = True

    life_value = extract_life_expectancy_value(text)
    if life_value is not None:
        mem["life_expectancy_view"] = life_value
        concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
        if "关注长寿风险" not in concerns:
            concerns.append("关注长寿风险")
            mem["concerns"] = concerns
        changed = True

    if "长寿风险" in text:
        concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
        if "关注长寿风险" not in concerns:
            concerns.append("关注长寿风险")
            mem["concerns"] = concerns
            changed = True

    if "流动性" in text:
        concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
        if "关注流动性" not in concerns:
            concerns.append("关注流动性")
            mem["concerns"] = concerns
            changed = True

    if ("安全性" in text) or ("稳健" in text):
        concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
        if "关注安全性和稳健性" not in concerns:
            concerns.append("关注安全性和稳健性")
            mem["concerns"] = concerns
            changed = True

    if changed:
        mem["concerns"] = list(dict.fromkeys(mem.get("concerns", []))) if isinstance(mem.get("concerns"), list) else []
        save_memory()


def memory_update_from_question(question: str) -> None:
    update_memory_from_question(question)


def _extract_last_data_from_answer(question: str, answer: str) -> Dict[str, Any]:
    from pension_agent.intent.detector import detect_intent

    intent = detect_intent(question)
    ans = str(answer or "")
    data: Dict[str, Any] = {}
    number_match = re.search(r"(-?\d+)", ans)
    if intent == "required_reserve" and number_match:
        data["required_reserve"] = int(number_match.group(1))
    elif intent == "future_accumulation" and number_match:
        data["future_accumulation"] = int(number_match.group(1))
    elif intent == "retirement_time":
        data["retirement_time"] = ans
    elif intent == "behavior_preference":
        data["behavior_preference"] = ans
    elif intent in ("min_vol_allocation", "max_return_allocation"):
        data["allocation"] = ans
    return data


def update_session_after_answer(
    question: str,
    user_id: Optional[str],
    answer: str,
    data: Optional[Dict[str, Any]] = None,
) -> None:
    load_memory()
    _ensure_memory_shape()
    session = GLOBAL_MEMORY.setdefault("_session", _default_session())
    uid = user_id or extract_user_id(question)
    if uid:
        session["last_user_id"] = uid
        ids = session.get("last_client_ids")
        if not isinstance(ids, list):
            ids = []
        ids = [x for x in ids if x != uid]
        ids.insert(0, uid)
        session["last_client_ids"] = ids[:5]
    from pension_agent.intent.detector import detect_intent

    session["last_intent"] = detect_intent(question)
    session["last_answer"] = str(answer or "")
    session["last_data"] = data if isinstance(data, dict) else _extract_last_data_from_answer(question, answer)
