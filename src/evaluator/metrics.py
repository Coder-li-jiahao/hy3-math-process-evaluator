"""Benchmark 量化指标（Phase 3.1）。

所有指标均基于「预测值（评测器输出）」与「gold 标签（人工标注的 oracle）」
逐题对比计算。每个 record 是一个字典，至少包含以下键：

预测字段（来自 EvaluationResult）：
  - answer_correct: bool
  - process_correct: Optional[bool]            # True / False / None(ambiguous)
  - localization_status: Optional[str]         # "NO_ERROR" / "LOCATED" / "AMBIGUOUS"
  - first_error_step: Optional[int]
  - primary_error_type: Optional[str]
  - correct_answer_invalid_reasoning: bool

gold 字段（来自 EvaluatorValidationItem，可选）：
  - gold_process_correct: Optional[bool]
  - gold_first_error_step: Optional[int]
  - gold_error_type: Optional[str]
  - gold_correct_answer_invalid_reasoning: Optional[bool]

设计要点（与需求一致）：
- 首错定位 / 错误分类均拆为「strict accuracy / coverage / on-located(or on-classified)」
  三个指标，严格区分「覆盖率」与「准确率」：
    * *_strict：正式报告主指标，分母 = 所有具有 gold 标签的样本；
      AMBIGUOUS（预测 first_error_step / primary_error_type 为 None）一律计为错误，
      绝不被移出分母。
    * *_coverage：分母 = 所有具有 gold 标签的样本，分子 = 预测为 LOCATED 的比例，
      衡量评估器「敢定位/敢分类」的把握度。
    * *_on_located(/_on_classified)：仅在预测为 LOCATED 的子集上算准确率，
      作为辅助精度估计，不能取代 strict（AMBIGUOUS 被排除在分母外，会系统性高估）。
- clean 样本（gold_process_correct == True）：
  - 若预测 process_correct == False → 计为 false positive；
  - 若预测 process_correct is None（uncertain/ambiguous）→ 单独计入 clean_uncertain_rate，
    不与 false positive 混淆。
- 分组统计（Task 4）：record 可携带 difficulty / source / perturbation_type / error_type
  四个维度，compute_group_stats 按维度聚合全部指标（缺失维度归入 UNKNOWN）。
"""

from typing import Optional


def _safe_div(num: int, den: int) -> Optional[float]:
    """分母为 0 时返回 None（而非抛错），表示该指标在当前数据上无定义。"""
    return (num / den) if den else None


def _as_record(result, gold: Optional[dict] = None, groups: Optional[dict] = None) -> dict:
    """将 EvaluationResult 或字典 + gold 统一为指标计算所需的 record 字典。

    groups: 可选的分组维度字典（difficulty / source / perturbation_type / error_type），
            用于下游的分组统计；缺省不影响任何指标计算。
    """
    if isinstance(result, dict):
        rec = {
            "answer_correct": result["answer_correct"],
            "process_correct": result["process_correct"],
            "localization_status": result["localization_status"],
            "first_error_step": result["first_error_step"],
            "primary_error_type": result["primary_error_type"],
            "correct_answer_invalid_reasoning": result["correct_answer_invalid_reasoning"],
        }
    else:
        rec = {
            "answer_correct": result.answer_correct,
            "process_correct": result.process_correct,
            "localization_status": result.localization_status,
            "first_error_step": result.first_error_step,
            "primary_error_type": result.primary_error_type,
            "correct_answer_invalid_reasoning": result.correct_answer_invalid_reasoning,
        }
    if gold:
        rec["gold_process_correct"] = gold.get("gold_process_correct")
        rec["gold_first_error_step"] = gold.get("gold_first_error_step")
        rec["gold_error_type"] = gold.get("gold_error_type")
        rec["gold_correct_answer_invalid_reasoning"] = gold.get("gold_correct_answer_invalid_reasoning")
    if groups:
        rec["difficulty"] = groups.get("difficulty")
        rec["source"] = groups.get("source")
        rec["perturbation_type"] = groups.get("perturbation_type")
        rec["error_type"] = groups.get("error_type")
    return rec


