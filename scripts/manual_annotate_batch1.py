#!/usr/bin/env python3
"""Batch 1 人工 Gold 标注工具（Phase 3.4A-2-HR-Manual）。

纯人工录入：逐条展示 candidate，等待人工输入 Gold，做格式/逻辑校验，确认后写入。

设计约束（严格遵守）：
  - 只读取 heldout_batch1_human_review.csv（不读 heldout_candidates.jsonl，
    避免 construction_intent / tags 污染人工判断）。
  - 绝不使用 Hy3 / Process Judge / Error Classifier / 任何模型预测。
  - 不展示推荐标签、可能错误类型或构造意图。
  - 不自动给任何样本打标签；发现逻辑矛盾只提示重新输入。
  - 每确认一条立即保存；未确认的不写入；支持 'q' 随时安全退出。
"""
import argparse
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CSV = os.path.join(ROOT, "data", "benchmark", "heldout", "heldout_batch1_human_review.csv")

CONFIRMED = "HUMAN_CONFIRMED"

LOC_MAP = {"1": "NO_ERROR", "2": "LOCATED", "3": "AMBIGUOUS"}
ERROR_TYPE_MAP = {
    "1": "E01_PROBLEM_MISREAD",
    "2": "E02_CONDITION_OMISSION",
    "3": "E03_CONCEPT_ERROR",
    "4": "E04_FORMULA_MISUSE",
    "5": "E05_INVALID_INFERENCE",
    "6": "E06_CALCULATION_ERROR",
    "7": "E07_LOGIC_GAP",
    "8": "E08_CONTRADICTION",
    "9": "E09_HALLUCINATION",
    "0": "UNKNOWN",
}


class Quit(Exception):
    """Raised on 'q' or EOF to safely abort; completed records are already saved."""


def ask_line(prompt):
    try:
        raw = input(prompt)
    except EOFError:
        raise Quit()
    if raw.strip().lower() == "q":
        raise Quit()
    return raw


# ---- single-field prompts (each may raise Quit) ----

def ask_process_correct():
    while True:
        raw = ask_line("  1) gold_process_correct [y=true / n=false]: ").strip().lower()
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("     -> invalid, enter y or n")


def ask_localization():
    while True:
        raw = ask_line("  2) gold_localization_status [1=NO_ERROR / 2=LOCATED / 3=AMBIGUOUS]: ").strip()
        if raw in LOC_MAP:
            return LOC_MAP[raw]
        print("     -> invalid, enter 1, 2 or 3")


def ask_first_error_step(loc):
    if loc != "LOCATED":
        return ""  # NO_ERROR / AMBIGUOUS -> auto empty
    while True:
        raw = ask_line("  3) gold_first_error_step (positive integer): ").strip()
        if raw.isdigit() and int(raw) >= 1:
            return raw
        print("     -> must be a positive integer")


def ask_error_type(loc):
    if loc == "NO_ERROR":
        return ""  # NO_ERROR -> auto empty
    while True:
        raw = ask_line("  4) gold_error_type [1..9 / 0=UNKNOWN / blank=none]: ").strip()
        if raw == "":
            return ""
        if raw in ERROR_TYPE_MAP:
            return ERROR_TYPE_MAP[raw]
        print("     -> invalid choice")


def ask_cair():
    while True:
        raw = ask_line("  5) gold_correct_answer_invalid_reasoning [y=true / n=false]: ").strip().lower()
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("     -> invalid, enter y or n")


def ask_note():
    while True:
        raw = ask_line("  6) human_annotation_note (required): ").strip()
        if raw:
            return raw
        print("     -> note must not be empty")


