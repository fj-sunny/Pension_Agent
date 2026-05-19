"""建议书。"""
from typing import Any, Dict, Optional

from pension_agent.analytics.behavior import behavior_preference_with_count
from pension_agent.services.allocation import feasibility_adjustment, max_return_allocation, min_vol_allocation
from pension_agent.services.retirement import expense_at_retirement, future_accumulation, required_reserve, retirement_time_text
from pension_agent.utils.helpers import _normalize_rate, _to_int

def generate_report(client: Dict[str, Any], memory: Optional[Dict[str, Any]] = None) -> str:
    mem = memory or {}
    user_id = str(client.get("User_ID") or "")
    age = int(round(float(client.get("Age") or 0)))
    gender = str(client.get("Gender") or "")
    risk = str(client.get("Rsk_Cd") or "")
    net_asset = int(round(float(client.get("Net_Asset") or 0)))
    monthly_income = int(round(float(client.get("Monthly_Income") or 0)))
    monthly_expend = int(round(float(client.get("Monthly_Expend") or 0)))
    monthly_surplus = monthly_income - monthly_expend
    pension = int(round(float(client.get("Pension") or 0)))
    enterprise_ann = int(round(float(client.get("Enterprise_Ann") or 0)))

    retire_age_m = retirement_age_months(age, gender)
    retire_age_y = retire_age_m // 12
    retire_age_rem_m = retire_age_m % 12
    if retire_age_rem_m > 0:
        retire_age_text = f"{retire_age_y}岁{retire_age_rem_m}个月"
    else:
        retire_age_text = f"{retire_age_y}岁"
    retire_distance_text = retirement_time_text(client)

    runtime_assumptions = _build_runtime_assumptions("", mem)
    life_expectancy = _to_int(mem.get("life_expectancy_view"), 80)
    inflation = _normalize_rate(mem.get("_inflation"), _normalize_rate(runtime_assumptions["inflation"], 0.02))
    invest_rate = _normalize_rate(mem.get("_invest_rate"), _normalize_rate(runtime_assumptions["invest_rate"], 0.02))
    retirement_goal = str(mem.get("retirement_goal") or "消费水平不下降")
    allocation_preference = str(mem.get("allocation_preference") or "").strip()
    if allocation_preference == "收益最大化":
        alloc = max_return_allocation(client)
    else:
        alloc = min_vol_allocation(
            client,
            life_expectancy=life_expectancy,
            inflation=inflation,
            invest_rate=invest_rate,
        )

    if allocation_preference == "收益最大化":
        allocation_title = f"客户偏好收益最大化方案：{alloc}。"
    elif allocation_preference == "最小化风险波动":
        allocation_title = f"客户偏好最小化风险波动方案：{alloc}。"
    else:
        allocation_title = f"推荐资产配置方案：{alloc}。"

    detail = required_reserve_detail(
        client,
        life_expectancy=life_expectancy,
        invest_rate=invest_rate,
        pre_inflation=inflation,
        post_inflation=inflation,
    )
    expense_retire = detail["expense_retire"]
    post_months = detail["post_months"]
    living_pv = detail["living_pv"]
    pension_pv = detail["pension_pv"]
    need = detail["required"]
    have = int(future_accumulation_detail(client, annual_rate=invest_rate)["total"])
    gap = max(0, need - have)

    pref_info = behavior_preference_with_count(user_id) if user_id else {"product": "", "count": 0}
    pref = str(pref_info.get("product") or "现金理财")
    pref_count = int(pref_info.get("count") or 0)

    if age <= 35:
        age_advice = "客户处于早期积累阶段，建议尽早开始长期投资并持续投入，以放大复利效果。"
    elif age <= 50:
        age_advice = "客户处于资产扩张与稳健平衡阶段，建议兼顾增值与波动控制。"
    else:
        age_advice = "客户临近退休，建议优先保障本金安全与现金流稳定。"

    alloc_lines: List[str] = []
    alloc_desc = {
        "固收+产品": "用于覆盖主要养老资金缺口",
        "现金理财": "用于应对意外事件的流动性储备",
        "年金险": "用于对冲长寿风险，退休后可领取终身年金",
        "定期存款": "用于稳健保值",
        "短债类产品": "用于中短期安全配置",
        "权益类产品": "用于追求长期较高收益",
    }
    for prod_name, pct in parse_allocation_parts(alloc):
        desc = alloc_desc.get(prod_name, "")
        ret_str = f"{PRODUCTS[prod_name]['annual_return'] * 100:.1f}%" if prod_name in PRODUCTS else ""
        if ret_str:
            line = f"将{pct}%配置于{prod_name}（年化{ret_str}），{desc}；"
        else:
            line = f"将{pct}%配置于{prod_name}，{desc}；"
        alloc_lines.append(line)
    if not alloc_lines:
        alloc_lines.append(alloc)

    enterprise_ann_text = "无" if enterprise_ann == 0 else f"{enterprise_ann}元"
    le_view = mem.get("life_expectancy_view")
    if le_view is not None and _to_int(le_view, 80) > 80:
        life_hint = (
            f"客户预期寿命：{life_expectancy}岁，需关注长寿风险，可适当增加年金险等终身现金流产品。"
        )
    else:
        life_hint = "默认预期寿命：80岁，建议后续定期根据健康状况和家庭情况更新测算。"
    concerns = mem.get("concerns") if isinstance(mem.get("concerns"), list) else []
    concern_text = "、".join([str(x) for x in concerns if str(x).strip()]) if concerns else "暂无显式关注点，默认关注稳健与流动性平衡。"
    final_conclusion = (
        f"综合结论：当前测算下退休所需{need}元、可积累{have}元，"
        f"{'存在缺口，需按建议方案持续优化' if gap > 0 else '总体可覆盖养老目标，建议持续跟踪复盘'}。"
    )

    pref_detail = ""
    if pref and pref_count > 0:
        pref_detail = f"根据客户的浏览与购买记录（共{pref_count}次{pref}相关行为），推测客户偏好{pref}类产品"
        if pref == "现金理财":
            pref_detail += "，注重流动性与安全性。"
        elif pref == "定期存款":
            pref_detail += "，注重本金安全与稳定收益。"
        elif pref == "短债类产品":
            pref_detail += "，注重中短期稳健收益。"
        elif pref == "固收+产品":
            pref_detail += "，有一定风险承受意愿，追求中等偏上收益。"
        elif pref == "权益类产品":
            pref_detail += "，风险偏好较高，追求长期增值。"
        elif pref == "年金险":
            pref_detail += "，关注长期保障与养老现金流。"
        else:
            pref_detail += "。"
    else:
        pref_detail = "暂无足够的客户行为数据，默认建议按风险等级进行稳健配置。"

    retire_years = months_to_retire(client) // 12

    return "\n".join(
        [
            "1. 基本情况",
            f"客户ID：{user_id}，年龄：{age}岁，性别：{gender}，风险评级：{risk}。",
            f"当前净资产：{net_asset}元，每月收入：{monthly_income}元，每月支出：{monthly_expend}元，每月结余：{monthly_surplus}元（月收入{monthly_income}元 - 月支出{monthly_expend}元）。",
            f"每月退休金：{pension}元，企业年金（一次性提取）：{enterprise_ann_text}。",
            "",
            "2. 关键假设",
            f"预期寿命：{life_expectancy}岁，长期通胀率：{int(round(inflation * 100))}%，退休年龄：{retire_age_text}（距退休{retire_distance_text}）。",
            f"默认投资回报率：{int(round(invest_rate * 100))}%。",
            "",
            "3. 养老目标",
            f"每月可花费与当前{monthly_expend}元购买力相同的金额（退休时约为{expense_retire}元）。",
            "",
            "4. 退休资金需求测算",
            f"退休后存活{post_months}个月（预期寿命：{life_expectancy}岁 - 退休年龄{retire_age_text}）。",
            f"退休后预计总生活费需求：{living_pv}元。",
            f"其中养老金（先付年金现值）可支撑：{pension_pv}元。",
            f"{'企业年金一次性可补充：' + str(enterprise_ann) + '元。' if enterprise_ann > 0 else ''}",
            f"还有{need}元缺口需要通过投资积累来覆盖。",
            f"按默认投资回报率{int(round(invest_rate * 100))}%计算，退休时可积累：{have}元。",
            f"{'资金缺口：' + str(gap) + '元，需要通过优化投资方案来弥补。' if gap > 0 else '默认投资已可覆盖养老缺口。'}",
            "",
            "5. 客户行为与产品偏好",
            pref_detail,
            f"前序关注要点：{concern_text}",
            "",
            "6. 资产配置方式与具体方案",
            allocation_title,
            *alloc_lines,
            "",
            "7. 风险提示与执行建议",
            age_advice,
            f"客户目前{age}岁，距退休长达{retire_years}年，复利效应显著，建议尽早开始投资积累；" if retire_years > 20 else f"客户目前{age}岁，距退休{retire_years}年，建议抓紧时间优化配置；",
            f"在沟通中了解客户对{pref}偏好的原因，视情况适当增减{pref}的配置比例；" if pref else "",
            "随着客户投资能力与经验积累，若风险评级提升，还可增加权益类产品的配置以获取更高的长期收益。" if RISK_ORDER.get(risk, 1) <= 3 else "客户风险评级较高，可适度配置权益类产品追求长期增值。",
            "建议定期检视收支平衡与目标达成情况，至少每年复盘一次配置执行效果。",
            life_hint,
            final_conclusion,
        ]
    )


def basic_all_summary(client: Dict[str, Any]) -> str:
    user_id = str(client.get("User_ID") or "")
    age = int(round(float(client.get("Age") or 0)))
    gender = str(client.get("Gender") or "")
    risk = str(client.get("Rsk_Cd") or "")
    net_asset = int(round(float(client.get("Net_Asset") or 0)))
    monthly_income = int(round(float(client.get("Monthly_Income") or 0)))
    monthly_expend = int(round(float(client.get("Monthly_Expend") or 0)))
    monthly_surplus = monthly_income - monthly_expend
    pension = int(round(float(client.get("Pension") or 0)))
    enterprise_ann = int(round(float(client.get("Enterprise_Ann") or 0)))
    return (
        f"客户{user_id}，{age}岁，{gender}，风险评级{risk}，"
        f"当前净资产{net_asset}元，每月收入{monthly_income}元，"
        f"每月支出{monthly_expend}元，每月结余{monthly_surplus}元，"
        f"每月退休金{pension}元，企业年金{enterprise_ann}元。"
    )