def record_from_eval_result(result, gold: Optional[dict] = None, groups: Optional[dict] = None) -> dict:
    """供脚本调用的公开适配函数。

    groups: 可选的分组维度字典（difficulty / source / perturbation_type / error_type），
            用于下游的分组统计；缺省不影响指标计算。
    """
    return _as_record(result, gold, groups)


# ---------- 八项核心指标 ----------

def final_answer_accuracy(records: list[dict]) -> Optional[float]:
    """最终答案准确率 = 答案正确的题数 / 总题数。"""
    n = len(records)
    c = sum(1 for r in records if r["answer_correct"] is True)
    return _safe_div(c, n)


def process_correct_rate(records: list[dict]) -> Optional[float]:
    """过程正确率 = 预测 process_correct 为 True 的题数 / 总题数。"""
    n = len(records)
    c = sum(1 for r in records if r["process_correct"] is True)
    return _safe_div(c, n)


def process_error_detection_rate(records: list[dict]) -> Optional[float]:
    """过程错误检出率（召回）= 在 gold 标为过程错误的题中，被评测器判为过程错误（process_correct=False）的比例。

    分母：gold_process_correct is False 的题。
    分子：其中预测 process_correct is False 的题。
    """
    gold_err = [r for r in records if r.get("gold_process_correct") is False]
    den = len(gold_err)
    c = sum(1 for r in gold_err if r["process_correct"] is False)
    return _safe_div(c, den)


def first_error_localization_accuracy(records: list[dict]) -> Optional[float]:
    """首个错误步骤定位准确率（严格 exact match）。

    分母：gold 明确给出首错步（gold_first_error_step is not None）的题。
    分子：预测 first_error_step == gold_first_error_step 的题。
    预测为 AMBIGUOUS（first_error_step 为 None）不会算作正确，且因不在分母内也不计入误判。
    """
    gold_def = [r for r in records if r.get("gold_first_error_step") is not None]
    den = len(gold_def)
    c = sum(1 for r in gold_def if r["first_error_step"] == r["gold_first_error_step"])
    return _safe_div(c, den)


def error_classification_accuracy(records: list[dict]) -> Optional[float]:
    """错误类型分类准确率 = 在 gold 明确给出错误类型的题中，预测 primary_error_type 与 gold 一致的比例。

    分母：gold_error_type is not None 的题。
    分子：其中预测 primary_error_type == gold_error_type 的题。
    """
    gold_def = [r for r in records if r.get("gold_error_type") is not None]
    den = len(gold_def)
    c = sum(1 for r in gold_def if r["primary_error_type"] == r["gold_error_type"])
    return _safe_div(c, den)


def clean_false_positive_rate(records: list[dict]) -> Optional[float]:
    """clean 样本误报率 = 在 gold 标为过程正确（gold_process_correct is True）的题中，
    被评测器误判为过程错误（process_correct is False）的比例。

    注意：预测为 None（uncertain/ambiguous）的样本不计入误报，见 clean_uncertain_rate。
    """
    clean = [r for r in records if r.get("gold_process_correct") is True]
    den = len(clean)
    c = sum(1 for r in clean if r["process_correct"] is False)
    return _safe_div(c, den)


def ambiguous_rate(records: list[dict]) -> Optional[float]:
    """模糊率 = 预测 localization_status == "AMBIGUOUS" 的题数 / 总题数。

    AMBIGUOUS 单独统计，不自动算作正确定位或误报。
    """
    n = len(records)
    c = sum(1 for r in records if r["localization_status"] == "AMBIGUOUS")
    return _safe_div(c, n)


