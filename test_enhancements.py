# -*- coding: utf-8 -*-
"""结构化改造回归自测（需可连接 run.py 中配置的 MySQL 且 base_table 含 V500001 测试行）。"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RUN_PY = ROOT / "run.py"


def _load_run():
    spec = importlib.util.spec_from_file_location("pension_run", RUN_PY)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pension_run"] = mod
    spec.loader.exec_module(mod)
    return mod


def _int_from_answer(text: str) -> int | None:
    m = re.search(r"-?\d+", str(text or ""))
    return int(m.group(0)) if m else None


def main() -> None:
    r = _load_run()
    run = r.run
    get_client = r.get_client
    required_reserve = r.required_reserve
    required_reserve_two_stage_detail = r.required_reserve_two_stage_detail

    cases: list[tuple[str, Any]] = []

    def t1(ans: str) -> bool:
        c = get_client("V500001")
        if not c:
            return False
        exp = f'{int(round(float(c.get("Age") or 0)))}岁'
        return exp in ans or ans.replace(" ", "") == exp

    cases.append(("客户V500001现在年龄多大？", t1))
    cases.append(("客户V999999现在年龄多大？", lambda a: a == "用户不存在"))
    cases.append(("V999999养老金缺口是多少？", lambda a: a == "用户不存在"))
    cases.append(("客户V999999未来一周最可能购买什么？", lambda a: a == "用户不存在"))
    cases.append(("我有多少客户年龄在30岁及以上？", lambda a: a != "用户不存在" and "个" in a))

    def t6(ans: str) -> bool:
        return "现金理财" in ans and ans != "用户不存在"

    cases.append(("客户V500001未来一个星期内最可能购买的产品是什么？", t6))

    def t7(ans: str) -> bool:
        cl = get_client("V500001")
        if not cl:
            return False
        exp = required_reserve(cl, life_expectancy=80, invest_rate=0.02, post_inflation=0.02)
        got = _int_from_answer(ans)
        return got == exp

    cases.append(
        (
            "客户V500001在退休时最低需要积攒多少钱，才能维持消费水平不下降？",
            t7,
        )
    )

    def t8(ans: str) -> bool:
        cl = get_client("V500001")
        if not cl:
            return False
        det = required_reserve_two_stage_detail(
            cl,
            first_years=10,
            first_inflation=0.02,
            second_inflation=0.03,
            life_expectancy=80,
            invest_rate=0.02,
        )
        exp = int(det["required"])
        got = _int_from_answer(ans)
        return got is not None and abs(got - exp) <= 2 and 1_930_000 <= got <= 1_970_000

    cases.append(
        (
            "如果10年后通胀率提升到3%，客户V500001退休时最低需要积攒多少钱？",
            t8,
        )
    )

    cases.append(
        (
            "客户V500001想要在满足养老需求基础上最小化风险波动，请为他提供资产配置方案。",
            lambda a: "固收+产品配置73%" in a
            and "现金理财配置10%" in a
            and "年金险配置17%" in a,
        )
    )

    def t10() -> bool:
        run("如果客户V500001想要追求收益最大化")
        rep = run("请为客户V500001生成养老规划建议书")
        if "用户不存在" in rep:
            return False
        return "收益最大化" not in rep

    cases.append(("sequential_hypothetical_then_report", lambda _: t10()))  # type: ignore[arg-type]

    def t11() -> bool:
        run("客户V500001想要在满足养老需求基础上最小化风险波动")
        rep = run("请为客户V500001生成养老规划建议书")
        if "用户不存在" in rep:
            return False
        return "最小化风险波动" in rep

    cases.append(("sequential_opinion_minvol_then_report", lambda _: t11()))  # type: ignore[arg-type]

    passed = 0
    for i, (q, check) in enumerate(cases, 1):
        if q.startswith("sequential"):
            try:
                ok = check("")
            except Exception:
                ok = False
            label = q
        else:
            try:
                ans = run(q)
            except Exception as exc:
                ans = f"[EXCEPTION]{exc}"
                ok = False
            else:
                try:
                    ok = bool(check(ans))
                except Exception:
                    ok = False
            label = q[:60] + ("…" if len(q) > 60 else "")
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        print(f"{i}. {status} {label}")
        if not ok and not q.startswith("sequential"):
            print(f"   输出: {str(ans)[:200]}")

    print(f"\n合计 PASS {passed}/{len(cases)}")
    print(
        "\n涉及的主要函数: understand_question, ensure_client_or_not_found, is_user_specific_intent, "
        "reflect_numeric_answer, required_reserve_two_stage_detail, _runtime_memory_for_report, "
        "_apply_reflect, rule_run, run, purchase_prediction, feasibility_adjustment, "
        "skill_generate_pension_report, execute_skill, agent_run"
    )


if __name__ == "__main__":
    main()
