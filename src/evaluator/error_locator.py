"""错误步骤定位（Phase 2.3，确定性）。

设计原则：
- **不调用 LLM**。完全基于 Process Judge 已产出的 step_judgments 进行确定性定位，
  以避免额外 API 成本，也避免 Judge 与 Locator 判断冲突。
- 按 step_id 顺序扫描逐步状态（CORRECT / INCORRECT / UNCERTAIN），规则见 locate_error()。

定位三态：
  - NO_ERROR：所有步骤均为 CORRECT
  - LOCATED：首个非 CORRECT 即为 INCORRECT（其前无 UNCERTAIN），可确定定位到该步
  - AMBIGUOUS：首个 INCORRECT 之前出现过 UNCERTAIN，真实首错可能在 UNCERTAIN 步，
              因此不武断定位到首个 INCORRECT（first_error_step 留空）
"""

from ..schemas import ErrorLocalizationResult

_ALLOWED = {"CORRECT", "INCORRECT", "UNCERTAIN"}


def _normalize(judgments):
    """将 StepJudgment 或字典统一为 (step_id, status) 列表，并按 step_id 升序。"""
    norm = []
    for j in judgments:
        if isinstance(j, dict):
            sid = int(j["step_id"])
            status = j["status"]
        else:
            sid = int(j.step_id)
            status = j.status
        if status not in _ALLOWED:
            raise ValueError(f"非法 status：{status!r}")
        norm.append((sid, status))
    norm.sort(key=lambda x: x[0])
    return norm


def locate_error(judgments) -> ErrorLocalizationResult:
    """根据逐步判定结果确定性定位首个错误步骤。

    Args:
        judgments: StepJudgment 列表（或含 step_id/status 的字典列表）。

    Returns:
        ErrorLocalizationResult，status 为 NO_ERROR / LOCATED / AMBIGUOUS 之一。

    规则：
        - 全部 CORRECT                              → NO_ERROR, first_error_step=None
        - 首个非 CORRECT 直接为 INCORRECT           → LOCATED, first_error_step=该步
        - 首个 INCORRECT 之前出现过 UNCERTAIN      → AMBIGUOUS, first_error_step=None
        - 无 INCORRECT 但存在 UNCERTAIN             → AMBIGUOUS, first_error_step=None
    """
    if not judgments:
        raise ValueError("step_judgments 为空，无法定位。")

    norm = _normalize(judgments)

    first_uncertain: int | None = None
    first_incorrect: int | None = None
    for sid, status in norm:
        if first_uncertain is None and status == "UNCERTAIN":
            first_uncertain = sid
        if first_incorrect is None and status == "INCORRECT":
            first_incorrect = sid

    # 无 INCORRECT
    if first_incorrect is None:
        if first_uncertain is None:
            # 全部 CORRECT
            return ErrorLocalizationResult(
                status="NO_ERROR",
                first_error_step=None,
                first_uncertain_step=None,
                first_confirmed_incorrect_step=None,
            )
        # 有 UNCERTAIN 但无 INCORRECT：无法排除错误
        return ErrorLocalizationResult(
            status="AMBIGUOUS",
            first_error_step=None,
            first_uncertain_step=first_uncertain,
            first_confirmed_incorrect_step=None,
        )

    # 存在 INCORRECT
    if first_uncertain is not None and first_uncertain < first_incorrect:
        # 首个 INCORRECT 之前出现过 UNCERTAIN：真实首错可能在 UNCERTAIN 步
        return ErrorLocalizationResult(
            status="AMBIGUOUS",
            first_error_step=None,
            first_uncertain_step=first_uncertain,
            first_confirmed_incorrect_step=first_incorrect,
        )

    # 首个非 CORRECT 直接为 INCORRECT
    return ErrorLocalizationResult(
        status="LOCATED",
        first_error_step=first_incorrect,
        first_uncertain_step=None,
        first_confirmed_incorrect_step=first_incorrect,
    )