def correct_answer_invalid_reasoning_detection_rate(records: list[dict]) -> Optional[float]:
    """「答案正确但过程无效」检出率 = 在 gold 标为 correct_answer_invalid_reasoning 的题中，
    预测 correct_answer_invalid_reasoning 为 True 的比例。

    分母：gold_correct_answer_invalid_reasoning is True 的题。
    分子：其中预测 correct_answer_invalid_reasoning is True 的题。
    """
    gold_cair = [r for r in records if r.get("gold_correct_answer_invalid_reasoning") is True]
    den = len(gold_cair)
    c = sum(1 for r in gold_cair if r["correct_answer_invalid_reasoning"] is True)
    return _safe_div(c, den)


# ---------- 辅助指标（不混入误报率） ----------

def clean_uncertain_rate(records: list[dict]) -> Optional[float]:
    """clean 样本不确定率 = 在 gold 标为过程正确的题中，预测 process_correct is None 的比例。

    与 clean_false_positive_rate 分开统计，避免把「不确定」误当作「误报」。
    """
    clean = [r for r in records if r.get("gold_process_correct") is True]
    den = len(clean)
    c = sum(1 for r in clean if r["process_correct"] is None)
    return _safe_div(c, den)


# ---------- 首错定位：strict / coverage / on_located 三元组 ----------

def first_error_localization_accuracy_strict(records: list[dict]) -> Optional[float]:
    """首错定位准确率（严格，正式报告主指标）。

    分母：所有 gold 给出明确首错步（gold_first_error_step is not None）的样本。
    分子：预测 first_error_step == gold_first_error_step 的样本。

    若预测为 AMBIGUOUS（first_error_step 为 None），其 first_error_step 不等于 gold
    整数位置，自然计为「未正确定位」，且【从不被移出分母】——这正是与 coverage 的区别。
    """
    gold_def = [r for r in records if r.get("gold_first_error_step") is not None]
    den = len(gold_def)
    c = sum(1 for r in gold_def if r["first_error_step"] == r["gold_first_error_step"])
    return _safe_div(c, den)


def localization_coverage(records: list[dict]) -> Optional[float]:
    """定位覆盖率 = 在所有具有 gold 首错位置的样本中，预测为 LOCATED 的比例。

    衡量「评估器有多少把握能给出确定性的定位」，与 accuracy 正交。
    分母：gold_first_error_step is not None。
    分子：localization_status == "LOCATED"。
    """
    gold_def = [r for r in records if r.get("gold_first_error_step") is not None]
    den = len(gold_def)
    c = sum(1 for r in gold_def if r.get("localization_status") == "LOCATED")
    return _safe_div(c, den)


def first_error_localization_accuracy_on_located(records: list[dict]) -> Optional[float]:
    """首错定位准确率（仅 LOCATED 子集）= 在「gold 有首错 且 预测为 LOCATED」的样本中，
    pred.first_error_step == gold 的比例。

    辅助指标，不能取代 strict accuracy：AMBIGUOUS 预测会被排除在分母外，因此该指标会
    系统性高估真实定位能力。
    分母：gold_first_error_step is not None 且 localization_status == "LOCATED"。
    分子：其中 pred.first_error_step == gold_first_error_step。
    """
    sub = [r for r in records
           if r.get("gold_first_error_step") is not None
           and r.get("localization_status") == "LOCATED"]
    den = len(sub)
    c = sum(1 for r in sub if r["first_error_step"] == r["gold_first_error_step"])
    return _safe_div(c, den)


# ---------- 错误分类：strict / coverage / on_classified 三元组 ----------

def error_classification_accuracy_strict(records: list[dict]) -> Optional[float]:
    """错误类型分类准确率（严格，正式报告主指标）。

    分母：所有具有 gold_error_type（明确错误类型）的样本。
    分子：预测 primary_error_type == gold_error_type 的样本。

    若因 AMBIGUOUS / 未定位等原因没有输出分类（primary_error_type 为 None），
    【不得从分母删除】，应计为「未正确分类」。
    """
    gold_def = [r for r in records if r.get("gold_error_type") is not None]
    den = len(gold_def)
    c = sum(1 for r in gold_def if r["primary_error_type"] == r["gold_error_type"])
    return _safe_div(c, den)


