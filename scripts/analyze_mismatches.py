"""Pilot 误差分析脚本（Phase 3.3）。

读取 run_evaluator_validation.py 产出的结果文件
（每行 = {"eval": <EvaluationResult>, "gold": {...}, "meta": {...}}），
将「人工 gold 标签」与「评估器预测」逐题对比，自动标出 mismatch 类型，
输出两份人工复核产物：

  1. results/pilot_error_analysis.csv
     逐题明细，字段见 CSV_FIELDS；human_review / review_note 留空供人工填写。
  2. results/pilot_summary.json
     汇总计数（sample / clean / error / 各层 mismatch / false positive / ambiguous）。

mismatch 类型（mismatch_type 列，可能多标签用 ';' 连接）：
  - PROCESS_JUDGMENT_MISMATCH：过程正误判断与 gold 不一致（含下面三种细分）
  - FALSE_POSITIVE：gold 过程正确，但预测为过程错误（clean 误报）
  - FALSE_NEGATIVE：gold 过程错误，但预测为过程正确（漏检）
  - UNEXPECTED_AMBIGUOUS：gold 有明确结论，但预测为 AMBIGUOUS（不确定）
  - LOCALIZATION_MISMATCH：gold 有确定首错步，但预测定位错误（错步 / AMBIGUOUS / NO_ERROR）
  - CLASSIFICATION_MISMATCH：已 LOCATED 且 gold 有错误类型，但分类标签与 gold 不符

本脚本【不修改任何 Prompt / taxonomy】，仅记录 mismatch 供人工判断属于
GOLD_ISSUE / JUDGE_ISSUE / CLASSIFIER_ISSUE / AMBIGUOUS_CASE。

注意：classifier_reason 当前未持久化进 EvaluationResult（核心算法本轮冻结），
      若结果文件中无该键则记为空串；这是已知限制，未来可在 pipeline 中透传
      ErrorClassifier.reason 后自动填充，不影响本脚本其他字段。

用法：
  python scripts/analyze_mismatches.py
  python scripts/analyze_mismatches.py --results results/evaluator_validation_results.jsonl \
      --csv results/pilot_error_analysis.csv --summary results/pilot_summary.json
"""

import argparse
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_DEFAULT_RESULTS = os.path.join(ROOT, "results", "evaluator_validation_results.jsonl")
_DEFAULT_CSV = os.path.join(ROOT, "results", "pilot_error_analysis.csv")
_DEFAULT_SUMMARY = os.path.join(ROOT, "results", "pilot_summary.json")
_DEFAULT_SOURCE = os.path.join(ROOT, "data", "benchmark", "evaluator_validation.jsonl")

CSV_FIELDS = [
    "id",
    "problem",
    "candidate_solution",
    "gold_process_correct",
    "pred_process_correct",
    "gold_first_error_step",
    "pred_first_error_step",
    "localization_status",
    "gold_error_type",
    "pred_error_type",
    "judge_reason",
    "classifier_reason",
    "mismatch_type",
    "human_review",
    "review_note",
]


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_source_map(path: str) -> dict:
    """从原始评测集读取 id -> candidate_solution，供 CSV 回填原始文本。"""
    if not os.path.exists(path):
        return {}
    out = {}
    for item in load_jsonl(path):
        out[item.get("id")] = item.get("candidate_solution")
    return out


def _reconstruct_solution(eval_res: dict) -> str:
    """结果文件中无原始 candidate_solution 时的兜底：由 steps 重建。"""
    parts = []
    for s in eval_res.get("steps", []):
        parts.append(f"Step {s.get('step_id')}: {s.get('content', '')}")
    return "\n".join(parts)


def extract_judge_reason(eval_res: dict) -> str:
    """取与首错定位相关的逐步判定理由：优先 LOCATED 的首错步，
    否则第一个 INCORRECT，再否则第一个 UNCERTAIN。"""
    sjs = eval_res.get("step_judgments") or []
    loc = eval_res.get("localization_status")
    pfes = eval_res.get("first_error_step")
    if loc == "LOCATED" and pfes is not None:
        for j in sjs:
            if j.get("step_id") == pfes:
                return j.get("reason", "") or ""
    for j in sjs:
        if j.get("status") == "INCORRECT":
            return j.get("reason", "") or ""
    for j in sjs:
        if j.get("status") == "UNCERTAIN":
            return j.get("reason", "") or ""
    return ""


