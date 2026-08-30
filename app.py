"""Hy3 Math Process Evaluator — Streamlit interactive demo (Phase 4).

This demo showcases the FROZEN evaluator-v1 capabilities:
  Final Answer Check -> Step-level Process Judge -> First-error Localization
  -> Error Classification -> CAIR detection.

It only CALLS existing capabilities; it never changes the evaluator algorithm,
prompts, taxonomy, AnswerChecker logic, or any formal metric.

Two modes:
  A. Evaluate Existing Solution  — you provide Problem / Gold / Candidate,
     the frozen ``evaluate_candidate`` runs (live when HY3_API_KEY is set; for
     the built-in demonstration cases the frozen reference output is replayed
     offline, with the deterministic localization/CAIR recomputed live).
  B. Solve + Evaluate            — only if HY3_API_KEY is configured; the Hy3
     Solver produces a candidate, then evaluator-v1 evaluates it. No fake
     inference is ever performed when the key is absent.

API key is read ONLY from os.environ / st.secrets and is never printed, logged,
or written to disk.
"""

from __future__ import annotations

import pathlib
import sys

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import demo_engine as de  # noqa: E402

# --------------------------------------------------------------------------- #
# Static content
# --------------------------------------------------------------------------- #
TAXONOMY = [
    ("E01_PROBLEM_MISREAD", "Problem Misread — misunderstood the question or given quantities."),
    ("E02_CONDITION_OMISSION", "Condition Omission — ignored a stated condition or a valid case (e.g. a negative root)."),
    ("E03_CONCEPT_ERROR", "Concept Error — applied the wrong underlying mathematical concept."),
    ("E04_FORMULA_MISUSE", "Formula Misuse — used the wrong formula, or misapplied a correct one."),
    ("E05_INVALID_INFERENCE", "Invalid Inference — a step's conclusion does not logically follow from prior steps."),
    ("E06_CALCULATION_ERROR", "Calculation Error — an arithmetic or algebraic slip."),
    ("E07_LOGIC_GAP", "Logic Gap — a missing or invalid reasoning link between steps."),
    ("E08_CONTRADICTION", "Contradiction — the solution contradicts itself or known facts."),
    ("E09_HALLUCINATION", "Hallucination — fabricated numbers, theorems, or solution steps."),
    ("UNKNOWN", "Unknown — root cause could not be classified into the above."),
]

STATUS_EMOJI = {"CORRECT": "✅", "INCORRECT": "❌", "UNCERTAIN": "⚠️"}


# --------------------------------------------------------------------------- #
# Cached data loaders (no recomputation of metrics)
# --------------------------------------------------------------------------- #
@st.cache_data
def load_evidence():
    return de.load_benchmark_evidence()


@st.cache_data
def load_cases():
    return de.load_demo_cases()


# --------------------------------------------------------------------------- #
# Small UI helpers
# --------------------------------------------------------------------------- #
def _card(title: str, value: str, color: str, subtitle: str = "") -> None:
    sub = f'<div style="font-size:11px;color:#888;margin-top:4px">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div style="border:1px solid #e6e6e6;border-radius:10px;padding:12px;
                    min-height:96px;text-align:center;background:#fafafa">
          <div style="font-size:12px;color:#666;margin-bottom:6px">{title}</div>
          <div style="font-size:17px;font-weight:700;color:{color}">{value}</div>
          {sub}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _status_color(status) -> str:
    return {
        True: "#1a7f37",
        False: "#cf222e",
        None: "#bf8700",
    }.get(status, "#333")


