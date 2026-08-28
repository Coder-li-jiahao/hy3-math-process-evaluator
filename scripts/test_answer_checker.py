"""AnswerChecker 离线单元测试（无需真实 API Key）。

运行：python scripts/test_answer_checker.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator.answer_checker import AnswerChecker
from src.solver import parse_solution, build_evaluation_result

CHECKER = AnswerChecker(tolerance=1e-6)

# (gold, model, 期望结果, 说明, [可选]容差)
CASES = [
    ("42", "42", True, "整数相等"),
    ("0.5", "1/2", True, "浮点 0.5 等价于分数 1/2"),
    ("2,3", "3,2", True, "多答案集合无序等价"),
    ("x^2-1", "(x-1)(x+1)", True, "代数表达式数学等价"),
    ("5", "6", False, "整数不等"),
    # 额外覆盖
    ("x = 2, x = 3", "2, 3", True, "方程形式答案取 RHS 后与集合等价"),
    ("1/3", "0.33", False, "1/3 与 0.33 在默认容差下不等"),
    ("1/3", "0.3333", True, "放宽容差后可判等", 1e-2),
]


def main() -> int:
    passed = 0
    total = 0
    for case in CASES:
        gold, model, expected = case[0], case[1], case[2]
        note = case[3]
        tol = case[4] if len(case) > 4 else None
        got = CHECKER.check(gold, model, tolerance=tol)
        ok = got == expected
        total += 1
        passed += 1 if ok else 0
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {note}: check({gold!r}, {model!r}) = {got} (期望 {expected})")

    # 集成测试：把 solver 解析结果整理为统一结构
    sample_solution = (
        "Step 1: Solve x^2 - 5x + 6 = 0 by factoring.\n"
        "Step 2: (x-2)(x-3)=0.\n"
        "Final Answer: 2, 3"
    )
    parsed = parse_solution(sample_solution)
    assert len(parsed["steps"]) == 2, "解析步数应为 2"

    result = build_evaluation_result(
        problem_id="demo-1",
        problem="Solve x^2 - 5x + 6 = 0.",
        gold_answer="2,3",
        solution_text=sample_solution,
    )
    assert result.model_final_answer == "2, 3", result.model_final_answer
    assert result.answer_correct is True
    assert result.process_correct is None
    assert result.first_error_step is None
    assert result.primary_error_type is None
    print(f"[PASS] 集成测试：build_evaluation_result 生成结构化结果，answer_correct={result.answer_correct}")

    print(f"\n结果：{passed}/{total} 通过")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