def analyze_record(eval_res: dict, gold: dict) -> list[str]:
    """返回该记录的 mismatch 标签列表（可能为空）。"""
    gpc = gold.get("gold_process_correct")
    ppc = eval_res.get("process_correct")
    gfes = gold.get("gold_first_error_step")
    pfes = eval_res.get("first_error_step")
    gerr = gold.get("gold_error_type")
    perr = eval_res.get("primary_error_type")
    loc = eval_res.get("localization_status")

    tags: list[str] = []

    # ---- 第一层：过程正误判断 ----
    if gpc is True:
        if ppc is False:
            tags += ["PROCESS_JUDGMENT_MISMATCH", "FALSE_POSITIVE"]
        elif ppc is None:
            tags += ["PROCESS_JUDGMENT_MISMATCH", "UNEXPECTED_AMBIGUOUS"]
        # ppc is True -> 正确，无 mismatch
    elif gpc is False:
        if ppc is True:
            tags += ["PROCESS_JUDGMENT_MISMATCH", "FALSE_NEGATIVE"]
        elif ppc is None:
            tags += ["PROCESS_JUDGMENT_MISMATCH", "UNEXPECTED_AMBIGUOUS"]
        # ppc is False -> 已检出错误，进入更深层

    # ---- 第二层：首错定位（仅当 gold 有确定首错步，且已检出错误）----
    if gfes is not None and ppc is False:
        if loc == "LOCATED" and pfes == gfes:
            pass  # 定位正确
        else:
            # LOCATED 但步错 / AMBIGUOUS / NO_ERROR 均记为定位失败
            tags.append("LOCALIZATION_MISMATCH")

    # ---- 第三层：错误分类（仅当已 LOCATED，且 gold 有错误类型）----
    if gerr is not None and loc == "LOCATED":
        if perr == gerr:
            pass  # 分类正确
        else:
            tags.append("CLASSIFICATION_MISMATCH")

    return tags


def build_row(record: dict, source_map: dict) -> dict:
    eval_res = record.get("eval", {})
    gold = record.get("gold", {})
    rid = eval_res.get("problem_id", "")
    candidate = source_map.get(rid)
    if candidate is None:
        candidate = _reconstruct_solution(eval_res)
    tags = analyze_record(eval_res, gold)
    return {
        "id": rid,
        "problem": eval_res.get("problem", ""),
        "candidate_solution": candidate,
        "gold_process_correct": gold.get("gold_process_correct"),
        "pred_process_correct": eval_res.get("process_correct"),
        "gold_first_error_step": gold.get("gold_first_error_step"),
        "pred_first_error_step": eval_res.get("first_error_step"),
        "localization_status": eval_res.get("localization_status"),
        "gold_error_type": gold.get("gold_error_type"),
        "pred_error_type": eval_res.get("primary_error_type"),
        "judge_reason": extract_judge_reason(eval_res),
        "classifier_reason": eval_res.get("classifier_reason", "") or "",
        "mismatch_type": ";".join(tags),
        "human_review": "",
        "review_note": "",
    }


def summarize(rows: list[dict]) -> dict:
    def tag_count(tag: str) -> int:
        return sum(1 for r in rows if tag in (r["mismatch_type"] or "").split(";"))

    clean_count = sum(1 for r in rows if r["gold_process_correct"] is True)
    error_count = sum(1 for r in rows if r["gold_process_correct"] is False)
    ambiguous_count = sum(1 for r in rows if r["localization_status"] == "AMBIGUOUS")
    mismatch_count = sum(1 for r in rows if (r["mismatch_type"] or "").strip())
    return {
        "sample_count": len(rows),
        "clean_count": clean_count,
        "error_count": error_count,
        "mismatch_count": mismatch_count,
        "process_mismatch_count": tag_count("PROCESS_JUDGMENT_MISMATCH"),
        "localization_mismatch_count": tag_count("LOCALIZATION_MISMATCH"),
        "classification_mismatch_count": tag_count("CLASSIFICATION_MISMATCH"),
        "false_positive_count": tag_count("FALSE_POSITIVE"),
        "ambiguous_count": ambiguous_count,
    }


def main():
    ap = argparse.ArgumentParser(description="Pilot 误差分析（Phase 3.3）")
    ap.add_argument("--results", default=_DEFAULT_RESULTS,
                    help="run_evaluator_validation.py 产出结果文件")
    ap.add_argument("--csv", default=_DEFAULT_CSV, help="误差分析 CSV 输出")
    ap.add_argument("--summary", default=_DEFAULT_SUMMARY, help="汇总 JSON 输出")
    ap.add_argument("--source", default=_DEFAULT_SOURCE,
                    help="原始评测集 jsonl，用于回填 candidate_solution")
    args = ap.parse_args()

    if not os.path.exists(args.results):
        sys.exit(f"[analyze] 未找到结果文件：{args.results}\n"
                 f"请先运行：python scripts/run_evaluator_validation.py")

    records = load_jsonl(args.results)
    source_map = load_source_map(args.source)
    rows = [build_row(r, source_map) for r in records]

    os.makedirs(os.path.dirname(args.csv), exist_ok=True)
    with open(args.csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for row in rows:
            w.writerow(row)

    summary = summarize(rows)
    os.makedirs(os.path.dirname(args.summary), exist_ok=True)
    with open(args.summary, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"[analyze] rows={len(rows)} -> {args.csv}")
    print(f"[analyze] summary -> {args.summary}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