def _escape(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


# --------------------------------------------------------------------------- #
# Config / API-key handling
# --------------------------------------------------------------------------- #
def get_streamlit_secret(name: str):
    """Safely read a Streamlit secret.

    Returns the stripped string, or ``None`` when the secret is absent, empty,
    or when ``.streamlit/secrets.toml`` does not exist. Never raises
    ``StreamlitSecretNotFoundError`` (which ``st.secrets[name]`` would do when
    no secrets file is present), so the demo always boots without a key.
    """
    try:
        value = st.secrets.get(name)
    except StreamlitSecretNotFoundError:
        return None
    if isinstance(value, str):
        value = value.strip()
    return value or None


def live_key_enabled() -> bool:
    """True only if a usable HY3_API_KEY is present (env or Streamlit secret).

    An empty string in either source is treated as NOT configured.
    """
    if de.api_key_available():
        return True
    return bool(get_streamlit_secret("HY3_API_KEY"))


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    st.set_page_config(
        page_title="Hy3 Math Process Evaluator",
        page_icon="🧮",
        layout="wide",
    )

    # ---- Header ---------------------------------------------------------- #
    st.markdown(
        """
        <div style="text-align:center;padding:8px 0 4px">
          <h1 style="margin-bottom:4px">Hy3 Math Process Evaluator</h1>
          <p style="font-size:15px;color:#555;margin-top:0">
            Beyond Final Answers: Step-level Reasoning Evaluation,<br>
            First-error Localization and Error Diagnosis
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    # ---- Live / offline status ------------------------------------------ #
    live_enabled = live_key_enabled()
    if live_enabled:
        st.success("Live evaluator active: HY3_API_KEY detected. "
                   "Custom inputs and Solve+Evaluate use the real Hy3 Process Judge.", icon="🔑")
    else:
        st.info("Demo mode (no HY3_API_KEY). Built-in demonstration cases show the full "
                "frozen evaluator output; custom-input step judging and Solve+Evaluate "
                "require a configured key.", icon="ℹ️")

    cases = load_cases()
    evidence = load_evidence()

    # ---- Evaluation Mode ------------------------------------------------- #
    st.header("Evaluation Mode / 评估模式")
    mode = st.radio(
        "Select a mode",
        ["A · Evaluate Existing Solution", "B · Solve + Evaluate (live)"],
        horizontal=True,
        key="mode_radio",
    )
    is_mode_b = mode.startswith("B")

    # ---- Problem / Solution Inputs --------------------------------------- #
    st.header("Problem / Solution Inputs / 题目与解答输入")

    # Initialize widget-backed keys ONLY when absent. Never overwrite a value
    # the user has already typed (the previous setdefault did the same, but the
    # explicit form makes the "do not clobber user input" rule unambiguous).
    if "problem_input" not in st.session_state:
        st.session_state["problem_input"] = ""
    if "gold_input" not in st.session_state:
        st.session_state["gold_input"] = ""
    if "candidate_input" not in st.session_state:
        st.session_state["candidate_input"] = ""
    if "loaded_case" not in st.session_state:
        st.session_state["loaded_case"] = None  # index into cases or None

    problem = st.text_area(
        "Problem / 题目",
        key="problem_input",
        height=100,
        placeholder="e.g. Solve for x: 2x + 5 = 13.",
    )

    if is_mode_b:
        gold = st.text_area(
            "Gold Final Answer / 标准答案 (optional — 可选)",
            key="gold_input",
            height=70,
            placeholder="Optional. If provided, the Final Answer check uses it.",
        )
        st.caption("Mode B calls the Hy3 Solver to generate a candidate solution, "
                   "then runs evaluator-v1 on it.")
    else:
        col_g, col_c = st.columns(2)
        with col_g:
            gold = st.text_area(
                "Gold Final Answer / 标准答案",
                key="gold_input",
                height=80,
                placeholder="e.g. 4",
            )
        with col_c:
            candidate = st.text_area(
                "Candidate Solution / 候选解答",
                key="candidate_input",
                height=240,
                placeholder="Step 1: ...\nStep 2: ...\nFinal Answer: ...",
            )

    # ---- Load Example ---------------------------------------------------- #
    st.subheader("Load Example / 加载示例")
    example_titles = ["— select a demonstration case —"] + [c["title"] for c in cases]
    sel = st.selectbox("Demonstration case", example_titles, key="example_select")
    selected_idx = (example_titles.index(sel) - 1) if sel != example_titles[0] else None
    selected_case = cases[selected_idx] if selected_idx is not None else None

    def _load_demo_case(case, idx):
        """Callback for the Load Example button.

        Streamlit executes ``on_click`` callbacks BEFORE the next script
        re-run instantiates the text-area widgets, so writing the
        widget-backed session_state keys here is safe and does NOT raise
        ``StreamlitAPIException``. The previous anti-pattern assigned these
        keys inside the button branch *after* the widgets were already
        created in the same run, which Streamlit forbids.
        """
        if case is None:
            st.session_state.loaded_case = None
            return
        st.session_state.problem_input = case["problem"]
        st.session_state.gold_input = case["gold_answer"]
        st.session_state.candidate_input = case["candidate_solution"]
        st.session_state.loaded_case = idx

    st.button(
        "Load Example / 加载",
        key="load_btn",
        on_click=_load_demo_case,
        args=(selected_case, selected_idx) if selected_case is not None else (None, None),
    )

    # ---- Evaluate -------------------------------------------------------- #
    st.divider()
    evaluate_label = "Solve & Evaluate (live)" if is_mode_b else "Evaluate / 评估"
    if st.button(evaluate_label, type="primary", key="eval_btn"):
        _on_evaluate(is_mode_b, cases)

    # ---- Results --------------------------------------------------------- #
    if st.session_state.get("evaluated") and st.session_state.get("result") is not None:
        _render_results(evidence)

    # ---- Benchmark Evidence (always visible) ----------------------------- #
    _render_benchmark_evidence(evidence)

    # ---- Architecture / Limitations -------------------------------------- #
    _render_method_limitations()

    # ---- Disclaimer ------------------------------------------------------ #
    st.divider()
    st.caption(
        "This is an independent open-source project built for the Rhino-Bird "
        "open-source practice challenge. It is not an official Tencent or "
        "Hunyuan product. Evaluation results should be treated as "
        "model-assisted diagnostics rather than formal mathematical proof "
        "verification."
    )


# --------------------------------------------------------------------------- #
# Evaluate handler
# --------------------------------------------------------------------------- #
def _on_evaluate(is_mode_b: bool, cases: list) -> None:
    problem = (st.session_state.get("problem_input") or "").strip()
    gold = (st.session_state.get("gold_input") or "").strip()
    candidate = (st.session_state.get("candidate_input") or "").strip()

    if not problem:
        st.error("Please provide a Problem (or Load an Example) before evaluating.")
        return

    loaded_idx = st.session_state.get("loaded_case")
    reference = cases[loaded_idx]["reference_evaluation"] if loaded_idx is not None else None

    try:
        if is_mode_b:
            if not live_key_enabled():
                st.warning(
                    "Live TokenHub inference requires HY3_API_KEY.\n"
                    "You can still use the built-in demonstration cases below."
                )
                return
            with st.spinner("Solving with Hy3 and evaluating…"):
                solved = de.solve_problem(problem)
            # Do NOT write to widget-backed session_state keys here. `candidate_input`
            # has no widget in Mode B (safe to store), but `gold_input` IS a widget
            # in Mode B and reassigning it after instantiation raises
            # StreamlitAPIException. The user's gold already lives in session_state
            # via the widget, so leave it untouched.
            st.session_state.candidate_input = solved
            candidate = solved
            result = de.evaluate_live(problem, gold, candidate, problem_id="modeB")
            st.session_state.result = result
            st.session_state.evaluated = True
            st.session_state.partial = False
            st.rerun()
        else:
            if not candidate:
                st.error("Please provide a Candidate Solution (or Load an Example).")
                return
            with st.spinner("Evaluating with evaluator-v1…"):
                result = de.run_evaluation(
                    problem, gold, candidate,
                    reference=reference, problem_id="demo" if reference else "custom",
                )
            partial = (reference is None) and not live_key_enabled()
            st.session_state.result = result
            st.session_state.evaluated = True
            st.session_state.partial = partial
            if partial:
                st.warning(
                    "Step-level Process Judge requires HY3_API_KEY. "
                    "Only the deterministic Final Answer check was performed; "
                    "load a built-in demonstration case to see the full pipeline."
                )
            st.rerun()
    except Exception as exc:  # surface gracefully, never crash the page
        st.error(f"Evaluation failed: {exc}")


# --------------------------------------------------------------------------- #
# Results rendering
# --------------------------------------------------------------------------- #
def _render_results(evidence: dict) -> None:
    result = st.session_state.result
    partial = st.session_state.get("partial", False)

    st.header("Summary Metrics / 核心结果")
    gold_provided = (st.session_state.get("gold_input") or "").strip() != ""

    # Final answer value
    if result.answer_correct:
        ans_val, ans_color = "✅ Correct", "#1a7f37"
    elif gold_provided:
        ans_val, ans_color = "❌ Incorrect", "#cf222e"
    else:
        ans_val, ans_color = "N/A (no gold)", "#666"

    # Process value
    if result.process_correct is True:
        proc_val, proc_color = "✅ Correct", "#1a7f37"
    elif result.process_correct is False:
        proc_val, proc_color = "❌ Incorrect", "#cf222e"
    else:
        proc_val, proc_color = "⚠️ Uncertain", "#bf8700"

    loc_val = result.localization_status or "—"
    loc_color = {"NO_ERROR": "#1a7f37", "LOCATED": "#cf222e", "AMBIGUOUS": "#bf8700"}.get(loc_val, "#333")

    first_err = f"Step {result.first_error_step}" if result.first_error_step else "—"
    err_type = de.error_type_label(result.primary_error_type)

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        _card("Final Answer", ans_val, ans_color)
    with c2:
        _card("Process", proc_val, proc_color)
    with c3:
        _card("Localization", loc_val, loc_color)
    with c4:
        _card("First Error", first_err, "#333")
    with c5:
        _card("Error Type", err_type, "#333" if result.primary_error_type else "#888")

    # CAIR highlight
    if result.correct_answer_invalid_reasoning:
        st.warning("⚠ **CAIR — Correct Answer, Invalid Reasoning detected.** "
                   "The final answer is right, but the step-by-step reasoning contains "
                   "a located error. This is exactly the failure mode final-answer-only "
                   "grading would miss.")

    # Step-by-step
    st.header("Step-by-step Evaluation / 逐步评估")
    if result.step_judgments:
        step_content = {s.step_id: s.content for s in result.steps}
        first_err_step = result.first_confirmed_incorrect_step or result.first_error_step
        header = "| Step | Candidate Reasoning | Status | Evaluation | Conf. |\n|---|---|---|---|---|"
        lines = [header]
        for j in result.step_judgments:
            mark = " **FIRST ERROR**" if (first_err_step and j.step_id == first_err_step) else ""
            reasoning = _escape(step_content.get(j.step_id, ""))
            lines.append(
                f"| {j.step_id} | {reasoning} | {STATUS_EMOJI[j.status]} {j.status}{mark} "
                f"| {_escape(j.reason)} | {j.confidence:.2f} |"
            )
        st.markdown("\n".join(lines))
        st.caption("Only the short, auditable judge reasons are shown — no hidden "
                   "chain-of-thought is generated or displayed.")
    elif partial:
        st.info("Step-level judgments are unavailable without HY3_API_KEY. "
                "Load a built-in demonstration case to view the full step evaluation.")
    else:
        st.info("No explicit steps were detected in the candidate solution.")

    # Error Diagnosis
    st.header("Error Diagnosis / 错误诊断")
    col_d1, col_d2 = st.columns([1, 1])
    with col_d1:
        st.markdown(f"**Localization:** `{result.localization_status or '—'}`")
        st.markdown(f"**First error step:** `{first_err}`")
        st.markdown(f"**Classified root cause:** `{err_type}`")
    with col_d2:
        with st.expander("Error Taxonomy / 错误分类体系", expanded=False):
            for code, desc in TAXONOMY:
                st.markdown(f"**{code}** — {desc}")

    st.divider()


# --------------------------------------------------------------------------- #
# Benchmark Evidence
# --------------------------------------------------------------------------- #
def _render_benchmark_evidence(evidence: dict) -> None:
    st.header("Benchmark Evidence / 基准证据")

    st.subheader("Blind Held-out Evaluation / 盲评保留集")
    ho = evidence["heldout"]
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        _card("Process Error Detection", f"{ho['process_error_detection_rate']*100:.1f}%", "#1a7f37")
    with m2:
        _card("Strict First-error Localization", f"{ho['first_error_localization_accuracy_strict']*100:.1f}%", "#1a7f37")
    with m3:
        _card("Strict Error Classification", f"{ho['error_classification_accuracy_strict']*100:.1f}%", "#bf8700")
    with m4:
        _card("CAIR Detection", f"{ho['cair_detection_rate']*100:.1f}%", "#1a7f37")
    st.caption(f"n = {ho['sample_count']}. Held-out process reference labels are "
               f"multi-pass Hy3 AI-consensus pseudo-gold, not human-annotated gold.")

    st.subheader("Repeatability Study / 可复现性研究")
    rp = evidence["repeatability"]
    r1, r2, r3 = st.columns(3)
    with r1:
        _card("Sample × Runs", f"{rp['sample_count']} × {rp['run_count']}", "#333")
    with r2:
        _card("Process Unanimous", f"{rp['process_correct_unanimous_rate']*100:.0f}%", "#1a7f37")
    with r3:
        _card("Step-status Unanimous", f"{rp['step_status_unanimous_rate']*100:.0f}%", "#1a7f37")
    st.caption("20 cases × 3 independent runs; 100% exact agreement on this subset. "
               "This is a small repeatability study and does not establish determinism "
               "for all inputs.")

    with st.expander("Additional Experiments", expanded=False):
        st.markdown(
            "**External MATH-500 subset:** 90 / 90 final answers were correct in the "
            "sampled run.\n\n"
            "**Caveat:** Public benchmark contamination / pretraining exposure for the "
            "MATH-500 subset **cannot be ruled out**. These numbers are therefore shown "
            "here as supplementary context, not as a headline marketing metric."
        )

    st.divider()


# --------------------------------------------------------------------------- #
# Method / Limitations
# --------------------------------------------------------------------------- #
def _render_method_limitations() -> None:
    st.header("Method / Limitations / 方法与局限")
    st.markdown(
        """
        **Pipeline**
        ```
        Problem / Candidate Solution
                   │
                   ├── Deterministic Answer Checker
                   │
                   └── Hy3 Process Judge
                            ↓
                     Error Locator  (deterministic)
                            ↓
                     Error Classifier
                            ↓
                     EvaluationResult
        ```
        """
    )
    st.markdown(
        "- **Final Answer Check** is fully deterministic (algebraic / numeric equivalence).\n"
        "- **Process Judge** labels each explicit step CORRECT / INCORRECT / UNCERTAIN at temperature 0.\n"
        "- **Error Locator** and **CAIR** are computed deterministically from the step labels; "
        "the LLM never decides `process_correct` directly.\n"
        "- **Error Classifier** assigns a fixed-taxonomy root cause only to the *first* located error.\n"
    )
    st.markdown(
        "**Limitations**\n"
        "- Held-out reference labels are AI-consensus pseudo-gold, not human gold.\n"
        "- Strict error classification (73.9%) is the weakest layer and the main room for improvement.\n"
        "- Repeatability is demonstrated on a small 20-sample subset; it does not prove "
        "deterministic behaviour on all inputs.\n"
        "- Public-benchmark contamination for MATH-500 cannot be excluded."
    )


if __name__ == "__main__":
    main()
