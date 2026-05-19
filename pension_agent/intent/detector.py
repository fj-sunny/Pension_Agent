"""意图检测。"""
import re
from typing import Optional

from pension_agent.intent.open_advice import is_open_advice_question
from pension_agent.utils.text import extract_user_id, normalize_question

def detect_intent(q: str) -> str:
    text = normalize_question(q)
    raw = q or ""

    # ---- aggregate_count helpers ----
    _count_words = [
        "有多少客户", "客户有多少个", "有多少个客户", "多少客户", "客户有多少",
        "有几个客户", "几个客户", "几位客户", "有多少人", "多少人",
        "一共多少客户", "总共多少客户", "客户总共", "有多少个", "数量是多少",
        "客户数", "客户数量", "客户总数",
    ]
    _has_count = any(k in text for k in _count_words)

    # report：最高优先级
    if any(k in text for k in [
        "建议书", "规划书", "投资建议书", "生成报告", "出一份", "生成一份",
        "养老报告", "出个报告", "养老规划方案", "规划报告", "养老方案",
        "出份报告", "出份建议书", "写一份报告", "生成养老规划", "出具建议书",
        "做一份规划", "生成建议书", "写个建议书", "出具养老", "给出建议书",
        "做一份养老规划", "出一份养老", "给出规划", "出规划", "出建议书",
        "写份建议书", "写份报告", "给出报告", "做个规划", "给出一份",
        "做份报告", "做份建议书", "生成一份建议", "写个报告", "做规划",
        "写一份建议书", "做个养老规划", "养老规划", "做养老规划",
        "生成规划", "出养老方案", "做方案", "出方案", "写报告",
    ]):
        return "report"

    # two-stage inflation
    if (re.search(r"\d+年后.*通胀.*\d+%", text)
        or re.search(r"前\d+年.*通胀.*\d+%", text)
        or re.search(r"通胀.*\d+年后.*(?:提升|升|变|调|涨).*\d+%", text)
        or (re.search(r"\d+年后", text) and "通胀" in text and re.search(r"(?:提升|升至|升到|变为|调到|涨到|提高到)\D*\d+%", text))
        or (re.search(r"\d+年后", text) and re.search(r"通胀.*(?:提升|升|涨|变|调).*\d+%", text))
        or (re.search(r"前\d+年", text) and re.search(r"后.*\d+%", text) and "通胀" in text)
    ):
        return "two_stage_required_reserve"

    # aggregate_avg_age equity viewers
    if ("浏览" in text or "操作" in text) and any(k in text for k in ["权益类产品", "权益产品", "权益类"]) and ("平均年龄" in text):
        return "aggregate_avg_age_equity_view"

    # generic behavior aggregate: e.g. "浏览X产品在N次及以上的客户平均Y"
    if re.search(r"(?:浏览|购买|收藏|操作).*(?:产品|基金|理财|存款|年金).*\d+次", text) and ("平均" in text):
        return "aggregate_behavior_stat"

    # aggregate_avg_field
    if ("平均" in text) and any(k in text for k in [
        "平均年龄", "平均月收入", "平均每月收入", "平均收入",
        "平均月支出", "平均每月支出", "平均支出", "平均净资产",
        "平均结余", "平均资产",
    ]):
        return "aggregate_avg_field"

    # aggregate_count: unified - handles age, risk, gender, field threshold, combined conditions
    if _has_count or re.search(r"(?:有多少|几个|几位|多少个).*(?:客户|人)", text) \
       or re.search(r"(?:客户|人).*(?:有多少|有几个|有几位|多少个)", text):
        return "aggregate_count"

    # longevity_product
    if any(k in text for k in [
        "寿命延长", "人均寿命延长", "预期寿命延长",
        "长寿风险", "应对长寿", "寿命会延长", "寿命变长",
    ]):
        if any(k in text for k in ["增加什么", "增加哪", "配置什么", "最可能增加", "应该增加", "添加什么", "增配什么"]):
            return "longevity_product"
        if "长寿风险" in text:
            return "longevity_product"
        if re.search(r"寿命.*(?:延长|到|为)", text):
            return "longevity_product"
    if re.search(r"(?:活到|寿命到|寿命延长到|预期寿命)\D*\d{2}", text) \
       and any(k in text for k in ["增加什么", "增加哪", "配置", "产品", "增配", "增加"]):
        return "longevity_product"

    if any(k in text for k in [
        "最小化风险波动", "风险最小", "波动最小", "稳健配置",
        "满足养老需求基础上降低风险", "最小化风险", "最小化波动",
        "降低风险波动", "最低风险", "稳健方案", "保守配置",
        "在满足养老需求基础上最小化", "在满足养老",
        "满足养老需求基础上最小化风险", "降低波动",
    ]):
        return "min_vol_allocation"

    if any(k in text for k in [
        "收益最大化", "追求最高收益", "投资收益最高", "最大化投资收益",
        "追求收益最大化", "投资收益最大化", "最大化收益", "收益最高",
        "追求投资收益最大化", "最大收益", "收益最大", "最大投资收益",
    ]):
        return "max_return_allocation"

    if any(k in text for k in [
        "能否达成目标", "能不能达成目标", "是否达成养老目标", "够不够养老",
        "不够怎么办", "如何调整", "全部投资定期存款", "默认投资能否",
        "能否达成", "是否能达成", "能否满足", "是否满足", "够不够",
        "是否足够", "是否够", "能达标", "达不到", "能否实现",
        "够不够退休", "能不能达成", "是否达标", "达成养老目标",
        "能否达到", "是否达到", "能不能满足", "够不够用",
        "能否维持", "是否能维持", "如果不能", "如不能",
        "是否可行", "可行吗", "够吗", "够用吗", "足够吗",
    ]):
        return "feasibility_adjustment"
    if ("默认投资" in text or "全部投资定期" in text or "投资定期存款" in text or "全部投资" in text) \
       and any(k in text for k in ["达成", "满足", "足够", "够", "能否", "是否", "能不能", "可以吗", "可行"]):
        return "feasibility_adjustment"

    if any(k in text for k in [
        "行为最多", "偏好什么产品", "最关注", "最感兴趣", "浏览最多",
        "操作最多", "关注哪类产品", "产品行为最多", "什么类型产品行为最多",
        "最喜欢什么产品", "产品偏好", "行为偏好", "最常浏览",
        "最常买", "最喜欢", "偏好哪类", "偏好哪种", "喜欢哪类",
        "对什么类型", "关注什么产品", "最常操作", "最多行为",
        "最频繁", "哪类产品行为", "哪种产品行为", "对什么产品",
        "什么产品行为", "偏好是什么", "偏好什么", "最多产品",
    ]):
        return "behavior_preference"

    if any(k in text for k in [
        "未来一个星期", "未来一周", "未来7天", "未来七天",
        "接下来最可能购买", "最可能买什么", "最可能购买哪类产品",
        "下一步可能买", "下周最可能", "一周内最可能购买",
        "未来可能购买", "预测购买", "最可能购买什么", "可能会买什么",
        "可能买什么产品", "最可能购买产品", "下周可能购买",
        "下一周最可能", "未来最可能购买", "未来最可能买",
    ]):
        return "purchase_prediction"

    if any(k in text for k in ["企业年金", "第二支柱", "年金一次性", "企业补充养老"]):
        return "enterprise_ann"

    # basic_income: check with exclusions
    if any(k in text for k in [
        "月收入是多少", "每月收入多少", "收入是多少", "月收入多少",
        "每月收入是", "月薪", "每月工资", "工资是多少", "每月赚多少",
        "月收入", "收入多少",
    ]):
        if "平均" not in text and not _has_count and "退休" not in text:
            return "basic_income"

    # basic_expend
    if any(k in text for k in [
        "月支出是多少", "每月支出多少", "当前支出多少", "消费支出是多少",
        "月支出多少", "每月花多少", "月花费", "每月消费", "月消费",
        "每月开销", "月开销", "月支出", "支出多少", "支出是多少",
        "花费多少", "消费多少", "消费是多少", "花费是多少",
    ]):
        if "平均" not in text and not _has_count and "退休" not in text:
            return "basic_expend"

    # basic_net_asset
    if any(k in text for k in [
        "净资产是多少", "当前资产是多少", "现有资产是多少", "资产有多少",
        "净资产多少", "总资产", "有多少资产", "资产是多少",
        "净资产", "资产多少",
    ]):
        if "平均" not in text and not _has_count:
            return "basic_net_asset"

    # basic_gender
    if any(k in text for k in [
        "性别是什么", "是男是女", "性别是", "什么性别", "男还是女",
        "是男还是女", "男还是女", "性别",
    ]):
        if not _has_count:
            return "basic_gender"

    # basic_all
    if any(k in text for k in [
        "基本情况", "基础信息", "客户画像", "全部信息", "所有信息",
        "基本信息", "详细信息", "个人信息", "客户信息", "基本资料",
    ]):
        return "basic_all"

    # retirement_time
    if any(k in text for k in [
        "距离退休", "离退休", "还有多久退休", "多久后退休",
        "什么时候退休", "几年后退休", "距退休", "退休还有多久",
        "退休时间", "多长时间退休", "还有几年退休", "几年能退休",
        "何时退休", "到退休还有", "退休还要多久", "多少年后退休",
        "还要多久退休", "退休倒计时", "多久退休", "退休年龄",
        "几岁退休", "多大退休", "多大能退休", "什么时候能退休",
        "还有多少年退休", "多少年退休", "多少年能退休",
    ]):
        return "retirement_time"

    # retirement_expense
    if any(k in text for k in [
        "刚退休时每月需要支出", "退休时月支出", "退休后消费水平不下降每月要花",
        "退休时每月花费", "维持当前消费水平需要多少钱",
        "退休后每月花多少", "退休时月花费", "退休时每月要花多少",
        "退休时每月消费", "退休第一个月支出", "刚退休月支出",
        "退休时支出", "退休时每月需要多少", "退休后每月支出",
        "退休时每月支出多少", "退休后月支出",
        "退休时月支出", "退休后每月花费", "退休后每月需要支出",
        "退休后每月要花", "退休时需要每月", "退休每月花费",
        "退休后每月需要花", "退休时需要支出多少", "退休后每月需要多少",
        "退休时每月开销", "退休后每月开销", "退休时花多少",
        "刚退休时候月支出", "刚退休时候每月",
    ]):
        if "最低需要积攒" not in text and "需要积攒" not in text and "养老金缺口" not in text:
            return "retirement_expense"
    if ("退休" in text) and ("消费水平不下降" in text) and ("每月" in text or "月" in text) \
       and ("支出" in text or "花" in text or "需要" in text):
        if "积攒" not in text and "积累" not in text and "缺口" not in text:
            return "retirement_expense"

    # required_reserve
    if any(k in text for k in [
        "最低需要积攒", "最低需要储备", "养老资金缺口", "养老金缺口",
        "养老缺口", "退休时需要多少钱", "维持消费水平不下降需要准备多少钱",
        "需要攒多少钱", "退休需要准备多少", "养老需要多少资金",
        "退休前需要积累多少", "退休最低需要多少", "养老储备",
        "需要积攒多少", "最低储备", "退休时最低需要积攒",
        "退休时最低需要多少钱", "退休最少需要", "最低需积攒",
        "退休需要攒多少", "需要准备多少钱", "退休最低需储备",
        "养老需要准备", "需要储备多少", "养老需要多少钱",
        "最少需要积攒", "退休前需积攒", "退休准备多少",
        "维持消费水平需要积攒", "维持消费水平需要多少", "需要攒多少",
        "需要存多少", "退休所需资金", "最低需要多少钱",
        "退休时最低需要", "退休时最少需要", "才能维持",
        "资金缺口", "养老缺口是多少", "缺口是多少",
        "维持消费水平不下降需要多少钱", "消费水平不下降需要多少",
    ]):
        return "required_reserve"
    if ("退休" in text or "养老" in text) and ("维持" in text or "消费水平不下降" in text) \
       and any(k in text for k in ["积攒", "积累", "准备", "需要多少钱", "储备"]):
        return "required_reserve"

    # basic_pension
    if any(k in text for k in [
        "养老金", "退休金", "社保", "每月可领", "退休后每月收入",
        "每月退休金", "退休金是多少", "养老金是多少", "社保金额",
        "退休后领多少", "退休后月收入", "退休金多少", "养老金多少",
    ]):
        if "养老金缺口" not in text and "养老缺口" not in text and "养老资金缺口" not in text:
            return "basic_pension"

    # future_accumulation
    if any(k in text for k in [
        "可以积攒", "能积累", "能攒下", "退休时有多少钱",
        "退休时可积累", "退休时能攒多少钱", "退休时能积累多少",
        "退休时能积攒多少", "积累多少", "攒下多少",
        "退休时积蓄", "退休能攒多少", "退休可以积累",
        "退休时能攒多少", "退休能积累多少", "退休时有多少存款",
        "退休时总资产", "退休攒多少", "退休时能存多少",
        "退休时可以积攒", "退休积累多少", "积攒多少钱",
        "能存下多少", "能攒多少钱", "退休时可积攒",
        "退休时积攒多少", "可以积累多少", "能攒多少",
        "可以攒多少", "退休能存多少",
    ]):
        return "future_accumulation"

    # monthly_surplus
    if any(k in text for k in [
        "每月结余", "月结余", "每个月能剩", "每月能剩",
        "收入减支出", "可结余", "结余多少", "月余额",
        "每月能存多少", "月剩余", "每月存多少",
        "结余是多少", "每月剩余", "每个月剩下", "月净收入",
        "每月净剩", "结余", "能剩多少", "月存多少",
        "每月可以存", "月省下", "每月省", "存多少钱",
        "剩多少钱", "能存多少",
    ]):
        if "退休" not in text:
            return "monthly_surplus"

    # basic_risk
    if any(k in text for k in [
        "风险等级", "风险评级", "风险承受能力", "风险偏好等级",
        "风险级别", "风险水平", "风险评估", "承受风险等级", "可承受风险",
        "风险承受", "风险类型",
    ]):
        if not _has_count and "平均" not in text:
            return "basic_risk"

    # basic_age
    if any(k in text for k in [
        "年龄", "几岁", "多大", "多少岁", "当前年龄", "现在年龄",
        "岁数", "多大年龄", "多大年纪", "周岁", "今年多大",
        "现在多大", "多大岁数",
    ]):
        if not _has_count and "平均" not in text \
           and "退休" not in text and "浏览" not in text:
            return "basic_age"

    if is_open_advice_question(q):
        return "open_advice"

    # 宽泛兜底：有用户ID时尝试匹配更多
    if extract_user_id(raw):
        if "收入" in text and "支出" not in text and "平均" not in text and "退休" not in text:
            return "basic_income"
        if ("支出" in text or "花费" in text or "消费" in text) and "收入" not in text and "平均" not in text and "退休" not in text:
            return "basic_expend"
        if "性别" in text:
            return "basic_gender"
        if ("风险" in text) and any(k in text for k in ["等级", "评级", "级别", "水平", "承受"]):
            return "basic_risk"
        if re.search(r"(?:年龄|几岁|多大|多少岁|岁数)", text) and "退休" not in text and "平均" not in text:
            return "basic_age"
        if "结余" in text or "月省" in text or "月存" in text or "存多少" in text:
            return "monthly_surplus"
        if ("退休金" in text or "养老金" in text or "社保" in text) and "缺口" not in text:
            return "basic_pension"
        if ("净资产" in text or "资产" in text) and "配置" not in text and "投资" not in text:
            return "basic_net_asset"

    return "unknown"


AGGREGATE_INTENTS = frozenset({
    "aggregate_count",
    "aggregate_avg_age_equity_view",
    "aggregate_behavior_stat",
    "aggregate_avg_field",
})


def is_aggregate_intent(intent: str) -> bool:
    return intent in AGGREGATE_INTENTS


def is_user_specific_intent(intent: str) -> bool:
    return intent in {
        "basic_age",
        "basic_gender",
        "basic_risk",
        "basic_income",
        "basic_expend",
        "basic_net_asset",
        "monthly_surplus",
        "basic_pension",
        "enterprise_ann",
        "basic_all",
        "retirement_time",
        "retirement_expense",
        "required_reserve",
        "two_stage_required_reserve",
        "future_accumulation",
        "feasibility_adjustment",
        "behavior_preference",
        "purchase_prediction",
        "longevity_product",
        "max_return_allocation",
        "min_vol_allocation",
        "report",
        "open_advice",
    }