def classification_coverage(records: list[dict]) -> Optional[float]:
    """分类覆盖率 = 在所有具有 gold 错误类型的样本中，评估器实际产出分类（LOCATED）的比例。

    分母：gold_error_type is not None。
    分子：localization_status == "LOCATED"（仅有 LOCATED 才会调用 Classifier 产出 primary_error_type）。
    """
    gold_def = [r for r in records if r.get("gold_error_type") is not None]
    den = len(gold_def)
    c = sum(1 for r in gold_def if r.get("localization_status") == "LOCATED")
    return _safe_div(c, den)


def error_classification_accuracy_on_classified(records: list[dict]) -> Optional[float]:
    """错误类型分类准确率（仅 LOCATED 子集）= 在「gold 有错误类型 且 预测为 LOCATED」的样本中，
    pred.primary_error_type == gold_error_type 的比例。

    辅助指标，不能取代 strict accuracy：AMBIGUOUS 预测被排除在分母外，会系统性高估真实分类能力。
    """
    sub = [r for r in records
           if r.get("gold_error_type") is not None
           and r.get("localization_status") == "LOCATED"]
    den = len(sub)
    c = sum(1 for r in sub if r["primary_error_type"] == r["gold_error_type"])
    return _safe_div(c, den)


# ---------- 分组统计（Task 4） ----------

GROUP_FIELDS = ["difficulty", "error_type", "perturbation_type", "source"]


def compute_group_stats(records: list[dict], by: str) -> dict:
    """按某一维度（difficulty / error_type / perturbation_type / source）分组，
    对每组独立计算全部指标，返回 {group_value: metrics_dict}。

    缺失该维度（None）的样本归入 "UNKNOWN" 组，便于在模型评测集（无 gold 标签）等场景使用。
    若 by 不是受支持维度，抛出 ValueError。
    """
    if by not in GROUP_FIELDS:
        raise ValueError(f"by 必须是 {GROUP_FIELDS} 之一，收到 {by!r}")
    buckets: dict[str, list] = {}
    for r in records:
        key = r.get(by)
        key = key if key is not None else "UNKNOWN"
        buckets.setdefault(key, []).append(r)
    return {k: compute_all_metrics(v) for k, v in sorted(buckets.items())}


def compute_all_metrics(records: list[dict]) -> dict:
    """计算全部指标，返回字典（None 表示该指标在当前数据上无分母）。

    首错定位与错误分类均以 *_strict 作为正式报告主指标；旧名
    first_error_localization_accuracy / error_classification_accuracy 保留为严格值的向后兼容别名。
    """
    return {
        "final_answer_accuracy": final_answer_accuracy(records),
        "process_correct_rate": process_correct_rate(records),
        "process_error_detection_rate": process_error_detection_rate(records),
        # 首错定位：strict 为正式主指标；旧名保留向后兼容，数值等价
        "first_error_localization_accuracy_strict": first_error_localization_accuracy_strict(records),
        "first_error_localization_accuracy": first_error_localization_accuracy_strict(records),
        "localization_coverage": localization_coverage(records),
        "first_error_localization_accuracy_on_located": first_error_localization_accuracy_on_located(records),
        # 错误分类：strict 为正式主指标；旧名保留向后兼容，数值等价
        "error_classification_accuracy_strict": error_classification_accuracy_strict(records),
        "error_classification_accuracy": error_classification_accuracy_strict(records),
        "classification_coverage": classification_coverage(records),
        "error_classification_accuracy_on_classified": error_classification_accuracy_on_classified(records),
        # 其余保持指标
        "clean_false_positive_rate": clean_false_positive_rate(records),
        "ambiguous_rate": ambiguous_rate(records),
        "correct_answer_invalid_reasoning_detection_rate": correct_answer_invalid_reasoning_detection_rate(records),
        # 辅助指标
        "clean_uncertain_rate": clean_uncertain_rate(records),
        "n_items": len(records),
    }
