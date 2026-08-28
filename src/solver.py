"""解题器 Solver。

职责（第一阶段 MVP）：接收一道数学题，要求 Hy3 输出分步骤解答
（Step 1 / Step 2 / ... / Final Answer），并返回完整文本。
同时提供轻量的结构化解析函数，供后续阶段（过程评估、错误定位）复用。
"""

import os
import re

from .hy3_client import Hy3Client

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "prompts", "solve_math.txt")


def load_system_prompt(path: str = _PROMPT_PATH) -> str:
    """读取解题 system prompt 模板。"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class Solver:
    """将数学题转换为 Hy3 的分步骤解答。"""

    def __init__(self, client=None, system_prompt: str | None = None):
        # 允许注入替身 client（测试用）；默认使用真实 Hy3Client
        self.client = client if client is not None else Hy3Client()
        self.system_prompt = system_prompt if system_prompt is not None else load_system_prompt()

    def solve(self, problem: str, *, temperature: float = 0.3) -> str:
        """调用 Hy3 生成完整分步骤解答文本。

        Args:
            problem: 用户的数学题字符串。
            temperature: 采样温度。

        Returns:
            模型返回的原始解答文本（含 Step 1..N 与 Final Answer）。
        """
        problem = (problem or "").strip()
        if not problem:
            raise ValueError("题目为空，无法求解。")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": problem},
        ]
        return self.client.chat(messages, temperature=temperature)


# ---------- 结构化解析（为后续阶段预留） ----------

_STEP_RE = re.compile(r"Step\s+(\d+)\s*[:\-\.]?\s*(.*?)(?=Step\s+\d+\s*[:\-\.]?|Final Answer\s*[:\-\.]?|$)",
                      re.DOTALL | re.IGNORECASE)
_FINAL_RE = re.compile(r"Final Answer\s*[:\-\.]?\s*(.*)", re.DOTALL | re.IGNORECASE)


def parse_solution(text: str) -> dict:
    """将解答文本解析为结构化字典。

    Returns:
        {
            "steps": [{"index": int, "content": str}, ...],
            "final_answer": str,
        }
    本函数为后续“过程评估 / 错误定位”阶段提供基础，MVP 的 CLI 仅打印原始文本。
    """
    steps = []
    for m in _STEP_RE.finditer(text):
        idx = int(m.group(1))
        content = m.group(2).strip()
        steps.append({"index": idx, "content": content})

    final_answer = ""
    fm = _FINAL_RE.search(text)
    if fm:
        final_answer = fm.group(1).strip()

    return {"steps": steps, "final_answer": final_answer}


# ---------- 统一评测结构（Phase 2） ----------

def build_evaluation_result(problem_id: str, problem: str, gold_answer: str,
                            solution_text: str, tolerance: float = 1e-6):
    """将解析结果与标准答案整理为统一的 EvaluationResult。

    兼容性说明：本函数不修改 Solver / app.py 的任何现有行为，仅在需要评测时调用。
    - answer_correct 由确定性的 AnswerChecker 计算（不调用 LLM）。
    - 过程评估相关字段（process_correct / first_error_step / primary_error_type）
      预留给后续阶段，当前统一为 None。

    依赖（schemas / answer_checker）采用懒加载，避免影响基础 CLI 的启动开销。
    """
    from .schemas import SolutionStep, EvaluationResult
    from .evaluator.answer_checker import AnswerChecker

    parsed = parse_solution(solution_text)
    steps = [SolutionStep(step_id=s["index"], content=s["content"]) for s in parsed["steps"]]
    checker = AnswerChecker(tolerance=tolerance)
    correct = checker.check(gold_answer, parsed["final_answer"])
    return EvaluationResult(
        problem_id=problem_id,
        problem=problem,
        gold_answer=gold_answer,
        model_final_answer=parsed["final_answer"],
        answer_correct=correct,
        steps=steps,
        process_correct=None,
        first_error_step=None,
        primary_error_type=None,
    )
