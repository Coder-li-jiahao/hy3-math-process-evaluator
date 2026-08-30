"""demo_engine.py — evaluation orchestration for the Streamlit demo.

This module contains NO streamlit import on purpose, so it can be unit-tested
offline (data loading + evaluator integration) without a Streamlit runtime.

It reuses the FROZEN evaluator-v1 capabilities from ``src.evaluator``:
  - ``build_evaluation_result``   : deterministic step parsing + AnswerChecker
  - ``aggregate_process_correct`` : deterministic process_correct aggregation
  - ``locate_error``              : deterministic first-error localization
  - ``evaluate_candidate``        : full pipeline (live LLM judge needs HY3_API_KEY)

Three evaluation paths are supported:

1. Live (HY3_API_KEY present): call the existing ``evaluate_candidate`` with a
   real ``Hy3Client``. This is the genuine frozen pipeline on arbitrary input.
2. Offline reference (demo case with stored step_judgments, no key): recompute
   the deterministic layer (localization + CAIR) LIVE from the stored step
   judgments using the EXACT same frozen code, and surface the stored
   primary_error_type. This is a replay of the frozen evaluator's reference
   output for a curated showcase case — NOT a fake live inference.
3. Offline answer-only (custom input, no key): run the deterministic
   AnswerChecker only and clearly indicate step-level judging needs HY3_API_KEY.

Nothing here modifies the evaluator algorithm, prompts, or taxonomy.
"""

from __future__ import annotations

import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.solver import build_evaluation_result  # noqa: E402
from src.evaluator.process_judge import aggregate_process_correct  # noqa: E402
from src.evaluator.error_locator import locate_error  # noqa: E402
from src.evaluator.pipeline import evaluate_candidate  # noqa: E402
from src.schemas import StepJudgment, EvaluationResult  # noqa: E402

METRICS_PATH = ROOT / "results" / "heldout_metrics.json"
REPEAT_PATH = ROOT / "results" / "repeatability" / "repeatability_summary.json"
DEMO_PATH = ROOT / "data" / "demo_cases.json"


# --------------------------------------------------------------------------- #
# Key / environment handling — key only ever read from os.environ or st.secrets
# --------------------------------------------------------------------------- #
def api_key_available() -> bool:
    """True only if HY3_API_KEY is present in the environment."""
    return bool(os.getenv("HY3_API_KEY"))


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
def load_demo_cases(path: str | None = None) -> list:
    """Load the curated demonstration cases (not part of the formal benchmark)."""
    p = pathlib.Path(path) if path else DEMO_PATH
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def load_benchmark_evidence() -> dict:
    """Read ONLY the already-frozen benchmark results; never recompute."""
    ev = {}
    with open(METRICS_PATH, "r", encoding="utf-8") as f:
        held = json.load(f)
    ev["heldout"] = {
        "sample_count": held["evaluation_setting"]["sample_count"],
        "reference_annotation_method": held["evaluation_setting"]["reference_annotation_method"],
        "disclaimer": held["evaluation_setting"]["disclaimer"],
        "process_error_detection_rate": held["overall"]["process_error_detection_rate"],
        "first_error_localization_accuracy_strict": held["overall"][
            "first_error_localization_accuracy_strict"
        ],
        "error_classification_accuracy_strict": held["overall"][
            "error_classification_accuracy_strict"
        ],
        "cair_detection_rate": held["overall"]["cair_detection_rate"],
    }
    with open(REPEAT_PATH, "r", encoding="utf-8") as f:
        rep = json.load(f)
    ev["repeatability"] = {
        "sample_count": rep["sample_count"],
        "run_count": rep["run_count"],
        "total_evaluations": rep["total_evaluations"],
        "process_correct_unanimous_rate": rep["process_correct_unanimous_rate"],
        "first_error_step_unanimous_rate": rep["first_error_step_unanimous_rate"],
        "primary_error_type_unanimous_rate": rep["primary_error_type_unanimous_rate"],
        "cair_unanimous_rate": rep["cair_unanimous_rate"],
        "step_status_unanimous_rate": rep["step_status_unanimous_rate"],
        "structure_mismatch_count": rep["structure_mismatch_count"],
        "disagreement_sample_count": rep["disagreement_sample_count"],
        "error_type_flip_count": rep["error_type_flip_count"],
    }
    return ev


