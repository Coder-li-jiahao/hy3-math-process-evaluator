"""评测编排层（Phase 2.1）。

将已有的 Solver（解题）与 Answer Checker（确定性答案校验）串联成一条
可运行的评测主链路：调用 Hy3 得到分步骤解答 → 解析 → 与标准答案做
确定性比对 → 产出统一的 EvaluationResult，并可选落盘为 JSON 报告。

设计边界：
- 本层【不调用 LLM 做判断】。answer_correct 仍由确定性的 AnswerChecker 给出。
- process_correct / first_error_step / primary_error_type 继续预留为 None，
  等待后续阶段（Process Judge / Error Locator / Error Classifier）填充。
- 支持注入替身 client（测试用），从而完全离线验证编排与落盘逻辑。
"""

import hashlib
import os
import re

from ..solver import Solver, build_evaluation_result

_DEFAULT_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "results")


def _slugify(text: str, max_len: int = 40) -> str:
    """将任意题目文本转为安全的文件名片段。"""
    s = re.sub(r"[^0-9A-Za-z]+", "_", (text or "").strip()).strip("_")
    return s[:max_len] or "problem"


def _resolve_problem_id(problem_id, problem: str) -> str:
    """题目标识：显式给定则用之；否则按题目内容哈希生成稳定 ID。"""
    if problem_id:
        return str(problem_id)
    digest = hashlib.sha1(problem.encode("utf-8")).hexdigest()[:8]
    return f"prob_{digest}"


def _run_judging(result, problem, gold_answer, reference_solution,
                 judge_client, classifier_client, classify_error):
    """公共的「过程评估」子链路（Phase 2.2–2.4），供 evaluate / evaluate_candidate 复用。

    依次执行：Process Judge → Error Locator（确定性）→ Error Classifier（仅 LOCATED）。
    返回填充了过程相关字段的新 EvaluationResult。
    """
    # 懒加载，避免未启用 Judge 时也强依赖 LLM 客户端
    from .process_judge import ProcessJudge, aggregate_process_correct
    from .error_locator import locate_error
    from .error_classifier import ErrorClassifier

    judge = ProcessJudge(client=judge_client)
    judgments = judge.judge(
        problem=problem,
        gold_answer=gold_answer,
        steps=result.steps,
        reference_solution=reference_solution,
    )
    process_correct = aggregate_process_correct(judgments)
    # Error Locator：完全确定性，不调用 LLM，仅消费 step_judgments
    loc = locate_error(judgments)

    update = {
        "step_judgments": judgments,
        "process_correct": process_correct,
        "first_error_step": loc.first_error_step,
        "localization_status": loc.status,
        "first_uncertain_step": loc.first_uncertain_step,
        "first_confirmed_incorrect_step": loc.first_confirmed_incorrect_step,
    }

    # 仅当明确定位到首个错误步骤时才调用 Error Classifier（NO_ERROR / AMBIGUOUS 不请求）
    if classify_error and loc.status == "LOCATED":
        judge_reason = next(
            (j.reason for j in judgments if j.step_id == loc.first_error_step), ""
        )
        classifier = ErrorClassifier(client=classifier_client)
        classification = classifier.classify(
            problem=problem,
            gold_answer=gold_answer,
            steps=result.steps,
            first_error_step=loc.first_error_step,
            judge_reason=judge_reason,
            reference_solution=reference_solution,
        )
        update["primary_error_type"] = classification.error_type

    return result.model_copy(update=update)


