"""从「AI 共识标注」构建 blind / ai-gold 双文件（Phase 3.4-AUTO）。

本脚本**不调用任何评估器或 LLM**，只做确定性的文件拆分与防泄漏校验。

输入：
  --review   <path>   无构造意图泄漏的 blind candidate 视图 CSV（Batch 1 = heldout_batch1_human_review.csv）
  --ai-gold <path>   AI 共识标注产物（heldout_batch1_ai_gold.jsonl，含 gold_* + 共识元数据）

输出：
  <out-dir>/heldout<N>_blind.jsonl          仅含评估时可见字段，绝不出现任何 gold_* / 共识元数据
  <out-dir>/heldout<N>_ai_gold_final.jsonl   oracle（gold_* + annotation_method + 共识元数据）

防泄漏规则：
  - blind 文件只保留白名单字段，其余一律丢弃。
  - 若 blind 中混入任何 gold/共识/构造辅助字段，直接拒绝（非零退出）。

用法示例：
  python scripts/build_ai_gold_split.py \
      --review data/benchmark/heldout/heldout_batch1_human_review.csv \
      --ai-gold data/benchmark/heldout/heldout_batch1_ai_gold.jsonl
"""

import argparse
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(ROOT, "data", "benchmark", "heldout")

# blind 文件允许出现的字段白名单（评估时模型真正能看到的）
BLIND_ALLOWED_KEYS = {"id", "problem", "gold_answer", "candidate_solution", "difficulty", "domain"}
# 绝不能出现在 blind 中的字段（gold 过程标签 / 共识元数据 / 构造辅助）
BLIND_FORBIDDEN_SUBSTRINGS = (
    "gold_process_correct", "gold_localization_status", "gold_first_error_step",
    "gold_error_type", "correct_answer_invalid_reasoning",
    "consensus_status", "pass_a", "pass_b", "pass_c",
    "adjudicator_reason", "annotation_method", "annotation_model",
    "construction_intent", "intended_perturbation", "tags",
)


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _norm_diff(v):
    """规范化 difficulty 大小写（Easy/Medium/Hard），消除 csv 源大小写不一致。"""
    v = (v or "").strip()
    return v[:1].upper() + v[1:].lower() if v else v


def _extract_batch_no(review_path):
    base = os.path.basename(review_path)
    # heldout_batch1_human_review.csv -> 1
    import re
    m = re.search(r"batch(\d+)", base)
    return m.group(1) if m else ""


def build(review_path, ai_gold_path, out_dir):
    # --- blind 候选视图（来自 review CSV） ---
    blind_map = {}
    with open(review_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rid = r["id"].strip()
            blind_map[rid] = {
                "id": rid,
                "problem": (r.get("problem") or "").strip(),
                "gold_answer": (r.get("gold_answer") or "").strip(),
                "candidate_solution": (r.get("candidate_solution") or "").strip(),
                "difficulty": _norm_diff(r.get("difficulty")),
                "domain": (r.get("domain") or "").strip(),
            }

    # --- ai gold 标注（来自 jsonl） ---
    ai_records = _load_jsonl(ai_gold_path)
    ai_map = {rec["id"]: rec for rec in ai_records}

    # 校验 ID 对应
    missing = [rid for rid in ai_map if rid not in blind_map]
    extra = [rid for rid in blind_map if rid not in ai_map]
    if missing:
        raise SystemExit(f"[build] ai_gold ID 在 review 中缺失：{missing}")
    if extra:
        raise SystemExit(f"[build] review ID 在 ai_gold 中缺失：{extra}")

    batch_no = _extract_batch_no(review_path)
    blind_path = os.path.join(out_dir, f"heldout_batch{batch_no}_blind.jsonl")
    gold_path = os.path.join(out_dir, f"heldout_batch{batch_no}_ai_gold_final.jsonl")

    # --- 泄漏预检：blind 只允许白名单字段 ---
    for rid, b in blind_map.items():
        leak = set(b.keys()) - BLIND_ALLOWED_KEYS
        if leak:
            raise SystemExit(f"[build] blind 候选视图含非白名单字段 {sorted(leak)}（review CSV 不应包含这些列）")

    with open(blind_path, "w", encoding="utf-8") as fb, \
         open(gold_path, "w", encoding="utf-8") as fg:
        for rid in ai_map:  # 保持 ai_gold 顺序
            blind = blind_map[rid]
            # 严格白名单，丢弃一切其它字段
            blind_out = {k: blind[k] for k in blind if k in BLIND_ALLOWED_KEYS}
            fb.write(json.dumps(blind_out, ensure_ascii=False) + "\n")

            g = ai_map[rid]
            # oracle：保留 gold_* 与共识元数据（不在此泄漏约束内）
            gold_out = {
                "id": rid,
                "gold_process_correct": g["gold_process_correct"],
                "gold_localization_status": g["gold_localization_status"],
                "gold_first_error_step": g["gold_first_error_step"],
                "gold_error_type": g["gold_error_type"],
                "gold_correct_answer_invalid_reasoning": g["gold_correct_answer_invalid_reasoning"],
                "annotation_method": g.get("annotation_method", "AI_CONSENSUS"),
                "consensus_status": g.get("consensus_status"),
                "agreement_count": g.get("agreement_count"),
                "pass_a": g.get("pass_a"),
                "pass_b": g.get("pass_b"),
                "pass_c": g.get("pass_c"),
                "adjudicator_reason": g.get("adjudicator_reason"),
                "annotation_model": g.get("annotation_model"),
            }
            fg.write(json.dumps(gold_out, ensure_ascii=False) + "\n")

    # --- 产物泄漏校验 ---
    with open(blind_path, encoding="utf-8") as fb:
        for line in fb:
            rec = json.loads(line)
            for k in rec.keys():
                if k not in BLIND_ALLOWED_KEYS:
                    raise SystemExit(f"[build] LEAK: blind 记录 {rec.get('id')} 含非白名单字段 {k}")
                if any(s in k for s in BLIND_FORBIDDEN_SUBSTRINGS):
                    raise SystemExit(f"[build] LEAK: blind 记录 {rec.get('id')} 含禁止字段 {k}")

    print(f"[build] wrote {blind_path} ({len(ai_map)} blind rows, no gold/consensus leakage)")
    print(f"[build] wrote {gold_path} ({len(ai_map)} ai-gold rows)")


def main():
    ap = argparse.ArgumentParser(description="AI-consensus blind/ai-gold 拆分（Phase 3.4-AUTO）")
    ap.add_argument("--review", required=True, help="无构造意图泄漏的 blind candidate 视图 CSV")
    ap.add_argument("--ai-gold", required=True, help="AI 共识标注 jsonl")
    ap.add_argument("--out-dir", default=DEFAULT_DIR)
    args = ap.parse_args()

    if not os.path.exists(args.review):
        raise SystemExit(f"[build] 找不到 review 文件：{args.review}")
    if not os.path.exists(args.ai_gold):
        raise SystemExit(f"[build] 找不到 ai_gold 文件：{args.ai_gold}")

    os.makedirs(args.out_dir, exist_ok=True)
    build(args.review, args.ai_gold, args.out_dir)


if __name__ == "__main__":
    main()
