"""主入口 run()。"""
from typing import Optional

from pension_agent.agent.helpers import clear_memory
from pension_agent.agent.rule_engine import rule_run
from pension_agent.agent.runner import agent_run
from pension_agent.intent.detector import is_user_specific_intent
from pension_agent.intent.router import ensure_client_or_not_found, understand_question
from pension_agent.memory.store import (
    enrich_question_with_user_id,
    extract_life_expectancy_value,
    is_pure_life_memory_update,
    load_memory,
    save_memory,
    update_memory_from_question,
    update_session_after_answer,
)
from pension_agent.services.client import get_client
from pension_agent.state import logger
from pension_agent.memory.store import resolve_user_id
from pension_agent.utils.text import extract_user_id, normalize_question

def run(inf: str) -> str:
    question = (inf or "").strip()
    if not question:
        return ""

    load_memory()
    _ = normalize_question(question)
    plan = understand_question(question)
    intent = str(plan.get("intent") or "unknown")
    is_agg = bool(plan.get("is_aggregate"))
    uid: Optional[str] = plan.get("user_id")
    if not uid:
        uid = resolve_user_id(question)

    if not is_agg and is_user_specific_intent(intent) and uid:
        _cl, err = ensure_client_or_not_found(uid)
        if err == "用户不存在":
            return "用户不存在"

    enriched_question = enrich_question_with_user_id(question, uid)
    final_uid = extract_user_id(enriched_question) or uid

    if is_pure_life_memory_update(enriched_question):
        if not final_uid:
            return "无法回答"
        if not get_client(final_uid):
            return "用户不存在"
        update_memory_from_question(enriched_question)
        save_memory()
        life_value = extract_life_expectancy_value(enriched_question)
        if life_value is not None:
            ans = f"已记录客户{final_uid}预期寿命{life_value}岁。"
        else:
            ans = f"已记录客户{final_uid}的偏好。"
        update_session_after_answer(enriched_question, final_uid, ans)
        save_memory()
        return ans

    if uid and not is_agg:
        _c2, err2 = ensure_client_or_not_found(uid)
        if err2 is None:
            update_memory_from_question(enriched_question)

    try:
        ans = rule_run(enriched_question, plan=plan)
        if ans:
            update_session_after_answer(enriched_question, final_uid, ans)
            save_memory()
            return ans

        raw_plan = understand_question(question)
        raw_ans = rule_run(question, plan=raw_plan)
        if raw_ans:
            update_session_after_answer(enriched_question, final_uid, raw_ans)
            save_memory()
            return raw_ans

        ans = agent_run(enriched_question)
        update_session_after_answer(enriched_question, final_uid, ans)
        save_memory()
        return ans
    except Exception:
        logger.exception("run failed question=%s", question)
        save_memory()
        if uid and is_user_specific_intent(intent):
            _cx, ex = ensure_client_or_not_found(uid)
            if ex == "用户不存在":
                return "用户不存在"
        return "无法回答"