def evaluate(
    problem: str,
    gold_answer: str,
    *,
    problem_id=None,
    client=None,
    tolerance: float = 1e-6,
    save: bool = True,
    output_dir: str = _DEFAULT_OUTPUT_DIR,
    judge_process: bool = False,
    judge_client=None,
    classify_error: bool = False,
    classifier_client=None,
    reference_solution: str | None = None,
):
    """端到端评测一道数学题，返回统一的 EvaluationResult。

    会调用 Hy3 Solver 生成解答，再进入解析 → Answer Checker →（可选）过程评估。

    Args:
        problem: 数学题字符串。
        gold_answer: 标准答案字符串（交由 AnswerChecker 做确定性比较）。
        problem_id: 可选题目标识；缺省时按题目内容哈希生成稳定 ID。
        client: 可选注入的 Hy3 client（测试用）；默认走真实 Hy3Client。
        tolerance: 浮点比较容差，透传给 AnswerChecker。
        save: 是否将结果写入 output_dir 下的 JSON 文件。
        output_dir: 结果输出目录，默认 results/。
        judge_process: 是否调用 Process Judge 做逐步过程评估（默认 False，保持确定性）。
        judge_client: 可选注入的 Hy3 client（专供 Process Judge 使用，测试用）。
        classify_error: 是否在已定位首错时调用 Error Classifier（默认 False，保持确定性）。
        classifier_client: 可选注入的 Hy3 client（专供 Error Classifier 使用，测试用）。
        reference_solution: 可选参考解答，透传给 Judge / Classifier 作为辅助上下文。

    Returns:
        schemas.EvaluationResult 实例。
    """
    solver = Solver(client=client)
    solution_text = solver.solve(problem)

    result = build_evaluation_result(
        problem_id=_resolve_problem_id(problem_id, problem),
        problem=problem,
        gold_answer=gold_answer,
        solution_text=solution_text,
        tolerance=tolerance,
    )

    if judge_process:
        result = _run_judging(
            result, problem, gold_answer, reference_solution,
            judge_client, classifier_client, classify_error,
        )

    # 确定性计算：答案正确但过程错误（不调用 LLM）
    result = result.model_copy(update={
        "correct_answer_invalid_reasoning": bool(
            result.answer_correct and result.process_correct is False
        )
    })

    if save:
        _save_result(result, output_dir)
    return result


def evaluate_candidate(
    problem: str,
    gold_answer: str,
    candidate_solution: str,
    *,
    problem_id=None,
    reference_solution: str | None = None,
    classify_error: bool = True,
    judge_client=None,
    classifier_client=None,
    tolerance: float = 1e-6,
    save: bool = True,
    output_dir: str = _DEFAULT_OUTPUT_DIR,
):
    """评测一个【已给定的候选解答】，不调用 Solver。

    用于「评估器有效性验证」：评测对象是一段预先准备好的解答文本，
    而非让 Hy3 实时重新生成，从而保证评测可复现、可审计。

    执行链路（与 evaluate 一致，但跳过 Solver）：
        Step Parser → Answer Checker → Process Judge → Error Locator → Error Classifier

    Args:
        problem: 数学题字符串。
        gold_answer: 标准答案字符串。
        candidate_solution: 已给定的候选解答文本（含 Step 1..N 与 Final Answer）。
        problem_id: 可选题目标识；缺省时按题目内容哈希生成稳定 ID。
        reference_solution: 可选参考解答，透传给 Judge / Classifier。
        classify_error: 是否在已定位首错时调用 Error Classifier（默认 True）。
        judge_client: 可选注入的 Hy3 client（专供 Process Judge，测试用）。
        classifier_client: 可选注入的 Hy3 client（专供 Error Classifier，测试用）。
        tolerance: 浮点比较容差。
        save: 是否写入 output_dir 下的 JSON 文件。
        output_dir: 结果输出目录。

    Returns:
        schemas.EvaluationResult 实例。
    """
    # 直接解析传入的候选解答，绝不调用 Solver
    result = build_evaluation_result(
        problem_id=_resolve_problem_id(problem_id, problem),
        problem=problem,
        gold_answer=gold_answer,
        solution_text=candidate_solution,
        tolerance=tolerance,
    )

    result = _run_judging(
        result, problem, gold_answer, reference_solution,
        judge_client, classifier_client, classify_error,
    )

    # 确定性计算：答案正确但过程错误（不调用 LLM）
    result = result.model_copy(update={
        "correct_answer_invalid_reasoning": bool(
            result.answer_correct and result.process_correct is False
        )
    })

    if save:
        _save_result(result, output_dir)
    return result


def _save_result(result, output_dir: str) -> str:
    """将 EvaluationResult 写入 JSON 文件，返回文件路径。"""
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, f"{result.problem_id}.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write(result.to_json(indent=2, ensure_ascii=False))
    return path
