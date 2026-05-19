"""开放建议上下文。"""
import json
from typing import Any, Dict, List, Optional

from pension_agent.analytics.behavior import behavior_preference_with_count
from pension_agent.analytics.products import allowed_products
from pension_agent.llm.client import call_llm
from pension_agent.memory.store import _build_runtime_assumptions, get_user_memory, resolve_user_id
from pension_agent.skills.base import _resolve_user_id
from pension_agent.services.allocation import feasibility_adjustment, max_return_allocation, min_vol_allocation
from pension_agent.services.client import get_client
from pension_agent.services.retirement import future_accumulation_detail, required_reserve_detail, retirement_time_text
from pension_agent.skills.base import _get_skill_client, _skill_err, _skill_ok
from pension_agent.state import GLOBAL_MEMORY, logger
from pension_agent.utils.helpers import _normalize_rate, _to_int

def build_context_pack(user_id: str, client: Dict[str, Any], memory: Dict[str, Any]) -> Dict[str, Any]:
    assumptions = _build_runtime_assumptions("", memory)
    life_expectancy = _to_int(assumptions.get("life_expectancy"), 80)
    inflation = _normalize_rate(assumptions.get("inflation"), 0.02)
    invest_rate = _normalize_rate(assumptions.get("invest_rate"), 0.02)
    detail = required_reserve_detail(
        client,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
        pre_inflation=inflation,
        post_inflation=inflation,
    )
    required_val = int(detail.get("required") or 0)
    future_detail = future_accumulation_detail(client, annual_rate=invest_rate)
    future_val = int(future_detail.get("total") or 0)
    shortfall = max(0, required_val - future_val)
    pref = behavior_preference_with_count(user_id)
    pack = {
        "user_id": user_id,
        "age": _to_int(client.get("Age")),
        "gender": str(client.get("Gender") or ""),
        "risk_level": str(client.get("Rsk_Cd") or ""),
        "net_asset": _to_int(client.get("Net_Asset")),
        "monthly_income": _to_int(client.get("Monthly_Income")),
        "monthly_expend": _to_int(client.get("Monthly_Expend")),
        "monthly_surplus": _to_int(client.get("Monthly_Income")) - _to_int(client.get("Monthly_Expend")),
        "pension": _to_int(client.get("Pension")),
        "enterprise_ann": _to_int(client.get("Enterprise_Ann")),
        "retirement_time": retirement_time_text(client),
        "required_reserve": required_val,
        "future_accumulation": future_val,
        "shortfall": shortfall,
        "behavior_preference": {
            "product": str(pref.get("product") or ""),
            "count": _to_int(pref.get("count")),
        },
        "min_vol_allocation": min_vol_allocation(
            client,
            life_expectancy=life_expectancy,
            inflation=inflation,
            invest_rate=invest_rate,
        ),
        "max_return_allocation": max_return_allocation(client),
        "feasibility": feasibility_adjustment(
            client,
            life_expectancy=life_expectancy,
            inflation=inflation,
            invest_rate=invest_rate,
        ),
        "allowed_products": allowed_products(str(client.get("Rsk_Cd") or "")),
        "memory": memory,
        "last_data": dict((GLOBAL_MEMORY.get("_session") or {}).get("last_data") or {}),
    }
    return pack


def fallback_open_advice(question: str, context_pack: Dict[str, Any]) -> str:
    _ = question
    shortfall = _to_int(context_pack.get("shortfall"), 0)
    min_vol = str(context_pack.get("min_vol_allocation") or "")
    pref = context_pack.get("behavior_preference") or {}
    pref_product = ""
    if isinstance(pref, dict):
        pref_product = str(pref.get("product") or "")
    memory = context_pack.get("memory") if isinstance(context_pack.get("memory"), dict) else {}
    concerns = memory.get("concerns") if isinstance(memory, dict) and isinstance(memory.get("concerns"), list) else []
    alloc_pref = str(memory.get("allocation_preference") or "") if isinstance(memory, dict) else ""

    if shortfall > 0:
        base = f"该客户默认投资下存在养老金缺口，建议优先采用{min_vol}，并结合其偏好的{pref_product or '现金理财'}保留一定流动性。"
    else:
        base = "该客户默认投资下基本可以覆盖养老目标，建议保持当前储蓄节奏，并定期检视配置。"

    add_parts: List[str] = []
    if alloc_pref == "收益最大化":
        add_parts.append("客户有收益偏好，可在风险等级约束内适度提高权益与固收+比例。")
    if alloc_pref == "最小化风险波动":
        add_parts.append("客户偏好稳健，建议继续以低波动产品作为核心仓位。")
    if "关注长寿风险" in concerns:
        add_parts.append("考虑到长寿风险，建议配置年金险增强长期现金流保障。")
    return " ".join([base] + add_parts).strip()


def _is_complex_open_advice_question(question: str) -> bool:
    text = question or ""
    keys = ["详细分析", "完整方案", "沟通话术", "综合评估"]
    return any(k in text for k in keys)


def compose_open_advice_with_llm(question: str, context_pack: Dict[str, Any]) -> str:
    system_prompt = (
        "你是养老规划 Agent 的开放问答生成器。\n"
        "你只能基于 context_pack 回答。\n"
        "禁止自行计算金额、年龄、缺口、比例。\n"
        "禁止编造 context_pack 中不存在的客户信息。\n"
        "产品建议只能从 context_pack.allowed_products 和题目产品库中选择。\n"
        "如果问题问“怎么办/怎么规划/怎么配置/怎么沟通/风险在哪里”，必须结合年龄、风险等级、距退休时间、养老金缺口、行为偏好、客户长期观点。\n"
        "先给结论，再给原因。\n"
        "回答要简洁，不要输出 JSON。"
    )
    user_content = "原始问题：\n" + str(question or "") + "\n\ncontext_pack：\n" + json.dumps(context_pack, ensure_ascii=False)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]
    try:
        res = call_llm(messages, tools=None, tool_choice="auto", temperature=0)
        text = str(res["choices"][0].get("message", {}).get("content") or "").strip()
        if text:
            return text
    except Exception:
        logger.exception("compose_open_advice_with_llm failed")
    return fallback_open_advice(question, context_pack)


def skill_contextual_open_advice(arguments: Dict[str, Any]) -> Dict[str, Any]:
    question = str(arguments.get("question") or "")
    user_id = _resolve_user_id(arguments, question) or resolve_user_id(question)
    if not user_id:
        return _skill_err("missing_user_id")
    client = get_client(user_id)
    if not client:
        return _skill_err("client_not_found")
    memory = get_user_memory(user_id)
    context_pack = build_context_pack(user_id, client, memory)
    if _is_complex_open_advice_question(question):
        answer = compose_open_advice_with_llm(question, context_pack)
    else:
        answer = fallback_open_advice(question, context_pack)
    if not answer:
        return _skill_err("open_advice_failed")
    return _skill_ok(answer, context_pack)
