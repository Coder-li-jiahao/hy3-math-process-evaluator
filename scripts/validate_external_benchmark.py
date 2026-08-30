"""
Phase 3.7B — External MATH-500 benchmark integrity & leakage validator.

Verifies the solver-facing benchmark file:
  - sample_count == 90
  - Easy == 30, Medium == 30, Hard == 30
  - unique source_id == 90
  - duplicate problem text == 0
  - solver-facing file contains NO reference-solution / worked-solution fields

Run:
  python scripts/validate_external_benchmark.py
"""
import json
import sys
from collections import Counter

BENCH = "data/model_benchmark_external/math500_90.jsonl"

# Fields that must NOT appear in the solver-facing benchmark (would be leakage
# of the official reasoning trace).
FORBIDDEN_FIELDS = {
    "solution", "reference_solution", "rationale",
    "worked_solution", "official_solution", "gold_solution",
}

ALLOWED_KEYS = {
    "id", "source_id", "problem", "gold_answer",
    "difficulty", "math_level", "domain", "source",
}


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    rows = load(BENCH)
    errors = []

    # 1. sample count
    if len(rows) != 90:
        errors.append(f"sample_count={len(rows)} != 90")

    # 2. difficulty distribution
    dist = Counter(r.get("difficulty") for r in rows)
    for d, exp in (("Easy", 30), ("Medium", 30), ("Hard", 30)):
        if dist.get(d, 0) != exp:
            errors.append(f"difficulty {d}={dist.get(d,0)} != {exp}")

    # 3. unique source_id
    src = [r.get("source_id") for r in rows]
    if len(set(src)) != 90:
        errors.append(f"unique source_id={len(set(src))} != 90")

    # 4. unique id
    ids = [r.get("id") for r in rows]
    if len(set(ids)) != 90:
        errors.append(f"unique id={len(set(ids))} != 90")

    # 5. duplicate problem text
    probs = [r.get("problem", "").strip() for r in rows]
    dup = len(probs) - len(set(probs))
    if dup != 0:
        errors.append(f"duplicate problem count={dup} != 0")

    # 6. leakage: forbidden fields must be absent
    for r in rows:
        found = FORBIDDEN_FIELDS & set(r.keys())
        if found:
            errors.append(f"{r.get('id')} contains forbidden field(s): {sorted(found)}")
        # also ensure no unknown key sneaks in (defensive)
        extra = set(r.keys()) - ALLOWED_KEYS
        if extra:
            errors.append(f"{r.get('id')} has unexpected key(s): {sorted(extra)}")

    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print("VALIDATION PASSED")
    print(f"  sample_count      = {len(rows)}")
    print(f"  difficulty        = {dict(sorted(dist.items()))}")
    print(f"  unique source_ids = {len(set(src))}")
    print(f"  unique ids        = {len(set(ids))}")
    print(f"  duplicate problems= {dup}")
    print(f"  leakage fields    = none")


if __name__ == "__main__":
    main()
