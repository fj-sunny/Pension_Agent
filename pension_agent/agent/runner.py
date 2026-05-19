"""Agent 主循环。"""
import json
import logging
from typing import Any, Dict, List

from pension_agent.llm.client import call_llm, call_llm_planner
from pension_agent.llm.tools_schema import build_tools_schema
from pension_agent.skills.base import normalize_skill_args
from pension_agent.skills.registry import execute_skill
from pension_agent.state import logger

def agent_run(inf: str) -> str:
    question = (inf or "").strip()
    if not question:
        return ""
    logger.info("agent_run question=%s", question)

    tools = build_tools_schema()
    system_prompt = (
        "你是养老规划路由Agent。必须优先通过tool调用本地技能完成查询与计算。"
        "禁止自行计算金额、年龄、缺口、比例。"
        "先选择最合适的一个或多个tool，并传递所需参数。"
        "若无法确定，调用skill_rule_fallback。"
    )
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]

    function_call_ok = False
    try:
        first = call_llm(messages, tools=tools, tool_choice="auto", temperature=0)
        msg = first["choices"][0].get("message", {})
        tool_calls = msg.get("tool_calls") or []
        logger.info("agent_run tool_calls=%s", json.dumps(tool_calls, ensure_ascii=False))

        if tool_calls:
            results: List[Dict[str, Any]] = []
            executed_names: List[str] = []
            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = str(fn.get("name") or "")
                raw_args = fn.get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except Exception:
                    logger.exception("tool arguments parse failed for %s", fn_name)
                    args = {}
                args = normalize_skill_args(fn_name, args, question)
                result = execute_skill(fn_name, args)
                executed_names.append(fn_name)
                results.append(result)

            ok_results = [
                r for r in results
                if r.get("ok") is True and str(r.get("answer") or "").strip()
            ]
            if ok_results:
                function_call_ok = True
                has_report_call = any(
                    (tc.get("function") or {}).get("name") == "generate_pension_report"
                    for tc in tool_calls
                )
                if has_report_call:
                    for idx, name in enumerate(executed_names):
                        if name != "generate_pension_report":
                            continue
                        report_res = results[idx] if idx < len(results) else {}
                        if report_res.get("ok") is True and str(report_res.get("answer") or "").strip():
                            return str(report_res.get("answer") or "")
                    return str(ok_results[-1].get("answer") or "")
                return str(ok_results[-1].get("answer") or "")
    except Exception:
        logger.exception("function calling branch failed")

    planner_content = call_llm_planner(question)
    logger.info("agent_run planner_content=%s", planner_content)
    if planner_content and not function_call_ok:
        try:
            planner_obj = json.loads(planner_content)
            skill_name = str(planner_obj.get("skill") or "").strip()
            skill_args = normalize_skill_args(skill_name, planner_obj.get("arguments") or {}, question)
            if skill_name:
                planner_result = execute_skill(skill_name, skill_args)
                if planner_result.get("ok") is True and str(planner_result.get("answer") or "").strip():
                    return str(planner_result.get("answer") or "")
        except Exception:
            logger.exception("planner branch failed")
    logger.warning("agent_run: llm_no_tool_call, returning fallback message")
    return "无法回答"
