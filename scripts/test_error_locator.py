"""Error Locator 离线测试（Phase 2.3）。

不调用真实 Hy3 API，完全基于构造的 StepJudgment 列表验证确定性定位规则。
覆盖：Case A 全 CORRECT / B 直接 INCORRECT / C 起始即 INCORRECT /
      D UNCERTAIN 先于 INCORRECT / E 仅 UNCERTAIN 无 INCORRECT。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator.error_locator import locate_error
from src.schemas import StepJudgment


def mk(statuses):
    """把 ['CORRECT','INCORRECT',...] 转成 step_id 从 1 递增的 StepJudgment 列表。"""
    return [StepJudgment(step_id=i + 1, status=s, reason="t", confidence=1.0)
            for i, s in enumerate(statuses)]


def check(name, statuses, *, exp_status, exp_first_error,
          exp_uncertain=None, exp_incorrect=None):
    loc = locate_error(mk(statuses))
    ok = True
    msgs = []
    if loc.status != exp_status:
        ok = False
        msgs.append(f"status={loc.status!r} 期望 {exp_status!r}")
    if loc.first_error_step != exp_first_error:
        ok = False
        msgs.append(f"first_error_step={loc.first_error_step} 期望 {exp_first_error}")
    if exp_uncertain is not None and loc.first_uncertain_step != exp_uncertain:
        ok = False
        msgs.append(f"first_uncertain_step={loc.first_uncertain_step} 期望 {exp_uncertain}")
    if exp_incorrect is not None and loc.first_confirmed_incorrect_step != exp_incorrect:
        ok = False
        msgs.append(f"first_confirmed_incorrect_step={loc.first_confirmed_incorrect_step} 期望 {exp_incorrect}")
    status_mark = "PASS" if ok else "FAIL"
    msg = "" if ok else "  -> " + "; ".join(msgs)
    print(f"[{status_mark}] {name}  ({statuses}){msg}")
    return ok


def main():
    results = []

    # Case A：全部 CORRECT
    results.append(check(
        "Case A 全 CORRECT", ["CORRECT", "CORRECT", "CORRECT"],
        exp_status="NO_ERROR", exp_first_error=None,
        exp_uncertain=None, exp_incorrect=None))

    # Case B：首个非 CORRECT 直接为 INCORRECT
    results.append(check(
        "Case B CORRECT,INCORRECT,INCORRECT", ["CORRECT", "INCORRECT", "INCORRECT"],
        exp_status="LOCATED", exp_first_error=2,
        exp_uncertain=None, exp_incorrect=2))

    # Case C：起始即 INCORRECT
    results.append(check(
        "Case C INCORRECT,INCORRECT", ["INCORRECT", "INCORRECT"],
        exp_status="LOCATED", exp_first_error=1,
        exp_uncertain=None, exp_incorrect=1))

    # Case D：UNCERTAIN 先于 INCORRECT
    results.append(check(
        "Case D CORRECT,UNCERTAIN,INCORRECT", ["CORRECT", "UNCERTAIN", "INCORRECT"],
        exp_status="AMBIGUOUS", exp_first_error=None,
        exp_uncertain=2, exp_incorrect=3))

    # Case E：仅 UNCERTAIN，无 INCORRECT
    results.append(check(
        "Case E CORRECT,UNCERTAIN,CORRECT", ["CORRECT", "UNCERTAIN", "CORRECT"],
        exp_status="AMBIGUOUS", exp_first_error=None,
        exp_uncertain=2, exp_incorrect=None))

    total = len(results)
    passed = sum(results)
    print(f"\n总计 {total} 项，通过 {passed} 项。")
    if passed != total:
        print("存在失败用例！")
        sys.exit(1)
    print("全部通过 ✅")


if __name__ == "__main__":
    main()
