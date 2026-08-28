"""模型评测运行脚本（Phase 3.1）。

用途：真正调用 Hy3 Solver 生成解答，再走完整评估链路（Answer Checker →
Process Judge → Error Locator → Error Classifier），评估【模型本身】的表现。
每条 ModelBenchmarkItem 只有 problem / gold_answer 等人写字段，无 gold 过程标签，
因此本脚本产出的结果不用于「评估器有效性」指标（gold 相关指标为 None），
而用于观察模型在真实生成下的答案准确率与过程错误分布。

支持注入 fake solver/judge/classifier client（测试用），默认走真实 Hy3Client。
需要真实 HY3_API_KEY 才能在线运行。
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.evaluator.pipeline import evaluate
from src.evaluator.metrics import record_from_eval_result, compute_all_metrics

_DEFAULT_DATA = os.path.join(ROOT, "data", "benchmark", "model_benchmark.jsonl")
_DEFAULT_OUT = os.path.join(ROOT, "results", "model_benchmark_results.jsonl")


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def run_model_benchmark(items, *, solver_client=None, judge_client=None,
                        classifier_client=None, classify_error: bool = True,
                        tolerance: float = 1e-6, output_path: str = _DEFAULT_OUT) -> list[dict]:
    """对每条模型评测集 item 运行 evaluate（含 Solver 生成），返回 [(eval_dict, gold_or_None), ...]。"""
    records = []
    for item in items:
        res = evaluate(
            item["problem"],
            item["gold_answer"],
            problem_id=item["id"],
            client=solver_client,
            reference_solution=item.get("reference_solution"),
            judge_process=True,
            classify_error=classify_error,
            judge_client=judge_client,
            classifier_client=classifier_client,
            tolerance=tolerance,
            save=True,
        )
        # 模型评测集无 gold 过程标签，gold 仅含答案层面的信息
        gold = {
            "gold_process_correct": None,
            "gold_first_error_step": None,
            "gold_error_type": None,
            "gold_correct_answer_invalid_reasoning": None,
        }
        # 分组维度（供 calc_metrics 分组统计消费）：模型评测集只有 difficulty / source
        # 两个维度；perturbation_type / error_type 无 gold，缺失时归入 UNKNOWN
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
    records = run_model_benchmark(items)
    print(f"[model] processed {len(records)} items -> {_DEFAULT_OUT}")
    recs = [record_from_eval_result(r["eval"], r["gold"]) for r in records]
    metrics = compute_all_metrics(recs)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