def collect_sample():
    """Collect the 6 fields with legality re-prompting. Returns a consistent tuple."""
    while True:
        pc = ask_process_correct()
        loc = ask_localization()
        fes = ask_first_error_step(loc)
        et = ask_error_type(loc)
        cair = ask_cair()
        note = ask_note()

        problems = []
        if loc == "NO_ERROR" and pc is not True:
            problems.append("NO_ERROR requires gold_process_correct=true")
        if loc == "NO_ERROR" and fes != "":
            problems.append("NO_ERROR requires empty first_error_step")
        if loc == "NO_ERROR" and et != "":
            problems.append("NO_ERROR requires empty error_type")
        if loc == "LOCATED" and pc is not False:
            problems.append("LOCATED requires gold_process_correct=false")
        if loc == "LOCATED" and not (fes.isdigit() and int(fes) >= 1):
            problems.append("LOCATED requires a positive integer first_error_step")
        if loc == "AMBIGUOUS" and pc is not False:
            problems.append("AMBIGUOUS requires gold_process_correct=false")
        if loc == "AMBIGUOUS" and fes != "":
            problems.append("AMBIGUOUS requires empty first_error_step")
        if cair is True and pc is not False:
            problems.append("CAIR=true requires gold_process_correct=false")
        if note == "":
            problems.append("note must not be empty")

        if problems:
            print("  CONTRADICTION — please re-enter:")
            for p in problems:
                print("    - " + p)
            continue
        return pc, loc, fes, et, cair, note


def display(row):
    print("\n" + "=" * 70)
    print("ID        : " + str(row.get("id", "")))
    print("Difficulty : " + str(row.get("difficulty", "")))
    print("Domain     : " + str(row.get("domain", "")))
    print("Problem    : " + str(row.get("problem", "")))
    print("Gold Answer: " + str(row.get("gold_answer", "")))
    print("-" * 70)
    print("Candidate Solution:")
    print(str(row.get("candidate_solution", "")))
    print("=" * 70)


def show_summary(rid, values):
    pc, loc, fes, et, cair, note = values
    print("\n  --- confirm ---")
    print("  ID                              : " + rid)
    print("  gold_process_correct            : " + ("true" if pc else "false"))
    print("  gold_localization_status        : " + loc)
    print("  gold_first_error_step           : " + (fes or "(empty)"))
    print("  gold_error_type                 : " + (et or "(empty)"))
    print("  gold_correct_answer_invalid_reasoning: " + ("true" if cair else "false"))
    print("  human_annotation_note           : " + note)


def write_csv(path, fieldnames, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser(description="Batch 1 人工 Gold 标注（无模型调用）")
    ap.add_argument("--csv", default=DEFAULT_CSV, help="review CSV 路径（默认 heldout_batch1_human_review.csv）")
    args = ap.parse_args()

    if not os.path.exists(args.csv):
        raise SystemExit("找不到 review CSV: " + args.csv)

    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    pending = [i for i, r in enumerate(rows) if (r.get("annotation_status") or "").strip() != CONFIRMED]
    total = len(rows)
    if total == 0:
        raise SystemExit("CSV 为空，无样本。")
    if not pending:
        print("Batch 1 annotation complete: %d/%d HUMAN_CONFIRMED" % (total, total))
        return

    print("Held-out Batch 1 人工标注  (读取: %s)" % args.csv)
    print("待标注: %d / %d   （输入 q 可随时安全退出）" % (len(pending), total))

    confirmed = sum(1 for r in rows if (r.get("annotation_status") or "").strip() == CONFIRMED)
    try:
        for i in pending:
            while True:
                display(rows[i])
                values = collect_sample()
                show_summary(rows[i]["id"], values)
                c = ask_line("  Confirm? [y/n]: ").strip().lower()
                if c in ("y", "yes"):
                    pc, loc, fes, et, cair, note = values
                    r = rows[i]
                    r["gold_process_correct"] = "true" if pc else "false"
                    r["gold_localization_status"] = loc
                    r["gold_first_error_step"] = fes
                    r["gold_error_type"] = et
                    r["gold_correct_answer_invalid_reasoning"] = "true" if cair else "false"
                    r["human_annotation_note"] = note
                    r["annotation_status"] = CONFIRMED
                    write_csv(args.csv, fieldnames, rows)
                    confirmed += 1
                    print("  [saved] %s  (%d/%d confirmed)\n" % (r["id"], confirmed, total))
                    break
                elif c in ("n", "no"):
                    print("  re-entering sample...\n")
                    continue
                else:
                    print("  enter y or n")
    except Quit:
        print("\n[q] 已安全退出。已完成的记录均已保存。")
        return

    if all((r.get("annotation_status") or "").strip() == CONFIRMED for r in rows):
        print("Batch 1 annotation complete: %d/%d HUMAN_CONFIRMED" % (total, total))


if __name__ == "__main__":
    main()
