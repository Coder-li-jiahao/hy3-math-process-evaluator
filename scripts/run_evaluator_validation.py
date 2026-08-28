"""评估器有效性验证运行脚本（Phase 3.1）。

用途：用【人工标注 gold】的候选解答验证「评估器本身」的有效性，不调用 Solver。
每条 EvaluatorValidationItem 包含一段预先写好的 candidate_solution 与人工写入的
gold 标签（gold_process_correct / gold_first_error_step / gold_error_type /
gold_correct_answer_invalid_reasoning）；脚本将其送入 evaluate_candidate，
得到评测器的预测，并把「预测 + gold」成对落盘，供 calc_metrics.py 计算指标。

支持注入 fake judge/classifier client（测试用），默认走真实 Hy3Client。
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.evaluator.pipeline import evaluate_candidate
from src.evaluator.metrics import record_from_eval_result, compute_all_metrics

_DEFAULT_DATA = os.path.join(ROOT, "data", "benchmark", "evaluator_validation.jsonl")
_DEFAULT_OUT = os.path.join(ROOT, "results", "evaluator_validation_results.jsonl")


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def run_evaluator_validation(items, *, judge_client=None, classifier_client=None,
                             classify_error: bool = True, tolerance: float = 1e-6,
                             output_path: str = _DEFAULT_OUT) -> list[dict]:
    """对每条验证集 item 运行 evaluate_candidate，返回 [(eval_dict, gold_dict), ...]。

    注：返回内容为可被 calc_metrics 消费的 record 对，同时写入 output_path。
    """
    records = []
    for item in items:
        res = evaluate_candidate(
            problem=item["problem"],
            gold_answer=item["gold_answer"],
            candidate_solution=item["candidate_solution"],
            problem_id=item["id"],
            reference_solution=item.get("reference_solution"),
            classify_error=classify_error,
            judge_client=judge_client,
            classifier_client=classifier_client,
            tolerance=tolerance,
            save=False,
        )
        gold = {
            "gold_process_correct": item["gold_process_correct"],
            "gold_first_error_step": item.get("gold_first_error_step"),
            "gold_error_type": item.get("gold_error_type"),
            "gold_correct_answer_invalid_reasoning": item["gold_correct_answer_invalid_reasoning"],
        }
        # 分组维度（供 calc_metrics 分组统计消费）：难度 / 来源 / 扰动类型 / gold 错误类型
        meta = {
            "difficulty": item.get("difficulty"),
            "source": item.get("source"),
            "perturbation_type": item.get("perturbation_type"),
            "error_type": item.get("gold_error_type"),
        }
        records.append({"eval": res.model_dump(), "gold": gold, "meta": meta})

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records


if __name__ == "__main__":
    items = load_jsonl(_DEFAULT_DATA)
    records = run_evaluator_validation(items)
    print(f"[validation] processed {len(records)} items -> {_DEFAULT_OUT}")
    recs = [record_from_eval_result(r["eval"], r["gold"]) for r in records]
    metrics = compute_all_metrics(recs)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
