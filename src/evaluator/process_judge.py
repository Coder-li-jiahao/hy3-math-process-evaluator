"""Process Judge（Phase 2.2）。

对 Solver 产生的显式 Step 1..N 逐步检查数学推理是否成立。
- 使用 LLM（Hy3）逐步判断，但【最终 process_correct 由代码聚合】，绝不由 LLM 直接决定。
- 逐步状态仅允许三选一：CORRECT / INCORRECT / UNCERTAIN，禁止模糊标签。
- 低随机性：Judge 默认 temperature=0.0，避免同一答案多次评测结果大幅波动。
- 解析与容错：LLM 输出必须解析为结构化 schema；非法 JSON / 步数不符 / 非法 status /
  confidence 越界 时，给出明确异常并最多重试一次（一次格式修复），不静默接受错误结构。
"""

import json
import os
import re

from ..hy3_client import Hy3Client
from ..schemas import StepJudgment

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "prompts", "process_judge.txt")

_ALLOWED = {"CORRECT", "INCORRECT", "UNCERTAIN"}


def load_judge_prompt(path: str = _PROMPT_PATH) -> str:
    """读取 Process Judge 的 system prompt 模板。"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def aggregate_process_correct(judgments) -> bool | None:
    """由逐步状态确定性聚合 process_correct（代码决定，不信任 LLM）。

    规则：
      - 任一步为 INCORRECT               → False
      - 无 INCORRECT 但存在 UNCERTAIN    → None
      - 全部为 CORRECT                   → True
    """
    has_uncertain = False
    for j in judgments:
        status = j.status if isinstance(j, StepJudgment) else j.get("status")
        if status == "INCORRECT":
            return False
        if status == "UNCERTAIN":
            has_uncertain = True
    return None if has_uncertain else True


class ProcessJudge:
    """逐步过程正确性评估器。"""

    def __init__(self, client=None, system_prompt: str | None = None,
                 temperature: float = 0.0, max_retries: int = 1):
        # 允许注入替身 client（测试用）；默认使用真实 Hy3Client（低温度）
        self.client = client if client is not None else Hy3Client()
        self.system_prompt = system_prompt if system_prompt is not None else load_judge_prompt()
        self.temperature = temperature
        self.max_retries = max_retries

    # ---------- 对外主入口 ----------

    def judge(self, problem: str, gold_answer: str, steps,
              reference_solution: str | None = None) -> list[StepJudgment]:
        """逐步评估解题步骤，返回与输入顺序一致的 StepJudgment 列表。

        Args:
            problem: 数学题。
            gold_answer: 标准答案（仅作参考，不用于直接判定步骤）。
            steps: 待评估步骤，元素可为 SolutionStep 或含 step_id/content 的字典。
            reference_solution: 可选参考解答，作为辅助上下文。

        Returns:
            与输入一一对应的 list[StepJudgment]。

        Raises:
            ValueError: 解析或校验失败且重试后仍未通过。
        """
        step_list = [
            {
                "step_id": s.step_id if hasattr(s, "step_id") else s["step_id"],
                "content": s.content if hasattr(s, "content") else s["content"],
            }
            for s in steps
        ]
        if not step_list:
            raise ValueError("steps 为空，无可评估步骤。")

        messages = self._build_messages(problem, gold_answer, step_list, reference_solution)
        last_err: Exception | None = None
        for attempt in range(1 + self.max_retries):
            try:
                if attempt > 0:
                    messages = self._append_repair(messages)
                raw = self.client.chat(messages, temperature=self.temperature)
                return self._parse_and_validate(raw, step_list)
            except (ValueError, json.JSONDecodeError) as e:
                last_err = e
                continue
        raise ValueError(
            f"Process Judge 解析失败，重试 {self.max_retries} 次后仍不通过：{last_err}"
        )

    # ---------- 消息构造 ----------

    def _build_messages(self, problem, gold_answer, step_list, reference_solution) -> list[dict]:
        steps_block = "\n".join(f"Step {s['step_id']}: {s['content']}" for s in step_list)
        gold = (gold_answer or "N/A").strip()
        user = (
            f"Problem:\n{problem}\n\n"
            f"Gold answer (reference ONLY, do NOT decide step correctness from it): {gold}\n\n"
            f"Model's solution steps to judge:\n{steps_block}"
        )
        if reference_solution:
            user += f"\n\nReference solution (optional context):\n{reference_solution}"
        user += "\n\nJudge each step above strictly and return ONLY the JSON array."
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

    def _parse_and_validate(self, raw: str, step_list: list[dict]) -> list[StepJudgment]:
        text = self._strip_fences(raw)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"非法 JSON：{e}") from e

        if not isinstance(data, list):
            raise ValueError("顶层结构应为 JSON 数组")
        expected_ids = [s["step_id"] for s in step_list]
        if len(data) != len(expected_ids):
            raise ValueError(f"step 数量不一致：期望 {len(expected_ids)}，实际 {len(data)}")

        judgments: list[StepJudgment] = []
        got_ids: list[int] = []
        for item in data:
            if not isinstance(item, dict):
                raise ValueError("每个元素应为对象")
            for key in ("step_id", "status", "reason", "confidence"):
                if key not in item:
                    raise ValueError(f"缺少字段 {key}")
            status = item["status"]
            if status not in _ALLOWED:
                raise ValueError(f"非法 status：{status!r}")
            conf = item["confidence"]
            if not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
                raise ValueError(f"confidence 超出 [0,1]：{conf!r}")
            sid = int(item["step_id"])
            judgments.append(StepJudgment(
                step_id=sid,
                status=status,
                reason=str(item["reason"]),
                confidence=float(conf),
            ))
            got_ids.append(sid)

        if sorted(got_ids) != sorted(expected_ids):
            raise ValueError(
                f"step_id 集合不匹配：期望 {sorted(expected_ids)}，实际 {sorted(got_ids)}"
            )
        return judgments

    # ---------- 内部辅助 ----------

    def _append_repair(self, messages: list[dict]) -> list[dict]:
        """重试时追加一条修正指令（要求仅输出合法 JSON）。"""
        return messages + [{
            "role": "user",
            "content": (
                "Your previous output could not be parsed as valid JSON. "
                "Output ONLY a strict JSON array, no Markdown, no code fences, no extra text."
            ),
        }]
