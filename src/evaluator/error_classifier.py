"""错误类型分类（Error Classifier，Phase 2.4）。

设计原则（与需求一致）：
- 只针对 Error Locator 已明确定位的 first_error_step 做【根因分类】。
- 不对后续 INCORRECT 步骤重复分类（它们可能只是首错的连锁错误）。
- 仅当 localization_status == LOCATED 时才调用本分类器（由 pipeline 控制）；
  NO_ERROR / AMBIGUOUS 时不产生任何 Hy3 请求。
- error_type 必须来自固定 taxonomy（见 schemas._ERROR_TYPES），不允许模型自创标签。
- 低随机性：默认 temperature=0.0。
- 解析与容错：非法 JSON 允许最多一次格式修复重试；结构错误（非法 error_type /
  confidence 越界 / 缺字段）一律抛 ValueError，不静默接受。
- correct_answer_invalid_reasoning 由 pipeline 用代码计算，不在此处返回。
"""

import json
import os
import re

from ..hy3_client import Hy3Client
from ..schemas import ErrorClassification

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "prompts", "error_classifier.txt")

_ERROR_TYPES = {
    "E01_PROBLEM_MISREAD",
    "E02_CONDITION_OMISSION",
    "E03_CONCEPT_ERROR",
    "E04_FORMULA_MISUSE",
    "E05_INVALID_INFERENCE",
    "E06_CALCULATION_ERROR",
    "E07_LOGIC_GAP",
    "E08_CONTRADICTION",
    "E09_HALLUCINATION",
    "UNKNOWN",
}


def load_classifier_prompt(path: str = _PROMPT_PATH) -> str:
    """读取 Error Classifier 的 system prompt 模板。"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class ErrorClassifier:
    """首个错误步骤的根因分类器。"""

    def __init__(self, client=None, system_prompt: str | None = None,
                 temperature: float = 0.0, max_retries: int = 1):
        # 允许注入替身 client（测试用）；默认使用真实 Hy3Client（低温度）
        self.client = client if client is not None else Hy3Client()
        self.system_prompt = system_prompt if system_prompt is not None else load_classifier_prompt()
        self.temperature = temperature
        self.max_retries = max_retries

    # ---------- 对外主入口 ----------

    def classify(self, problem: str, gold_answer: str, steps,
                 first_error_step: int, judge_reason: str,
                 reference_solution: str | None = None) -> ErrorClassification:
        """对首个已确认错误步骤做根因分类，返回 ErrorClassification。

        Args:
            problem: 数学题。
            gold_answer: 标准答案（仅作参考）。
            steps: 全部解题步骤，元素可为 SolutionStep 或含 step_id/content 的字典。
            first_error_step: Error Locator 定位到的首个错误步骤 id。
            judge_reason: Process Judge 对该步骤给出的简短理由。
            reference_solution: 可选参考解答，作为辅助上下文。

        Returns:
            ErrorClassification 实例。

        Raises:
            ValueError: 解析或校验失败且重试后仍未通过；或 first_error_step 不在 steps 中。
        """
        step_list = [
            {
                "step_id": s.step_id if hasattr(s, "step_id") else s["step_id"],
                "content": s.content if hasattr(s, "content") else s["content"],
            }
            for s in steps
        ]
        error_step = next((s for s in step_list if s["step_id"] == first_error_step), None)
        if error_step is None:
            raise ValueError(f"first_error_step={first_error_step} 不在 steps 中。")
        prior_steps = [s for s in step_list if s["step_id"] < first_error_step]

        messages = self._build_messages(
            problem, gold_answer, error_step, prior_steps, judge_reason, reference_solution)

        last_err: Exception | None = None
        for attempt in range(1 + self.max_retries):
            try:
                if attempt > 0:
                    messages = self._append_repair(messages)
                raw = self.client.chat(messages, temperature=self.temperature)
                return self._parse_and_validate(raw)
            except (ValueError, json.JSONDecodeError) as e:
                last_err = e
                continue
        raise ValueError(
            f"Error Classifier 解析失败，重试 {self.max_retries} 次后仍不通过：{last_err}"
        )

    # ---------- 消息构造 ----------

    def _build_messages(self, problem, gold_answer, error_step, prior_steps,
                        judge_reason, reference_solution) -> list[dict]:
        prior_block = "\n".join(f"Step {s['step_id']}: {s['content']}" for s in prior_steps) or "(无前置步骤)"
        gold = (gold_answer or "N/A").strip()
        user = (
            f"Problem:\n{problem}\n\n"
            f"Gold answer (reference ONLY): {gold}\n\n"
            f"Prior steps (context only):\n{prior_block}\n\n"
            f"FIRST CONFIRMED ERROR STEP (classify ONLY this step's root cause):\n"
            f"Step {error_step['step_id']}: {error_step['content']}\n\n"
            f"Process Judge reason for this step: {judge_reason}\n"
        )
        if reference_solution:
            user += f"\nReference solution (optional context):\n{reference_solution}\n"
        user += "\nReturn ONLY the JSON object with error_type / reason / confidence."
        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user},
        ]

    # ---------- 解析与校验 ----------

    @staticmethod
    def _strip_fences(text: str) -> str:
        """去除可能的 ```json ... ``` / ``` ... ``` 代码围栏（防御性归一化）。"""
        t = (text or "").strip()
        m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else t

    def _parse_and_validate(self, raw: str) -> ErrorClassification:
        text = self._strip_fences(raw)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"非法 JSON：{e}") from e

        if not isinstance(data, dict):
            raise ValueError("顶层结构应为 JSON 对象")
        for key in ("error_type", "reason", "confidence"):
            if key not in data:
                raise ValueError(f"缺少字段 {key}")
        error_type = data["error_type"]
        if error_type not in _ERROR_TYPES:
            raise ValueError(f"非法 error_type：{error_type!r}（不在固定 taxonomy 中）")
        conf = data["confidence"]
        if not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
            raise ValueError(f"confidence 超出 [0,1]：{conf!r}")
        return ErrorClassification(
            error_type=error_type,
            reason=str(data["reason"]),
            confidence=float(conf),
        )

    # ---------- 内部辅助 ----------

    def _append_repair(self, messages: list[dict]) -> list[dict]:
        """重试时追加一条修正指令（要求仅输出合法 JSON 对象）。"""
        return messages + [{
            "role": "user",
            "content": (
                "Your previous output could not be parsed as valid JSON. "
                "Output ONLY a strict JSON object, no Markdown, no code fences, no extra text."
            ),
        }]
