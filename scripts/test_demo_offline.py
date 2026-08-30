"""Offline test for the Phase 4 demo engine.

Verifies, WITHOUT any API key and WITHOUT any real TokenHub call:
  - demo cases load
  - benchmark evidence loads (reads only, no recompute)
  - the deterministic layer (localization + CAIR) recomputed from each stored
    reference step_judgments is internally consistent
  - answer-only fallback works for custom input without a key
  - demo_engine has no streamlit dependency
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import demo_engine as de  # noqa: E402


def expected_process_correct(judgments):
    has_unc = False
    for j in judgments:
        if j["status"] == "INCORRECT":
            return False
        if j["status"] == "UNCERTAIN":
            has_unc = True
    return None if has_unc else True


def expected_localization(judgments):
    first_unc = None
    first_inc = None
    for j in judgments:
        if first_unc is None and j["status"] == "UNCERTAIN":
            first_unc = j["step_id"]
        if first_inc is None and j["status"] == "INCORRECT":
            first_inc = j["step_id"]
    if first_inc is None:
        return "NO_ERROR" if first_unc is None else "AMBIGUOUS"
    if first_unc is not None and first_unc < first_inc:
        return "AMBIGUOUS"
    return "LOCATED"


def main():
    # 0. No streamlit import in demo_engine
    assert "streamlit" not in sys.modules, "demo_engine must not import streamlit"
    print("[ok] demo_engine has no streamlit dependency")

    # 1. Load demo cases
    cases = de.load_demo_cases()
    assert len(cases) == 6, f"expected 6 demo cases, got {len(cases)}"
    print(f"[ok] loaded {len(cases)} demo cases")

    # 2. Load benchmark evidence (read-only)
    ev = de.load_benchmark_evidence()
    assert ev["heldout"]["process_error_detection_rate"] > 0
    assert ev["repeatability"]["sample_count"] == 20
    print(f"[ok] benchmark evidence loaded "
          f"(heldout n={ev['heldout']['sample_count']}, "
          f"repeatability {ev['repeatability']['sample_count']}x{ev['repeatability']['run_count']})")

    # 3. Offline reference evaluation for each demo case
    print("\n-- offline reference evaluations (deterministic layer recomputed live) --")
    for i, case in enumerate(cases):
        ref = case["reference_evaluation"]
        result = de.run_evaluation(
            case["problem"], case["gold_answer"], case["candidate_solution"],
            reference=ref, problem_id=f"case{i}",
        )
        j = ref["step_judgments"]
        exp_pc = expected_process_correct(j)
        exp_loc = expected_localization(j)
        exp_cair = bool(result.answer_correct and exp_pc is False)

        checks = []
        checks.append(("process_correct", result.process_correct == exp_pc, result.process_correct))
        checks.append(("localization", result.localization_status == exp_loc, result.localization_status))
        checks.append(("cair", result.correct_answer_invalid_reasoning == exp_cair, result.correct_answer_invalid_reasoning))
        if exp_loc == "LOCATED":
            checks.append(("error_type_present",
                           result.primary_error_type == ref["primary_error_type"],
                           result.primary_error_type))
        else:
            checks.append(("error_type_none", result.primary_error_type is None, result.primary_error_type))

        ok = all(c[1] for c in checks)
        detail = ", ".join(f"{n}={v}" for n, _, v in checks)
        print(f"  [{ 'PASS' if ok else 'FAIL'}] {case['title']}: {detail}")
        assert ok, f"consistency check failed for case {i}: {detail}"

    # 4. Answer-only fallback (custom input, no key present in this test env)
    fb = de.run_evaluation("Solve x: x+1=2", "1",
                           "Step 1: x = 2-1 = 1.\nFinal Answer: 1",
                           reference=None, problem_id="custom")
    assert fb.process_correct is None, "without key + no reference, process_correct must be None"
    assert fb.answer_correct is True
    print("[ok] answer-only fallback: process_correct=None, answer_correct computed deterministically")

    print("\nALL OFFLINE TESTS PASSED")


if __name__ == "__main__":
    main()
