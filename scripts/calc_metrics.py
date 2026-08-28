"""指标计算 CLI（Phase 3.1 / 3.2）。

读取 run_evaluator_validation.py / run_model_benchmark.py 产出的结果文件
（每行一个 {"eval": {...}, "gold": {...}, "meta": {...}} JSON 对象），计算并输出
核心指标（含 strict / coverage / on-located 三元组与辅助指标）。

用法：
    python scripts/calc_metrics.py results/evaluator_validation_results.jsonl
    python scripts/calc_metrics.py results/model_benchmark_results.jsonl

分组统计（Task 4，仅输出 JSON/CSV，无可视化）：
    python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group difficulty
    python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group error_type
    python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group perturbation_type
    python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group source
    python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group difficulty --csv --out diff.csv
"""

import argparse
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.evaluator.metrics import (
    record_from_eval_result,
    compute_all_metrics,
    compute_group_stats,
    GROUP_FIELDS,
)

_DEFAULT = os.path.join(ROOT, "results", "evaluator_validation_results.jsonl")


def load_records(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    recs = []
    for obj in lines:
        if "eval" in obj and "gold" in obj:
            # meta 携带分组维度（difficulty/source/perturbation_type/error_type），可能缺失
            recs.append(record_from_eval_result(obj["eval"], obj["gold"], obj.get("meta")))
        else:
            recs.append(record_from_eval_result(obj))
    return recs


def _write_csv(path: str, grouped: dict) -> None:
    """将分组统计写成 CSV：首列为 group，其余列为各指标。"""
    metric_keys = list(next(iter(grouped.values())).keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["group"] + metric_keys)
        for g, m in grouped.items():
            writer.writerow([g] + ["" if m[k] is None else m[k] for k in metric_keys])


def main():
    parser = argparse.ArgumentParser(description="Benchmark 指标计算（支持分组统计）")
    parser.add_argument("path", nargs="?", default=_DEFAULT,
                        help="结果 jsonl 路径（默认 results/evaluator_validation_results.jsonl）")
    parser.add_argument("--group", choices=GROUP_FIELDS, default=None,
                        help="按某维度分组统计（difficulty/error_type/perturbation_type/source）")
    parser.add_argument("--csv", action="store_true", help="分组统计时输出 CSV（需配合 --group）")
    parser.add_argument("--out", default=None, help="将结果写入该路径（JSON 或 CSV，依据 --csv）")
    args = parser.parse_args()

    if not os.path.exists(args.path):
        print(f"结果文件不存在：{args.path}", file=sys.stderr)
        print("请先运行 scripts/run_evaluator_validation.py 或 run_model_benchmark.py 生成结果。", file=sys.stderr)
        sys.exit(1)

    recs = load_records(args.path)

    if args.group:
        grouped = compute_group_stats(recs, args.group)
        if args.csv:
            if not args.out:
                print("CSV 输出需指定 --out <path.csv>", file=sys.stderr)
                sys.exit(1)
            _write_csv(args.out, grouped)
            print(f"[csv] 分组统计（按 {args.group}）已写入 {args.out}")
        else:
            payload = {"group_by": args.group, "groups": grouped}
            if args.out:
                with open(args.out, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False, indent=2)
                print(f"[json] 分组统计（按 {args.group}）已写入 {args.out}")
            else:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        metrics = compute_all_metrics(recs)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                json.dump(metrics, f, ensure_ascii=False, indent=2)
            print(f"[json] 总体指标已写入 {args.out}")
        else:
            print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
