"""Blind split 防泄漏校验（Phase 3.4A）。

本脚本**不调用任何评估器或 LLM**，只做静态结构校验。
一旦发现 Gold 泄漏或其它违规，直接以非零状态退出并报错。

校验项：
  1. blind 与 gold 文件均存在；
  2. 两者 ID 集合完全一致（无缺失 / 无多余）；
  3. blind 内部、gold 内部均无重复 ID；
  4. blind 的字段是白名单子集；
  5. blind 中不存在任何过程 gold 标签（gold_process_correct / gold_localization_status / gold_first_error_step / gold_error_type / gold_correct_answer_invalid_reasoning；gold_answer 合法）；
  6. blind 中不存在构造辅助字段（construction_intent / intended_perturbation / human_annotation_note）；
  7. gold 中每条 annotation_status 均为 HUMAN_CONFIRMED；
  8. blind 行数 == gold 行数（由 2/3 推出）。

用法：
  python scripts/validate_blind_split.py
  python scripts/validate_blind_split.py \
      --blind data/benchmark/heldout/heldout_blind.jsonl \
      --gold data/benchmark/heldout/heldout_gold.jsonl
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(ROOT, "data", "benchmark", "heldout")

BLIND_ALLOWED_KEYS = {"id", "problem", "gold_answer", "candidate_solution", "reference_solution"}
BLIND_FORBIDDEN_KEYS = {"construction_intent", "intended_perturbation", "human_annotation_note"}
# 真正的“gold 泄漏”仅指过程 oracle 标签；gold_answer 是标准答案，合法出现在 blind 中。
GOLD_LEAK_KEYS = {
    "gold_process_correct",
    "gold_localization_status",
    "gold_first_error_step",
    "gold_error_type",
    "gold_correct_answer_invalid_reasoning",
}
CONFIRMED = "HUMAN_CONFIRMED"


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def fail(msg):
    raise SystemExit(f"[validate] LEAK/VIOLATION: {msg}")


def main():
    ap = argparse.ArgumentParser(description="Blind split 防泄漏校验")
    ap.add_argument("--blind", default=os.path.join(DEFAULT_DIR, "heldout_blind.jsonl"))
    ap.add_argument("--gold", default=os.path.join(DEFAULT_DIR, "heldout_gold.jsonl"))
    args = ap.parse_args()

    if not os.path.exists(args.blind):
        fail(f"blind 文件不存在：{args.blind}")
    if not os.path.exists(args.gold):
        fail(f"gold 文件不存在：{args.gold}")

    blind = _load_jsonl(args.blind)
    gold = _load_jsonl(args.gold)

    # 3) 内部重复 ID
    b_ids = [r["id"] for r in blind]
    g_ids = [r["id"] for r in gold]
    dup_b = sorted({x for x in b_ids if b_ids.count(x) > 1})
    dup_g = sorted({x for x in g_ids if g_ids.count(x) > 1})
    if dup_b:
        fail(f"blind 中存在重复 ID：{dup_b}")
    if dup_g:
        fail(f"gold 中存在重复 ID：{dup_g}")

    # 2) ID 集合一致
    set_b, set_g = set(b_ids), set(g_ids)
    if set_b != set_g:
        only_b = sorted(set_b - set_g)
        only_g = sorted(set_g - set_b)
        fail(f"blind/gold ID 不一致；仅 blind 有 {only_b}；仅 gold 有 {only_g}")

    # 8) 行数一致
    if len(blind) != len(gold):
        fail(f"行数不一致：blind={len(blind)} gold={len(gold)}")

    # 4) blind 字段白名单
    for r in blind:
        extra = set(r.keys()) - BLIND_ALLOWED_KEYS
        if extra:
            fail(f"blind 记录 {r.get('id')} 含非白名单字段：{sorted(extra)}")

    # 5) blind 不得含过程 gold 标签（gold_answer 是标准答案，合法，不在此列）
    for r in blind:
        leaked = [k for k in r.keys() if k in GOLD_LEAK_KEYS]
        if leaked:
            fail(f"blind 记录 {r.get('id')} 含 gold 过程标签（泄漏）：{leaked}")

    # 6) blind 不得含构造辅助字段
    for r in blind:
        forbidden = [k for k in r.keys() if k in BLIND_FORBIDDEN_KEYS]
        if forbidden:
            fail(f"blind 记录 {r.get('id')} 含构造辅助字段：{forbidden}")

    # 7) gold 必须全部 HUMAN_CONFIRMED
    for r in gold:
        if (r.get("annotation_status") or "") != CONFIRMED:
            fail(f"gold 记录 {r.get('id')} 的 annotation_status = {r.get('annotation_status')!r}（必须 {CONFIRMED}）")

    print(f"[validate] VALID: blind={len(blind)} gold={len(gold)} ids 一致、无泄漏、全 {CONFIRMED}")


if __name__ == "__main__":
    main()
