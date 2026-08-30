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

    # 5. Regression: app must boot without HY3_API_KEY and without secrets.toml
    #    (this is the Phase 6 bugfix — `st.secrets[name]` used to crash with
    #    StreamlitSecretNotFoundError when no secrets file exists).
    test_config_crash_regression()

    # 6. Regression: Load Example (Phase 7A blocker) must fill the three inputs
    #    via the on_click callback without StreamlitAPIException, and the CAIR
    #    demo must evaluate to CAIR=true offline.
    test_load_example_ui_regression()

    print("\nALL OFFLINE TESTS PASSED")


def test_config_crash_regression():
    """Verify get_streamlit_secret / live_key_enabled never crash and treat
    an empty string as not-configured, even when no secrets.toml exists."""
    import os
    from unittest.mock import patch
    from streamlit.errors import StreamlitSecretNotFoundError

    import app as app_module  # noqa: E402  (safe: only defines functions)

    saved_key = os.environ.pop("HY3_API_KEY", None)
    try:
        # (A) No secrets.toml at all -> st.secrets access raises.
        with patch.object(app_module.st, "secrets") as fake_secrets:
            fake_secrets.get.side_effect = StreamlitSecretNotFoundError("no secrets file")
            assert app_module.get_streamlit_secret("HY3_API_KEY") is None
            assert app_module.live_key_enabled() is False
        print("[ok] regression A: no secrets.toml -> no crash, key treated as absent")

        # (B) Empty / whitespace-only secret -> treated as NOT configured.
        with patch.object(app_module.st, "secrets") as fake_secrets:
            fake_secrets.get.return_value = "   "
            assert app_module.get_streamlit_secret("HY3_API_KEY") is None
            assert app_module.live_key_enabled() is False
        print("[ok] regression B: empty secret -> treated as not configured")

        # (C) Valid secret (with surrounding whitespace) -> enabled.
        with patch.object(app_module.st, "secrets") as fake_secrets:
            fake_secrets.get.return_value = "  sk-abc123  "
            assert app_module.get_streamlit_secret("HY3_API_KEY") == "sk-abc123"
            assert app_module.live_key_enabled() is True
        print("[ok] regression C: valid secret -> live_key_enabled True")
    finally:
        if saved_key is not None:
            os.environ["HY3_API_KEY"] = saved_key

    print("[ok] config regression: app/demo configuration does not crash without a key")


def test_load_example_ui_regression():
    """Phase 7A blocker fix — headless end-to-end UI regression.

    Boots the app with NO HY3_API_KEY and NO secrets.toml, selects the CAIR
    demonstration case, clicks Load Example (which writes the three widget-
    backed session_state keys via the on_click callback), and clicks Evaluate.
    Asserts:
      - no StreamlitAPIException at any step (the original blocker),
      - the three inputs are populated after Load Example,
      - the CAIR demo evaluates to Final Answer = Correct, Process = Incorrect,
        First Error present, Error Type present, CAIR = true.
    """
    import os
    from streamlit.testing.v1 import AppTest

    saved_key = os.environ.pop("HY3_API_KEY", None)
    try:
        at = AppTest.from_file(os.path.join(ROOT, "app.py")).run()
        assert not at.exception, f"app failed to boot: {at.exception}"

        # Locate the CAIR demonstration case title.
        cases = de.load_demo_cases()
        cair_title = next((c["title"] for c in cases if "CAIR" in c["title"].upper()), None)
        assert cair_title is not None, "CAIR demo case not found in demo_cases.json"

        # Select the CAIR case and click Load Example.
        # NOTE: AppTest collections are accessed by *calling* them with the key
        # (e.g. at.selectbox("key")), not by subscripting.
        at.selectbox("example_select").set_value(cair_title).run()
        at.button("load_btn").click().run()
        assert not at.exception, f"Load Example crashed: {at.exception}"

        # The three inputs must now be populated.
        prob = at.text_area("problem_input").value
        gold = at.text_area("gold_input").value
        cand = at.text_area("candidate_input").value
        assert prob and prob.strip(), "problem_input not filled by Load Example"
        assert gold and gold.strip(), "gold_input not filled by Load Example"
        assert cand and cand.strip(), "candidate_input not filled by Load Example"
        print(f"[ok] Load Example filled inputs (problem={len(prob)} chars, "
              f"gold={gold!r}, candidate={len(cand)} chars)")

        # Evaluate.
        at.button("eval_btn").click().run()
        assert not at.exception, f"Evaluate crashed: {at.exception}"

        # Read the structured result if the AppTest session_state is reachable.
        res = None
        try:
            res = at.session_state["result"]
        except Exception:
            res = None

        if res is not None:
            ans = getattr(res, "answer_correct", None)
            proc = getattr(res, "process_correct", None)
            fe = getattr(res, "first_error_step", None)
            et = getattr(res, "primary_error_type", None)
            cair = bool(getattr(res, "correct_answer_invalid_reasoning", False))
            assert ans is True, f"expected Final Answer = Correct, got {ans!r}"
            assert proc is False, f"expected Process = Incorrect, got {proc!r}"
            assert fe, f"expected a located first error step, got {fe!r}"
            assert et, f"expected a classified error type, got {et!r}"
            assert cair is True, f"expected CAIR = true, got {cair!r}"
            print(f"[ok] CAIR result: answer_correct={ans}, process_correct={proc}, "
                  f"first_error_step={fe}, error_type={et}, cair={cair}")
        else:
            # Fall back to the rendered CAIR warning text if session_state is
            # not exposed by this AppTest version.
            cair_warning = any("CAIR" in str(getattr(w, "value", w)) for w in at.warning)
            assert cair_warning, "CAIR detection not reflected in the rendered UI"
            print("[ok] CAIR warning rendered in UI (session_state not inspectable here)")

        print("[ok] Load Example + CAIR demo run end-to-end with no StreamlitAPIException")
    finally:
        if saved_key is not None:
            os.environ["HY3_API_KEY"] = saved_key


if __name__ == "__main__":
    main()
