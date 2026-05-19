"""LLM 调用。"""
import json
import logging
from typing import Any, Dict, List, Optional

import requests

from pension_agent.config.prompts import AGENT_PLANNER_PROMPT
from pension_agent.config.settings import ONE_API_KEY, ONE_API_MODEL, ONE_API_URL
from pension_agent.state import logger

def call_llm(
    messages: List[Dict[str, Any]],
    tools: Optional[List[Dict[str, Any]]] = None,
    tool_choice: str = "auto",
    temperature: float = 0,
) -> Dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if ONE_API_KEY:
        headers["Authorization"] = f"Bearer {ONE_API_KEY}"
    payload: Dict[str, Any] = {
        "model": ONE_API_MODEL,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice
    try:
        resp = requests.post(
            ONE_API_URL,
            headers=headers,
            data=json.dumps(payload, ensure_ascii=False),
            timeout=25,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"llm_http_{resp.status_code}")
        data = resp.json()
        if not data.get("choices"):
            raise RuntimeError("llm_no_choices")
        return data
    except Exception as exc:
        raise RuntimeError("llm_call_failed") from exc


def call_llm_planner(question: str) -> str:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ONE_API_KEY}",
    }
    payload: Dict[str, Any] = {
        "model": ONE_API_MODEL,
        "messages": [
            {"role": "system", "content": AGENT_PLANNER_PROMPT},
            {"role": "user", "content": question},
        ],
        "temperature": 0,
    }
    try:
        resp = requests.post(
            ONE_API_URL,
            headers=headers,
            data=json.dumps(payload, ensure_ascii=False),
            timeout=20,
        )
        if resp.status_code >= 400:
            return ""
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            return ""
        msg = choices[0].get("message") or {}
        return str(msg.get("content") or "").strip()
    except Exception:
        logger.exception("call_llm_planner failed")
        return ""
