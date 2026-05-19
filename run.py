#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
养老规划 Agent — 程序入口。

用法:
    python run.py "客户V500001现在年龄多大？"
"""
from __future__ import annotations

import sys

from pension_agent.core.pipeline import run
from pension_agent.services.client import get_client
from pension_agent.services.retirement import (
    required_reserve,
    required_reserve_two_stage_detail,
)

# 兼容 test_enhancements.py 等脚本从 run 模块导入
from pension_agent.agent.helpers import clear_memory  # noqa: F401

__all__ = [
    "run",
    "get_client",
    "required_reserve",
    "required_reserve_two_stage_detail",
    "clear_memory",
]

if __name__ == "__main__":
    tests = [
        "客户V500001现在年龄多大？",
        "他还有多久退休？",
        "那他养老金缺口是多少？",
        "那他退休时可以积累多少钱？",
        "那他能否达成目标？",
        "那他现在应该怎么规划？",
        "这个客户最大的养老风险是什么？",
        "如果我是客户经理，下一步应该怎么沟通？",
        "有没有更稳妥的方案？",
        "客户V500002现在年龄多大？",
        "那他现在应该怎么规划？",
        "客户V500001想要在满足养老需求基础上最小化风险波动，请为他提供资产配置方案。",
        "请为他生成养老规划建议书。",
        "如果客户V500001想要追求收益最大化，请为他提供资产配置方案。",
        "请为客户V500001生成养老规划建议书。",
    ]
    if len(sys.argv) > 1:
        print(run(sys.argv[1]))
    else:
        for t in tests:
            print(t, "=>", run(t))
