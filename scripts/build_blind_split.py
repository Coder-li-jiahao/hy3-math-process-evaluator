"""从「人工确认后的 held-out 数据」生成盲测 / gold 双文件（Phase 3.4A）。

本脚本**不调用任何评估器或 LLM**，只做确定性的文件拆分与格式校验。

输入（二选一提供人工确认后的 gold）：
  --gold  <path>       已人工确认（annotation_status == HUMAN_CONFIRMED）的 gold jsonl
  --from-csv <path>    人工填写并确认后的标注模板 CSV（同样必须全部 HUMAN_CONFIRMED）

始终需要：
  --candidates <path>  heldout_candidates.jsonl（构造阶段数据，含 construction_intent 等）

输出：
  heldout_blind.jsonl   仅含评估时可见字段，绝不出现任何 gold_* / 构造辅助信息
  heldout_gold.jsonl     仅含 oracle 字段，全部 HUMAN_CONFIRMED

防泄漏规则：
  - 只要存在任意一条 gold 的 annotation_status != HUMAN_CONFIRMED，直接拒绝。
  - blind 文件只保留白名单字段，其余一律丢弃。

用法示例：
  # 直接用已确认的 gold jsonl
  python scripts/build_blind_split.py \
      --candidates data/benchmark/heldout/heldout_candidates.jsonl \
      --gold data/benchmark/heldout/heldout_gold.jsonl

  # 或先由标注模板 CSV 转换（CSV 必须已全部 HUMAN_CONFIRMED）
  python scripts/build_blind_split.py \
      --candidates data/benchmark/heldout/heldout_candidates.jsonl \
      --from-csv data/benchmark/heldout/heldout_annotation_template.csv
"""

import argparse
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(ROOT, "data", "benchmark", "heldout")

# blind 文件允许出现的字段白名单（评估时模型真正能看到的）
BLIND_ALLOWED_KEYS = {"id", "problem", "gold_answer", "candidate_solution", "reference_solution"}
# 绝不能出现在 blind 中的构造辅助字段
BLIND_FORBIDDEN_KEYS = {"construction_intent", "intended_perturbation", "human_annotation_note"}
# gold 文件固定字段
GOLD_KEYS = [
    "id",
    "gold_process_correct",
    "gold_localization_status",
    "gold_first_error_step",
    "gold_error_type",
    "gold_correct_answer_invalid_reasoning",
    "human_annotation_note",
    "annotation_status",
]
CONFIRMED = "HUMAN_CONFIRMED"


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _coerce_bool(v):
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() == "true"


def _coerce_int_or_none(v):
    if v is None:
        return None
    s = str(v).strip()
    if s == "" or s.lower() == "none" or s.lower() == "null":
        return None
    return int(s)


def _coerce_str_or_none(v):
    if v is None:
        return None
    s = str(v).strip()
    if s == "" or s.lower() == "none" or s.lower() == "null":
        return None
    return s


def gold_from_csv(csv_path):
    """将人工确认后的标注模板 CSV 转为 gold 记录列表。"""
    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            status = (r.get("annotation_status") or "").strip()
            if status != CONFIRMED:
                raise SystemExit(
                    f"[build] 拒绝：{r.get('id','?')} 的 annotation_status = {status!r}（必须全部为 {CONFIRMED}）")
            rows.append({
                "id": r["id"],
                "gold_process_correct": _coerce_bool(r.get("gold_process_correct")),
                "gold_localization_status": _coerce_str_or_none(r.get("gold_localization_status")),
                "gold_first_error_step": _coerce_int_or_none(r.get("gold_first_error_step")),
                "gold_error_type": _coerce_str_or_none(r.get("gold_error_type")),
                "gold_correct_answer_invalid_reasoning": _coerce_bool(r.get("gold_correct_answer_invalid_reasoning")),
                "human_annotation_note": (r.get("human_annotation_note") or "").strip(),
                "annotation_status": CONFIRMED,
            })
    return rows


def gold_from_jsonl(gold_path):
    items = _load_jsonl(gold_path)
    for it in items:
        if (it.get("annotation_status") or "") != CONFIRMED:
            raise SystemExit(
                f"[build] 拒绝：{it.get('id','?')} 的 annotation_status = {it.get('annotation_status')!r}（必须全部为 {CONFIRMED}）")
    return items


def build(candidates_path, gold_records, out_dir):
    candidates = _load_jsonl(candidates_path)
    cand_map = {c["id"]: c for c in candidates}

    # 校验 ID 对应
    missing = [g["id"] for g in gold_records if g["id"] not in cand_map]
    if missing:
        raise SystemExit(f"[build] 以下 gold ID 在 candidates 中不存在：{missing}")

    blind_path = os.path.join(out_dir, "heldout_blind.jsonl")
    gold_path = os.path.join(out_dir, "heldout_gold.jsonl")

    with open(blind_path, "w", encoding="utf-8") as fb, \
         open(gold_path, "w", encoding="utf-8") as fg:
        for g in gold_records:
            cid = g["id"]
            cand = cand_map[cid]
            # ---- blind：严格白名单，丢弃一切其它字段 ----
            blind = {"id": cid, "problem": cand["problem"], "gold_answer": cand["gold_answer"],
                     "candidate_solution": cand["candidate_solution"]}
            if "reference_solution" in cand and cand["reference_solution"] not in (None, ""):
                blind["reference_solution"] = cand["reference_solution"]
            fb.write(json.dumps(blind, ensure_ascii=False) + "\n")
            # ---- gold：仅 oracle 字段 ----
            fg.write(json.dumps({k: g[k] for k in GOLD_KEYS}, ensure_ascii=False) + "\n")

    print(f"[build] wrote {blind_path} ({len(gold_records)} blind rows, no gold leakage)")
    print(f"[build] wrote {gold_path} ({len(gold_records)} gold rows, all {CONFIRMED})")


def main():
    ap = argparse.ArgumentParser(description="Held-out blind/gold 拆分（Phase 3.4A）")
    ap.add_argument("--candidates", default=os.path.join(DEFAULT_DIR, "heldout_candidates.jsonl"))
    ap.add_argument("--gold", default=None, help="已人工确认的 gold jsonl")
    ap.add_argument("--from-csv", default=None, help="人工确认后的标注模板 CSV")
    ap.add_argument("--out-dir", default=DEFAULT_DIR)
    args = ap.parse_args()

    if not os.path.exists(args.candidates):
        raise SystemExit(f"[build] 找不到 candidates 文件：{args.candidates}")
    if (args.gold is None) == (args.from_csv is None):
        raise SystemExit("[build] 必须且只能提供 --gold 或 --from-csv 之一")

    if args.from_csv:
        gold_records = gold_from_csv(args.from_csv)
    else:
        gold_records = gold_from_jsonl(args.gold)

    os.makedirs(args.out_dir, exist_ok=True)
    build(args.candidates, gold_records, args.out_dir)


if __name__ == "__main__":
    main()
