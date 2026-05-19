import subprocess
import sys
from pathlib import Path


QUESTIONS = [
    # 基础字段
    "客户V500001现在年龄多大？",
    "V500001今年几岁？",
    "客户 V500001 的当前年龄是多少？",
    "客户V500001风险评级是什么？",
    "V500001风险承受能力是什么？",
    "客户V500001每月收入是多少？",
    "客户V500001每月支出是多少？",
    "客户V500001净资产是多少？",
    "客户V500001企业年金是多少？",
    "客户V500001基础信息是什么？",
    # 退休测算
    "客户V500003距离退休还有多久？",
    "V500003多久后退休？",
    "客户V500001刚退休时每月需要支出多少钱？",
    "V500001退休时月支出是多少？",
    "客户V500001养老金缺口是多少？",
    "客户V500001养老资金缺口是多少？",
    "客户V500001退休时最低需要储备多少钱？",
    "客户V500001退休时能积累多少钱？",
    "V500001退休时有多少钱？",
    # 配置方案
    "客户V500001默认投资能否达成养老目标？",
    "客户V500001如果全部投资定期存款，够不够养老？",
    "客户V500001收益最大化怎么配置？",
    "如果客户V500001想要追求最高收益，请给出配置方案。",
    "客户V500001最小化风险波动怎么配置？",
    "客户V500001稳健配置方案是什么？",
    "如果客户V500001预期寿命90岁，他最可能增加什么产品配置？",
    "客户V500001面临长寿风险应该增加什么产品？",
    # 行为分析
    "客户V500001对什么类型的产品行为最多？",
    "V500001最关注哪类产品？",
    "客户V500001最感兴趣的产品是什么？",
    "客户V500001未来一周最可能购买什么？",
    "V500001未来7天最可能买什么产品？",
    # 聚合
    "我有多少客户年龄在30岁及以上？",
    "年龄30岁以上客户有多少？",
    "30岁以下客户有多少？",
    "R3风险等级客户有多少？",
    "男客户有多少？",
    "浏览权益类产品在2次及以上的客户，他们的平均年龄是多大？",
    # 建议书
    "请为客户V500001生成养老规划建议书。",
    "给V500001出一份养老建议书。",
    "客户V500001的养老规划报告。",
]


def run_one_question(run_py: Path, question: str) -> str:
    result = subprocess.run(
        [sys.executable, str(run_py), question],
        capture_output=True,
        text=False,
    )
    def _decode(raw: bytes) -> str:
        for enc in ("utf-8", "gbk", "cp936"):
            try:
                return raw.decode(enc).strip()
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="replace").strip()

    if result.returncode != 0:
        err = _decode(result.stderr or b"")
        return f"[ERROR] returncode={result.returncode} stderr={err}"
    return _decode(result.stdout or b"")


def main() -> None:
    current_dir = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
    run_py = current_dir / "run.py"
    if not run_py.exists():
        print(f"[ERROR] 未找到 {run_py}")
        return

    print(f"测试文件: {run_py}")
    print("=" * 80)
    empty_count = 0

    for idx, question in enumerate(QUESTIONS, start=1):
        answer = run_one_question(run_py, question)
        print(f"{idx}.")
        print(f"问题：{question}")
        print(f"输出：{answer}")
        if answer == "":
            print("[EMPTY WARNING]")
            empty_count += 1
        print("-" * 80)

    print(f"总问题数：{len(QUESTIONS)}")
    print(f"空输出数量：{empty_count}")


if __name__ == "__main__":
    main()
