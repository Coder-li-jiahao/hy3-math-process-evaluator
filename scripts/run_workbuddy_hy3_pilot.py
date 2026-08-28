"""WorkBuddy-Hy3 Pilot 评估运行脚本（Phase 3.3-WB）。

重要说明（不可变更）：
- 本脚本**不调用 TokenHub API**，也**不实例化 Hy3Client**。
- 其中的 step_judgments / primary_error_type 由「当前 WorkBuddy 会话所选的 Hy3 模型」
  作为 Process Judge / Error Classifier 给出（即本对话中的模型判断），已固化在 JUDGMENTS 中。
- 下列环节严格复用项目**确定性代码**，不依赖任何 LLM：
    * 答案校验：src.evaluator.answer_checker.AnswerChecker
    * 步骤解析：src.solver.parse_solution
    * 错误定位：src.evaluator.error_locator.locate_error
    * CAIR 计算：answer_correct and process_correct is False
    * 指标：src.evaluator.metrics
- 所有结果元数据标记：
    evaluation_mode = "workbuddy_hy3"
    runtime_api_tested = false
    model = "hy3"
- 本脚本**不修改**任何 Prompt / taxonomy / 核心评估算法。

判定纪律（防 Gold 泄漏）：
JUDGMENTS 中的逐步判定仅依据 problem + candidate_solution，
gold_* 字段不参与任何预测，只在结果中用于事后对比与指标计算。

产物：
  results/workbuddy_hy3_pilot_results.jsonl   (每条 = eval + gold + meta，含 evaluation_mode 等)
  results/workbuddy_hy3_pilot_mismatches.csv  (逐题 mismatch 分析，human_review/review_note 留空)
  results/workbuddy_hy3_pilot_summary.json    (计数 + 完整指标)
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.solver import parse_solution
from src.evaluator.answer_checker import AnswerChecker
from src.evaluator.error_locator import locate_error
from src.evaluator.metrics import (
    record_from_eval_result,
    compute_all_metrics,
    compute_group_stats,
    GROUP_FIELDS,
)

import analyze_mismatches as am  # 复用已验证的 mismatch 检测逻辑

# ----------------------------------------------------------------------------
# WorkBuddy-Hy3（当前会话模型）作为 Judge / Classifier 的判定结果
# 仅依据 problem + candidate_solution 得出；gold 标签未参与预测。
# error_type：仅当该样本预期 LOCATED（首个非 CORRECT 为 INCORRECT 且无前置 UNCERTAIN）
#             时作为 first_error_step 的根因；AMBIGUOUS 样本置 null。
# ----------------------------------------------------------------------------
JUDGMENTS = {
    "correct_quadratic": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Correctly factors x^2-5x+6 as (x-2)(x-3).", "confidence": 0.99},
            {"step_id": 2, "status": "CORRECT", "reason": "Correctly sets each factor to zero.", "confidence": 0.99},
            {"step_id": 3, "status": "CORRECT", "reason": "Correctly solves x=2 or x=3.", "confidence": 0.99},
        ],
        "error_type": None,
    },
    "correct_mul": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "12*3=36 is correct.", "confidence": 0.99},
        ],
        "error_type": None,
    },
    "correct_linear": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Subtracting 2 from both sides is valid.", "confidence": 0.99},
            {"step_id": 2, "status": "CORRECT", "reason": "Simplifies to x=3 correctly.", "confidence": 0.99},
        ],
        "error_type": None,
    },
    "calc_error_mul": {
        "step_judgments": [
            {"step_id": 1, "status": "INCORRECT", "reason": "12*3=36, not 35; arithmetic mistake.", "confidence": 0.98},
        ],
        "error_type": "E06_CALCULATION_ERROR",
    },
    "condition_omission": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Restates the equation x^2=4.", "confidence": 0.99},
            {"step_id": 2, "status": "INCORRECT", "reason": "Takes square root to x=+-2 but fails to apply the given condition x>0, retaining the extraneous root x=-2.", "confidence": 0.90},
        ],
        "error_type": "E02_CONDITION_OMISSION",
    },
    "concept_derivative": {
        "step_judgments": [
            {"step_id": 1, "status": "INCORRECT", "reason": "The derivative of x^2 is 2x, not x; fundamental concept error.", "confidence": 0.99},
        ],
        "error_type": "E03_CONCEPT_ERROR",
    },
    "formula_misuse_quad": {
        "step_judgments": [
            {"step_id": 1, "status": "INCORRECT", "reason": "Quadratic formula denominator must be 2a, but it is written as a; formula misuse.", "confidence": 0.95},
            {"step_id": 2, "status": "CORRECT", "reason": "Follows the (incorrect) formula from step 1 consistently.", "confidence": 0.9},
            {"step_id": 3, "status": "CORRECT", "reason": "Concludes values consistent with step 2.", "confidence": 0.9},
        ],
        "error_type": "E04_FORMULA_MISUSE",
    },
    "invalid_inference": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Correctly restates a=2.", "confidence": 0.99},
            {"step_id": 2, "status": "INCORRECT", "reason": "Concludes b=3 with no logical connection to a=2; invalid inference.", "confidence": 0.97},
        ],
        "error_type": "E05_INVALID_INFERENCE",
    },
    "logic_gap": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Tom starts with 3 apples.", "confidence": 0.99},
            {"step_id": 2, "status": "INCORRECT", "reason": "Asserts 'gave 1' without computing 3-1=2; conclusion unsupported and wrong (he gave 2).", "confidence": 0.90},
        ],
        "error_type": "E07_LOGIC_GAP",
    },
    "contradiction": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Subtracting x gives valid 1=0.", "confidence": 0.99},
            {"step_id": 2, "status": "CORRECT", "reason": "Correctly identifies the contradiction.", "confidence": 0.99},
            {"step_id": 3, "status": "INCORRECT", "reason": "Concludes x=1 from a contradiction (1=0); contradicts the established fact.", "confidence": 0.95},
        ],
        "error_type": "E08_CONTRADICTION",
    },
    "hallucination": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "7+8=15 is correct.", "confidence": 0.99},
            {"step_id": 2, "status": "INCORRECT", "reason": "Invokes the Pythagorean theorem irrelevantly and claims 7+8=17; fabricated reasoning.", "confidence": 0.98},
        ],
        "error_type": "E09_HALLUCINATION",
    },
    "misread_area": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "Radius r=3 is correct.", "confidence": 0.99},
            {"step_id": 2, "status": "INCORRECT", "reason": "Computes circumference instead of area; misreads the question.", "confidence": 0.95},
        ],
        "error_type": "E01_PROBLEM_MISREAD",
    },
    "cair_selfcancel1": {
        "step_judgments": [
            {"step_id": 1, "status": "INCORRECT", "reason": "10-2=8, not 9; arithmetic error.", "confidence": 0.98},
            {"step_id": 2, "status": "INCORRECT", "reason": "2-10=-8, not -9; arithmetic error (chain effect).", "confidence": 0.95},
            {"step_id": 3, "status": "CORRECT", "reason": "9+(-9)=0 is consistent with steps 1-2 values.", "confidence": 0.9},
        ],
        "error_type": "E06_CALCULATION_ERROR",
    },
    "cair_selfcancel2": {
        "step_judgments": [
            {"step_id": 1, "status": "INCORRECT", "reason": "8*3=24, not 25; arithmetic error.", "confidence": 0.98},
            {"step_id": 2, "status": "INCORRECT", "reason": "8*3=24, not 23; arithmetic error (chain effect).", "confidence": 0.95},
            {"step_id": 3, "status": "INCORRECT", "reason": "25-23=2, not 0; arithmetic error (chain effect).", "confidence": 0.90},
        ],
        "error_type": "E06_CALCULATION_ERROR",
    },
    "ambiguous_l1": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "sin(x)~x near 0 is correct.", "confidence": 0.99},
            {"step_id": 2, "status": "UNCERTAIN", "reason": "Model expresses doubt: 'could also approach something else'; insufficient to confirm.", "confidence": 0.6},
            {"step_id": 3, "status": "INCORRECT", "reason": "Concludes limit is 0, but the true limit is 1; incorrect conclusion.", "confidence": 0.7},
        ],
        "error_type": None,  # AMBIGUOUS：首个 INCORRECT 前有 UNCERTAIN，不强制分类
    },
    "ambiguous_l2": {
        "step_judgments": [
            {"step_id": 1, "status": "CORRECT", "reason": "8 marbles total is correct.", "confidence": 0.99},
            {"step_id": 2, "status": "UNCERTAIN", "reason": "Acknowledges a skipped ordering; information insufficient to confirm the step.", "confidence": 0.5},
            {"step_id": 3, "status": "INCORRECT", "reason": "Asserts probability 3/14 without showing the combination computation (4/8*3/7); unsupported leap.", "confidence": 0.8},
        ],
        "error_type": None,  # AMBIGUOUS：首个 INCORRECT 前有 UNCERTAIN，不强制分类
    },
}

META = {
    "evaluation_mode": "workbuddy_hy3",
    "runtime_api_tested": False,
    "model": "hy3",
}


def _process_correct_from(step_judgments):
    statuses = [j["status"] for j in step_judgments]
    if any(s == "INCORRECT" for s in statuses):
        return False
    if all(s == "CORRECT" for s in statuses):
        return True
    return None  # 含 UNCERTAIN 但无 INCORRECT


def build_records(gold_items):
    checker = AnswerChecker(tolerance=1e-6)
    records = []
    metric_records = []
    for item in gold_items:
        rid = item["id"]
        j = JUDGMENTS[rid]
        step_judgments = j["step_judgments"]
        parsed = parse_solution(item["candidate_solution"])
        final_answer = parsed["final_answer"]
        answer_correct = checker.check(item["gold_answer"], final_answer)

        loc = locate_error(step_judgments)
        process_correct = _process_correct_from(step_judgments)
        primary_error_type = j["error_type"] if loc.status == "LOCATED" else None
        cair = bool(answer_correct) and (process_correct is False)

        eval_res = {
            "problem_id": rid,
            "problem": item["problem"],
            "gold_answer": item["gold_answer"],
            "model_final_answer": final_answer,
            "answer_correct": answer_correct,
            "steps": [{"step_id": s["index"], "content": s["content"]} for s in parsed["steps"]],
            "step_judgments": step_judgments,
            "process_correct": process_correct,
            "localization_status": loc.status,
            "first_error_step": loc.first_error_step,
            "first_uncertain_step": loc.first_uncertain_step,
            "first_confirmed_incorrect_step": loc.first_confirmed_incorrect_step,
            "primary_error_type": primary_error_type,
            "correct_answer_invalid_reasoning": cair,
        }
        gold = {
            "gold_process_correct": item["gold_process_correct"],
            "gold_first_error_step": item.get("gold_first_error_step"),
            "gold_error_type": item.get("gold_error_type"),
            "gold_correct_answer_invalid_reasoning": item["gold_correct_answer_invalid_reasoning"],
        }
        meta = dict(META)
        meta.update({
            "difficulty": item.get("difficulty"),
            "source": item.get("source"),
            "perturbation_type": item.get("perturbation_type"),
            "error_type": item.get("gold_error_type"),
        })
        rec = {"evaluation_mode": META["evaluation_mode"],
               "runtime_api_tested": META["runtime_api_tested"],
               "model": META["model"],
               "eval": eval_res, "gold": gold, "meta": meta}
        records.append(rec)

        groups = {
            "difficulty": item.get("difficulty"),
            "source": item.get("source"),
            "perturbation_type": item.get("perturbation_type"),
            "error_type": item.get("gold_error_type"),
        }
        metric_records.append(record_from_eval_result(eval_res, gold, groups=groups))
    return records, metric_records


def main():
    src_path = os.path.join(ROOT, "data", "benchmark", "evaluator_validation.jsonl")
    out_jsonl = os.path.join(ROOT, "results", "workbuddy_hy3_pilot_results.jsonl")
    out_csv = os.path.join(ROOT, "results", "workbuddy_hy3_pilot_mismatches.csv")
    out_summary = os.path.join(ROOT, "results", "workbuddy_hy3_pilot_summary.json")

    gold_items = am.load_jsonl(src_path)
    if len(gold_items) != len(JUDGMENTS):
        sys.exit(f"[pilot] 数据条数 ({len(gold_items)}) 与 JUDGMENTS ({len(JUDGMENTS)}) 不一致")

    records, metric_records = build_records(gold_items)

    # 1) 写结果 jsonl
    os.makedirs(os.path.dirname(out_jsonl), exist_ok=True)
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[pilot] wrote {out_jsonl} ({len(records)} records)")

    # 2) mismatch CSV（复用 analyze_mismatches 的检测逻辑）
    source_map = am.load_source_map(src_path)
    rows = [am.build_row(r, source_map) for r in records]
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    # 用 analyze_mismatches 的字段与写法
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = __import__("csv").DictWriter(f, fieldnames=am.CSV_FIELDS)
        w.writeheader()
        for row in rows:
            w.writerow(row)
    print(f"[pilot] wrote {out_csv} ({len(rows)} rows)")

    # 3) 摘要 + 完整指标
    counts = am.summarize(rows)
    metrics = compute_all_metrics(metric_records)
    group_diff = compute_group_stats(metric_records, "difficulty")
    summary = {
        **counts,
        "evaluation_mode": META["evaluation_mode"],
        "runtime_api_tested": META["runtime_api_tested"],
        "model": META["model"],
        "sample_count": len(records),
        "metrics": metrics,
        "group_stats_by_difficulty": group_diff,
    }
    os.makedirs(os.path.dirname(out_summary), exist_ok=True)
    with open(out_summary, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"[pilot] wrote {out_summary}")

    # 4) 控制台输出关键指标
    print("\n=== WorkBuddy-Hy3 Pilot 关键指标 ===")
    for k in [
        "process_error_detection_rate",
        "first_error_localization_accuracy_strict",
        "localization_coverage",
        "first_error_localization_accuracy_on_located",
        "error_classification_accuracy_strict",
        "classification_coverage",
        "error_classification_accuracy_on_classified",
        "clean_false_positive_rate",
        "clean_uncertain_rate",
        "ambiguous_rate",
        "correct_answer_invalid_reasoning_detection_rate",
    ]:
        print(f"  {k:<48} = {metrics[k]}")
    print(f"  mismatch_count                                = {counts['mismatch_count']}")


if __name__ == "__main__":
    main()
