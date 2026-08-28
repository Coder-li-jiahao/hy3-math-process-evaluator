"""统一评测结果数据结构（Phase 2）。

使用 Pydantic 定义，便于后续序列化为 JSON / 入库。
字段与解题解析结果对齐，并为过程评估阶段预留可空字段。
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class SolutionStep(BaseModel):
    """解题过程中的单个步骤。"""

    step_id: int
    content: str


class StepJudgment(BaseModel):
    """Process Judge 对单个步骤的结构化判定（Phase 2.2）。

    状态仅允许三选一，禁止模糊标签：
      - CORRECT：该步骤推理成立
      - INCORRECT：该步骤推理不成立
      - UNCERTAIN：信息不足以判断
    confidence 限定在 [0, 1]。
    """

    step_id: int
    status: Literal["CORRECT", "INCORRECT", "UNCERTAIN"]
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)


class ErrorLocalizationResult(BaseModel):
    """错误步骤定位结果（Phase 2.3，确定性）。

    完全基于 Process Judge 已产出的 step_judgments，不调用 LLM。

    status 三态：
      - NO_ERROR：所有步骤均为 CORRECT
      - LOCATED：首个非 CORRECT 步骤即为 INCORRECT（其前无 UNCERTAIN），可确定定位
      - AMBIGUOUS：首个 INCORRECT 之前出现过 UNCERTAIN（真实首错可能在 UNCERTAIN 步），无法武断定位
    """

    status: Literal["NO_ERROR", "LOCATED", "AMBIGUOUS"]
    first_error_step: Optional[int] = None
    first_uncertain_step: Optional[int] = None
    first_confirmed_incorrect_step: Optional[int] = None


_ERROR_TYPES = [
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
]


class ErrorClassification(BaseModel):
    """首个错误步骤的根因分类（Phase 2.4，由 LLM 给出但受固定 taxonomy 约束）。

    error_type 必须来自固定枚举，不允许模型自行创造标签；
    reason 为简短判定依据；confidence 限定在 [0, 1]。
    """

    error_type: Literal[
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
    ]
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)


class EvaluationResult(BaseModel):
    """一次完整评测的结构化结果。

    - answer_correct：由确定性的 AnswerChecker 得出（Phase 2）。
    - step_judgments / process_correct：由 Process Judge 得出（Phase 2.2）。
    - localization_status / first_error_step 等：由 Error Locator 得出（Phase 2.3），确定性。
    - primary_error_type：由 Error Classifier 得出（Phase 2.4），仅 LOCATED 时填写。
    - correct_answer_invalid_reasoning：由代码确定性计算
      （answer_correct is True and process_correct is False），不调用 LLM。
    process_correct 由代码按逐步状态聚合，绝不由 LLM 直接给出。
    """

    problem_id: str
    problem: str
    gold_answer: str
    model_final_answer: str
    answer_correct: bool
    steps: List[SolutionStep]
    step_judgments: Optional[List[StepJudgment]] = None
    process_correct: Optional[bool] = None
    first_error_step: Optional[int] = None
    localization_status: Optional[Literal["NO_ERROR", "LOCATED", "AMBIGUOUS"]] = None
    first_uncertain_step: Optional[int] = None
    first_confirmed_incorrect_step: Optional[int] = None
    primary_error_type: Optional[str] = None
    correct_answer_invalid_reasoning: bool = False

    def to_json(self, **kwargs) -> str:
        """导出为 JSON 字符串。"""
        return self.model_dump_json(**kwargs)
