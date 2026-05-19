"""Tool schema。"""
from typing import Any, Dict, List

def build_tools_schema() -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "get_basic_info",
                "description": "适用于查询指定客户基础字段（年龄/性别/风险/收入/支出/净资产/结余/养老金/企业年金/全部信息）。默认不推断字段，必须显式传field；若用户给百分数语义，不在本函数中计算，涉及百分比参数统一传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                        "field": {
                            "type": "string",
                            "enum": [
                                "age",
                                "gender",
                                "risk",
                                "income",
                                "expend",
                                "net_asset",
                                "surplus",
                                "pension",
                                "enterprise_ann",
                                "all",
                            ],
                        },
                    },
                    "required": ["user_id", "field"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "count_clients_by_age",
                "description": "适用于全量客户年龄区间统计（如30岁及以上）。必须传op和age；不涉及默认百分比参数，若问题中出现百分数表达，其他函数参数请统一传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "op": {"type": "string", "enum": [">=", ">", "<=", "<"]},
                        "age": {"type": "integer"},
                    },
                    "required": ["op", "age"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "count_clients_by_risk",
                "description": "适用于按风险等级R1-R5统计客户数量。必须传risk；不涉及默认百分比参数，若出现百分数表达请在相关函数改传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "risk": {"type": "string"},
                    },
                    "required": ["risk"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "count_clients_by_gender",
                "description": "适用于按性别（男/女）统计客户数量。必须传gender；不涉及默认百分比参数，若出现百分数表达请在相关函数改传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "gender": {"type": "string", "enum": ["男", "女"]},
                    },
                    "required": ["gender"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "avg_age_of_equity_viewers",
                "description": "适用于查询浏览权益类产品达到N次及以上客户的平均年龄。必须传min_view_count；不涉及默认百分比参数，若出现百分数表达请在相关函数改传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "min_view_count": {"type": "integer"},
                    },
                    "required": ["min_view_count"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "analyze_behavior_preference",
                "description": "适用于分析单个客户最关注/最偏好的产品类型。必须传user_id；不涉及默认百分比参数，若出现百分数表达请在相关函数改传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "predict_purchase_product",
                "description": "适用于预测客户未来一周最可能购买的产品。必须传user_id；不涉及默认百分比参数，若出现百分数表达请在相关函数改传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate_retirement_time",
                "description": "适用于计算客户距离退休还有多久。必须传user_id；不涉及默认百分比参数，若出现百分数表达请在相关函数改传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate_retirement_expense",
                "description": "适用于计算客户退休时月支出。必须传user_id；默认通胀由本地技能内部使用固定值，不由LLM计算；若用户给通胀百分数，相关函数参数要转小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate_required_reserve",
                "description": "适用于养老金缺口/养老资金缺口/退休最低需积攒金额测算。必须传user_id；默认life_expectancy=80、inflation=0.02、invest_rate=0.02；若用户给2%、3%等百分数，必须转成0.02、0.03。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                        "life_expectancy": {"type": "integer"},
                        "inflation": {"type": "number"},
                        "invest_rate": {"type": "number"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate_two_stage_required_reserve",
                "description": "适用于“前若干年一种通胀、之后另一种通胀（如10年后通胀升至3%）”的退休最低储备测算。必须传user_id；默认first_years=10、first_inflation=0.02、second_inflation=0.03；百分数必须转小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                        "first_years": {"type": "integer"},
                        "first_inflation": {"type": "number"},
                        "second_inflation": {"type": "number"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate_future_accumulation",
                "description": "适用于计算客户退休时可积累总金额（净资产复利+月结余积累）。必须传user_id；默认annual_rate=0.02；用户给年化百分数时必须转小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                        "annual_rate": {"type": "number"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "check_feasibility_and_adjust",
                "description": "适用于判断默认投资或特定保守策略能否达成养老目标，并给出调整方向。必须传user_id；默认收益/通胀由本地技能使用固定值；涉及百分数参数时统一传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "recommend_max_return_allocation",
                "description": "适用于追求收益最大化场景下给出配置建议。必须传user_id；默认按本地产品收益率与风险约束计算；涉及百分数参数时统一传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "recommend_min_vol_allocation",
                "description": "适用于在满足养老目标基础上最小化风险波动的稳健配置建议。必须传user_id；默认参数由本地技能内部处理；涉及百分数参数时统一传小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "recommend_longevity_product",
                "description": "适用于长寿风险（如预期寿命90岁）下建议增加的产品类型。必须传user_id；life_expectancy默认90；若用户给寿命相关比例表达，相关百分数参数统一用小数。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                        "life_expectancy": {"type": "integer"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "generate_pension_report",
                "description": "适用于生成完整养老规划建议书/养老报告（包含现状、目标、缺口、配置建议）。必须传user_id；报告内测算默认参数由本地技能统一计算；若用户输入百分数假设，必须先转小数再传参。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string"},
                    },
                    "required": ["user_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "contextual_open_advice",
                "description": "适用于开放式建议类问题，如怎么办、怎么规划、风险在哪里、下一步如何沟通。必须传question；可选user_id。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "user_id": {"type": "string"},
                    },
                    "required": ["question"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "skill_rule_fallback",
                "description": "适用于LLM无法确定具体技能时，回退到本地rule_run规则路由。必须传question；不涉及默认百分比参数，若传入百分数语义由本地规则与技能统一处理为小数。",
                "parameters": {
                    "type": "object",
                    "properties": {"question": {"type": "string"}},
                    "required": ["question"],
                },
            },
        },
    ]