# --------------------------------------------------------------------------- #
# Evaluation paths
# --------------------------------------------------------------------------- #
def evaluate_live(
    problem: str,
    gold_answer: str,
    candidate_solution: str,
    problem_id: str | None = None,
) -> EvaluationResult:
    """Full live evaluation via the frozen ``evaluate_candidate`` (needs key)."""
    from src.hy3_client import Hy3Client

    client = Hy3Client()  # reads HY3_API_KEY from environment
    return evaluate_candidate(
        problem,
        gold_answer,
        candidate_solution,
        problem_id=problem_id,
        judge_client=client,
        classifier_client=client,
        classify_error=True,
        save=False,
    )


def evaluate_reference(
    problem: str,
    gold_answer: str,
    candidate_solution: str,
    reference: dict,
    problem_id: str | None = None,
) -> EvaluationResult:
    """Offline path for a demo case.

    Recomputes the deterministic layer (localization + CAIR) LIVE from the
    stored step_judgments using the exact frozen code, and surfaces the stored
    primary_error_type (the LLM classifier cannot run offline). This is a
    replay of the frozen evaluator's reference output, not a fake inference.
    """
    base = build_evaluation_result(
        problem_id=problem_id or "demo",
        problem=problem,
        gold_answer=gold_answer,
        solution_text=candidate_solution,
    )
    judgments = [StepJudgment(**j) for j in reference["step_judgments"]]
    process_correct = aggregate_process_correct(judgments)
    loc = locate_error(judgments)
    cair = bool(base.answer_correct and process_correct is False)
    return base.model_copy(
        update={
            "step_judgments": judgments,
            "process_correct": process_correct,
            "first_error_step": loc.first_error_step,
            "localization_status": loc.status,
            "first_uncertain_step": loc.first_uncertain_step,
            "first_confirmed_incorrect_step": loc.first_confirmed_incorrect_step,
            "primary_error_type": reference.get("primary_error_type"),
            "correct_answer_invalid_reasoning": cair,
        }
    )


def evaluate_answer_only(
    problem: str,
    gold_answer: str,
    candidate_solution: str,
    problem_id: str | None = None,
) -> EvaluationResult:
    """Offline fallback for custom input without a key: AnswerChecker only."""
    return build_evaluation_result(
        problem_id=problem_id or "custom",
        problem=problem,
        gold_answer=gold_answer,
        solution_text=candidate_solution,
    )


def run_evaluation(
    problem: str,
    gold_answer: str,
    candidate_solution: str,
    reference: dict | None = None,
    problem_id: str | None = None,
) -> EvaluationResult:
    """Dispatch to the correct path.

    - ``reference`` provided (demo case) -> offline reference replay
      (deterministic layer recomputed live). Default offline showcase.
    - else if HY3_API_KEY available -> live evaluate_candidate.
    - else -> answer-only fallback (no fake inference).
    """
    if reference is not None:
        return evaluate_reference(
            problem, gold_answer, candidate_solution, reference, problem_id
        )
    if api_key_available():
        try:
            return evaluate_live(problem, gold_answer, candidate_solution, problem_id)
        except Exception:
            # Degrade gracefully if the live call fails for any reason.
            return evaluate_answer_only(
                problem, gold_answer, candidate_solution, problem_id
            )
    return evaluate_answer_only(problem, gold_answer, candidate_solution, problem_id)


def solve_problem(problem: str) -> str:
    """Mode B: call the Hy3 Solver to produce a candidate solution (needs key)."""
    from src.hy3_client import Hy3Client
    from src.solver import Solver

    solver = Solver(client=Hy3Client())
    return solver.solve(problem)


# --------------------------------------------------------------------------- #
# Helpers for the UI
# --------------------------------------------------------------------------- #
ERROR_TYPE_LABELS = {
    "E01_PROBLEM_MISREAD": "Problem Misread",
    "E02_CONDITION_OMISSION": "Condition Omission",
    "E03_CONCEPT_ERROR": "Concept Error",
    "E04_FORMULA_MISUSE": "Formula Misuse",
    "E05_INVALID_INFERENCE": "Invalid Inference",
    "E06_CALCULATION_ERROR": "Calculation Error",
    "E07_LOGIC_GAP": "Logic Gap",
    "E08_CONTRADICTION": "Contradiction",
    "E09_HALLUCINATION": "Hallucination",
    "UNKNOWN": "Unknown",
}


def error_type_label(error_type: str | None) -> str:
    if not error_type:
        return "—"
    return f"{error_type} · {ERROR_TYPE_LABELS.get(error_type, error_type)}"
