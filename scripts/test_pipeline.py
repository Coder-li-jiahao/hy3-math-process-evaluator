"""评测编排层离线测试（无需真实 API Key）。

目标：在不依赖网络与真实密钥的前提下，验证
    Solver -> 解析 -> Answer Checker -> EvaluationResult -> 落盘 JSON
这条完整编排链路是通的，且确定性答案比对结果正确。

运行：python scripts/test_pipeline.py
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator.pipeline import evaluate
from src.schemas import EvaluationResult


class FakeHy3Client:
    """替身 client：返回一段固定、符合格式的解答文本，不发起网络请求。"""

    SAMPLE = """Step 1: Write the equation x^2 - 5x + 6 = 0 and factor the quadratic.
Step 2: Factor as (x - 2)(x - 3) = 0 since -2 and -3 sum to -5 and multiply to 6.
Step 3: Apply the zero-product property: x - 2 = 0 or x - 3 = 0.
Final Answer: x = 2 or x = 3"""

    def chat(self, messages, **kwargs):
        assert any(m["role"] == "system" for m in messages), "缺少 system 消息"
        assert any(m["role"] == "user" for m in messages), "缺少 user 消息"
        return self.SAMPLE


def _run_case(problem, gold, expect_correct, label, tmpdir):
    result = evaluate(
        problem,
        gold,
        problem_id="case_unit",
        client=FakeHy3Client(),
        save=True,
        output_dir=tmpdir,
    )
    assert isinstance(result, EvaluationResult), f"[{label}] 返回类型应为 EvaluationResult"
    assert result.answer_correct is expect_correct, (
        f"[{label}] answer_correct 应为 {expect_correct}，实际 {result.answer_correct}"
    )
    # 落盘校验：文件应存在且可反向解析为 EvaluationResult
    path = os.path.join(tmpdir, f"{result.problem_id}.json")
    assert os.path.exists(path), f"[{label}] 未生成结果文件 {path}"
    with open(path, "r", encoding="utf-8") as f:
        reloaded = EvaluationResult.model_validate_json(f.read())
    assert reloaded.answer_correct == result.answer_correct, f"[{label}] 落盘往返不一致"
    print(f"  ✅ {label}: answer_correct={result.answer_correct}, 步骤数={len(result.steps)}")
    return result


def main() -> int:
    print("[pipeline] 使用 FakeHy3Client 验证编排 + 落盘链路...")
    with tempfile.TemporaryDirectory() as tmpdir:
        # 1) gold 正确（无序集合等价：2,3 与 x=2 or x=3）
        r1 = _run_case(
            "Solve x^2 - 5x + 6 = 0.",
            "2, 3",
            True,
            "gold 正确（集合无序等价）",
            tmpdir,
        )
        assert len(r1.steps) == 3, "步骤数应为 3"
        assert r1.model_final_answer == "x = 2 or x = 3", "最终答案解析错误"

        # 2) gold 错误
        _run_case(
            "Solve x^2 - 5x + 6 = 0.",
            "5, 7",
            False,
            "gold 错误",
            tmpdir,
        )

        # 3) 缺省 problem_id 时生成稳定 ID（哈希），不依赖传入
        r3 = evaluate(
            "Integrate 2x dx.",
            "x^2",
            client=FakeHy3Client(),
            save=True,
            output_dir=tmpdir,
        )
        assert r3.problem_id.startswith("prob_"), "缺省 problem_id 应以 prob_ 开头"
        print(f"  ✅ 自动生成 problem_id: {r3.problem_id}")

    print("\n[pipeline] 全部断言通过 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
