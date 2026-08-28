"""离线冒烟测试（无需真实 API Key）。

目标：在不依赖网络与真实密钥的前提下，验证
    Solver -> 解析 -> 结构化 这条本地管道是通的。

运行：python scripts/smoke_test.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.solver import Solver, parse_solution


class FakeHy3Client:
    """替身 client：返回一段固定的、符合格式的解答文本，不发起网络请求。"""

    SAMPLE = """Step 1: Write the equation x^2 - 5x + 6 = 0 and factor the quadratic.
Step 2: Factor as (x - 2)(x - 3) = 0 since -2 and -3 sum to -5 and multiply to 6.
Step 3: Apply the zero-product property: x - 2 = 0 or x - 3 = 0.
Final Answer: x = 2 or x = 3"""

    def chat(self, messages, **kwargs):
        # 校验输入消息结构合理
        assert any(m["role"] == "system" for m in messages), "缺少 system 消息"
        assert any(m["role"] == "user" for m in messages), "缺少 user 消息"
        return self.SAMPLE


def main() -> int:
    print("[smoke] 使用 FakeHy3Client 验证解析管道...")
    solver = Solver(client=FakeHy3Client())
    problem = "Solve x^2 - 5x + 6 = 0."
    raw = solver.solve(problem)
    print("\n[smoke] Hy3 原始返回：\n" + raw)

    parsed = parse_solution(raw)
    print("\n[smoke] 结构化解析结果：")
    print(f"  步骤数: {len(parsed['steps'])}")
    for s in parsed["steps"]:
        print(f"  Step {s['index']}: {s['content'][:60]}{'...' if len(s['content']) > 60 else ''}")
    print(f"  Final Answer: {parsed['final_answer']}")

    # 断言校验
    assert len(parsed["steps"]) == 3, "步骤数应为 3"
    assert parsed["final_answer"] == "x = 2 or x = 3", "最终答案解析错误"
    print("\n[smoke] 全部断言通过 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
