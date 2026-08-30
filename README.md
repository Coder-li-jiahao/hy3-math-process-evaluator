# Hy3 Math Process Evaluator

> A step-level reasoning evaluator for mathematical problem solving.
> Beyond final answers: process evaluation, first-error localization,
> error diagnosis and CAIR (correct answer, invalid reasoning) detection.
>
> 不只判断答案是否正确，还判断推理过程在哪里第一次出错，以及错误属于什么类型。

---

## Personal Activity Disclaimer (个人活动作品声明)

> This is an **independent entry** for the **Rhino-Bird Open Source
> Practice — Hy3 LLM Project** (犀牛鸟开源实战) challenge.
> It is **not** an official Tencent / Hunyuan product and has no
> affiliation, endorsement or sponsorship from Tencent.
> All Hy3 / TokenHub references in this repo are used solely as the
> challenge-mandated practice target.

---

## Key Results

All numbers below are **agreement rates against multi-pass Hy3
AI-consensus pseudo-gold**, **not** human-verified accuracy. See the
disclaimer immediately below the table.

| Held-out (n=56) | |
| --- | --- |
| Process Error Detection | **97.8%** |
| Strict First-error Localization | **97.8%** |
| Strict Error Classification | **73.9%** |
| CAIR Detection Recall | **100%** (8/8) |

| Repeatability (n=20 × 3 runs = 60 evaluations) | |
| --- | --- |
| Exact agreement, every tracked field | **100%** |
| Fleiss' κ, process / localization | **1.0** / **1.0** |

![Blind Held-out Evaluation](docs/assets/results/fig1_heldout_main_metrics.png)

> **Reference disclaimer (mandatory, adjacent to numbers).** Held-out
> process labels were produced by a multi-pass Hy3 AI-consensus
> annotation protocol (`annotation_method = AI_CONSENSUS` in
> `data/benchmark/heldout/heldout_ai_gold.jsonl`). They are
> AI-consensus pseudo-gold, not human-annotated gold. All held-out
> numbers above report **agreement with AI-consensus pseudo-gold**.
>
> **Repeatability caveat.** 100% exact agreement was observed on a
> 20-sample, 3-run subset that is skewed toward clear, single-error
> cases. It should not be interpreted as proof of deterministic
> behavior on all possible inputs.

---

## Demo

```bash
streamlit run app.py
```

The Streamlit app ships with **6 built-in demo cases** covering each
error category, a **CAIR** (correct answer, invalid reasoning) example,
and a live **Solve + Evaluate** mode that requires `HY3_API_KEY`. No
fake live inference is produced when the key is absent.

![Interactive Demo](docs/assets/demo/demo.gif)

### Correct answer ≠ correct reasoning

The headline demonstration is **CAIR** — a solution whose final answer is
correct, but whose reasoning contains a located error. In the app, load
the built-in **"Correct Final Answer + Invalid Reasoning (CAIR)"** case
(the interior-angles-of-a-triangle example): the five core cards show
`Final Answer ✅ correct`, `Process ❌ incorrect`, `Localization LOCATED`,
`First Error Step 2`, `Error Type E05 · Invalid Inference`, and the red
**CAIR** banner warns *Correct Answer, Invalid Reasoning*.

![CAIR Demo](docs/assets/demo/cair_demo.png)

### Step-level diagnosis

Every step is judged `CORRECT / INCORRECT / UNCERTAIN` and the first
confirmed error is flagged in the step table, so the exact point of
failure is auditable.

![Step-level Evaluation](docs/assets/demo/step_evaluation.png)

### Full Demo Video

> **Demo video pending.** The final `demo.mp4` recording has not yet been
> added to `docs/assets/demo/`. Once it is supplied, the walkthrough video
> can be linked here. The interactive GIF and the three real screenshots
> above already demonstrate the full CAIR flow.

The full demo video script is at
[`docs/demo_video_script_final.md`](docs/demo_video_script_final.md),
and the capture workflow for screenshots / GIF is documented in
[`docs/demo_capture_guide.md`](docs/demo_capture_guide.md).

---

## Why Process Evaluation?

A correct final answer is **not** a guarantee of correct reasoning.
Consider the following case (one of the built-in demos):

| Card | Value |
| --- | --- |
| Final Answer | ✅ correct (the sum *is* 180°) |
| Process | ❌ incorrect |
| Localization | `LOCATED` |
| First Error | Step 2 |
| Error Type | **E05 · Invalid Inference** |
| **CAIR** | **True ⚠** — correct answer, invalid reasoning |

The model's *conclusion* happened to be right, but the *reasoning step
that produced it* is invalid. Final-answer-only evaluation cannot see
this; CAIR is the project name for exactly this failure mode.

---

## Features

- **Deterministic Final-Answer Checker** — integers, decimals with
  tolerance, fractions, algebraic equivalences via SymPy, unordered
  multisets, π coefficients, matrices, short word matches. Never
  uses a generic substring match.
- **Step-level Process Judge** — per-step `CORRECT / INCORRECT /
  UNCERTAIN`; T=0; explicit `process_correct` aggregation.
- **Deterministic Error Locator** — `NO_ERROR` / `LOCATED` /
  `AMBIGUOUS` with an explicit AMBIGUOUS rule (no silent guessing
  when an UNCERTAIN precedes the first INCORRECT).
- **Frozen Error Classifier** — only the `first_error_step` is
  classified along a fixed 9-class taxonomy + `UNKNOWN`. No
  self-invented labels.
- **CAIR detection** — `correct_answer_invalid_reasoning` is a
  deterministic combination, never LLM-derived.
- **Streamlit Demo** — load 6 curated showcase cases or run a
  full live evaluation.
- **Full reproducibility** — frozen prompts, frozen
  `evaluator-v1-benchmark`, all numeric claims are produced by
  scripts in this repo reading the frozen result files.

---

## System Architecture

```mermaid
flowchart TD
    A[Problem<br/>+ Candidate Solution] --> B[Deterministic<br/>Final Answer Checker]
    A --> C[Hy3 Process Judge<br/>per step T=0]
    C --> D[step_judgments]
    B --> E[answer_correct]
    D --> F[Error Locator<br/>deterministic]
    E --> G[CAIR Detector<br/>answer_correct and not process_correct]
    F --> H[first_error_step<br/>localization_status]
    H --> I[Error Classifier<br/>only if LOCATED]
    I --> J[primary_error_type]
    F --> K[EvaluationResult]
    E --> K
    G --> K
    J --> K
```

`evaluate_candidate()` exposes the full pipeline as a single Python
call:

```python
from src.evaluator.pipeline import evaluate_candidate
result = evaluate_candidate(
    problem="…",
    gold_answer="…",
    candidate_solution="Step 1: …\nStep 2: …\nFinal Answer: …",
    difficulty="Medium",
    domain="algebra",
)
result.process_correct          # True / False / None
result.localization_status      # NO_ERROR / LOCATED / AMBIGUOUS
result.first_error_step         # int | None
result.primary_error_type       # E01..E09 | UNKNOWN | None
result.correct_answer_invalid_reasoning  # bool
```

---

## Quick Start

```bash
git clone https://github.com/Coder-li-jiahao/hy3-math-process-evaluator.git
cd hy3-math-process-evaluator
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Windows (Git Bash)
source .venv/Scripts/activate
# Unix
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

- The **built-in demo cases** work without an API key.
- The **live Solve + Evaluate** mode requires `HY3_API_KEY`. Copy
  `.env.example` to `.env` and fill it in. The key is read only from
  environment variables / Streamlit secrets — never hard-coded, logged
  or saved to disk.

---

## Streamlit Demo

The `app.py` application is a thin UI on top of the frozen evaluator.
It supports two modes:

| Mode | What it does | API key needed? |
| --- | --- | --- |
| **A · Evaluate existing solution** | Parse a candidate, run the full `evaluator-v1` pipeline, render the five result cards + step table. | Optional (only for live re-judging of custom inputs). |
| **B · Solve + Evaluate** | Hy3 generates a step-by-step solution, then `evaluator-v1` judges it. | **Yes** (`HY3_API_KEY`). |

If the API key is absent, the app clearly states that live TokenHub
inference is unavailable and falls back to the built-in demo cases.
**No fake live inference is ever produced.**

![Main Demo](docs/assets/demo/main_demo.png)

See the [Demo](#demo) section for the interactive GIF and the CAIR /
step-level screenshots.

The six built-in cases (`data/demo_cases.json`) cover:

1. correct answer + correct reasoning (`NO_ERROR`)
2. wrong answer + calculation error (`E06`)
3. correct answer + invalid reasoning (CAIR, `E05`)
4. formula misuse (`E04`)
5. condition omission (`E02`)
6. logic gap (`E07`)

The Demo page also shows the official held-out and repeatability
results, the error taxonomy, an architecture diagram, a small demo
case walkthrough and the project-level disclaimer.

---

## Evaluation Pipeline

```
Step Parser        (src/solver.py, deterministic)
        │
        ▼
Final Answer Checker   (src/evaluator/answer_checker.py, deterministic)
        │
        ▼
Process Judge          (src/evaluator/process_judge.py, LLM T=0)
        │  step_judgments
        ▼
Error Locator          (src/evaluator/error_locator.py, deterministic)
        │  first_error_step + localization_status
        ▼
Error Classifier       (src/evaluator/error_classifier.py, LLM T=0)
        │  primary_error_type (only if LOCATED)
        ▼
CAIR detector          (deterministic combination)
        ▼
EvaluationResult
```

The same `evaluate_candidate()` entry point is used by the Streamlit
Demo and by the offline test scripts; the evaluator is **not** re-
implemented in the UI.

---

## Error Taxonomy

| Code | Label | One-line definition |
| --- | --- | --- |
| E01 | Problem Misread | The problem statement itself was misread or misunderstood. |
| E02 | Condition Omission | A problem-given condition that constrains the answer was dropped. |
| E03 | Concept Error | The underlying mathematical concept / definition / theorem is wrong. |
| E04 | Formula Misuse | The right situation for the formula was not met, or the wrong formula was selected. |
| E05 | Invalid Inference | The step's conclusion does not follow from prior steps. |
| E06 | Calculation Error | Arithmetic / algebraic slip (the method is right; the number is wrong). |
| E07 | Logic Gap | A non-trivial intermediate step is missing. |
| E08 | Contradiction | The step contradicts an earlier established fact or the problem statement. |
| E09 | Hallucination | A fact / number / theorem was fabricated. |
| UNKNOWN | Unknown | Insufficient evidence; never force a label. |

Full definitions, decision rules and examples:
[`docs/error_taxonomy.md`](docs/error_taxonomy.md).

---

## Benchmark Design

Three benchmarks answer three different questions. They are **not
interchangeable**.

| Benchmark | Size | Source | What it measures |
| --- | --- | --- | --- |
| **Held-out (Phase 3.6)** | 56 | Project-internal held-out | Evaluator **agreement with AI-consensus pseudo-gold** (process detection, localization, classification, CAIR). |
| **Synthetic capability (Phase 3.7)** | 90 | Project-authored | Hy3 **model solving capability** on a controlled, internally consistent problem set. |
| **External MATH-500 (Phase 3.7B)** | 90 | `HuggingFaceH4/MATH-500`, seed=42 | Hy3 **model solving capability** on a public benchmark. |
| **Repeatability subset (Phase 3.8)** | 20 × 3 = 60 | Subset of held-out, 3 isolated runs | **Evaluator stability** under repeated independent invocations. |

Detailed construction and audit:
[`docs/experiment_report.md`](docs/experiment_report.md).

---

## Blind Held-out Results

| Metric | Value |
| --- | --- |
| Sample count | 56 |
| Process error detection rate | 97.8% |
| Strict first-error localization | 97.8% |
| Strict error classification | 73.9% |
| Macro error-type F1 | 63.0% |
| CAIR detection recall | 100% (8/8) |
| Clean false-positive rate | 10.0% |
| Ambiguous rate | 0.0% |

![Blind Held-out Evaluation](docs/assets/results/fig1_heldout_main_metrics.png)

Full numbers, per-difficulty and per-error-type breakdowns are in
`results/heldout_metrics.json`, `results/heldout_by_difficulty.csv`,
`results/heldout_by_error_type.csv` and `results/error_type_confusion.csv`.
The full failure analysis is in `results/heldout_failure_cases.md` and
[`docs/experiment_report.md`](docs/experiment_report.md) §10.

---

## Difficulty Analysis

| Difficulty | n | Process accuracy | Localization (strict) | Classification (strict) | CAIR detection |
| --- | --- | --- | --- | --- | --- |
| Easy | 16 | 100.0% | 100.0% | 90.9% | n/a |
| Medium | 24 | 91.7% | 94.7% | 52.6% | 100% (2/2) |
| Hard | 16 | 100.0% | 100.0% | 87.5% | 100% (6/6) |

![Held-out Performance by Difficulty](docs/assets/results/fig2_heldout_by_difficulty.png)

The Medium-difficulty classification dip (52.6%) is the single
largest performance gap in the study. Easy and Hard problems tend
to be either trivially categorical (E04, E09) or trivially correct;
Medium is where adjacent error labels (E03 / E05 / E08, E06 / E07)
are easy to confuse.

---

## Failure Analysis

The 13 mismatches fall into two clusters.

1. **Classification drift (11/13)** — gold and predicted agree on
   process and on which step first failed, but disagree on the error
   label. The dominant confusion is E08 (Contradiction) being
   predicted as E05 / E06. See
   `docs/assets/results/fig3_error_type_performance.png` and
   `fig4_error_type_confusion.png`.
2. **Boundary errors (2/13)** — one `FALSE_NEGATIVE + LOCALIZATION_ERROR`
   (ho003, clean solution scored as `NO_ERROR` while gold said step 2
   E01) and one `FALSE_POSITIVE + CAIR_FALSE_POSITIVE` (ho020, an
   error was raised that gold did not raise).

Three representative failure cases are in
`results/heldout_failure_cases.md`. The bottom line is:

> Process detection and first-error localization are strong.
> **Error classification is the remaining bottleneck.**

---

## Repeatability Study

| Field | Unanimous rate |
| --- | --- |
| `answer_correct` | 100% (20/20) |
| `process_correct` | 100% (20/20) |
| `localization_status` | 100% (20/20) |
| `first_error_step` | 100% (20/20) |
| `primary_error_type` | 100% (20/20) |
| `correct_answer_invalid_reasoning` | 100% (20/20) |
| `step_status` (aligned) | 100% (60/60) |
| Fleiss' κ, process / localization | 1.0 / 1.0 |
| Disagreement samples | 0 |
| Error-type flips | 0 |

![Repeatability](docs/assets/results/fig5_repeatability.png)

Three independent runs, each in a physically isolated workspace
(`consistency_run{1,2,3}_workspace/`) with byte-identical frozen
prompts (SHA-256 verified at clone time), produced identical 60
evaluations. The full per-pair, per-difficulty agreement matrix is
in `results/repeatability/repeatability_pairwise.csv` and
`results/repeatability/repeatability_by_difficulty.csv`.

The caveat is honest: this is a small, single-error-skewed subset,
not a proof of determinism on all possible inputs. The full caveats
are in [`docs/experiment_report.md`](docs/experiment_report.md) §11.

---

## Additional Model Capability Experiments

| Benchmark | n | Final-answer accuracy | Process correct | CAIR rate |
| --- | --- | --- | --- | --- |
| Synthetic (Phase 3.7) | 90 | 100% | 100% | 0% |
| External MATH-500 (Phase 3.7B) | 90 | 100% | 100% | 0% |

![Synthetic vs External](docs/assets/results/fig6_synthetic_vs_external.png)

> **MATH-500 caveat (mandatory, kept here, not on the front page).**
> Public benchmark contamination / pretraining exposure **cannot** be
> ruled out. The integrity audit could not strictly prove solver-input
> isolation from independent API transcripts
> (`solver_input_isolation_proven = false` in
> `results/external_math500_integrity_audit.json`). The 100% number
> is best read as a positive signal that Hy3 can produce well-formed
> step solutions on this subset, **not** an unbiased capability
> estimate. The synthetic benchmark is a pipeline-consistency check,
> not a capability estimate, since the model authored and solved the
> same problem set.

---

## Project Structure

```
hy3-math-process-evaluator/
├── app.py                      # Streamlit demo (Mode A & Mode B)
├── demo_engine.py              # Streamlit-free orchestration layer
├── gen_candidates.py           # CLI for generating candidate solutions
├── requirements.txt            # openai, sympy, pydantic, python-dotenv, streamlit, matplotlib
├── .env.example                # environment variable template
├── LICENSE                     # MIT
├── src/
│   ├── hy3_client.py           # OpenAI-compatible TokenHub client
│   ├── solver.py               # Step parser + evaluate() entry
│   ├── schemas.py              # SolutionStep / StepJudgment / EvaluationResult
│   └── evaluator/
│       ├── answer_checker.py   # deterministic final-answer check
│       ├── process_judge.py    # LLM-based per-step judge
│       ├── error_locator.py    # deterministic first-error localization
│       ├── error_classifier.py # LLM-based error-type classification
│       ├── pipeline.py         # evaluate() / evaluate_candidate()
│       └── metrics.py          # strict / coverage / on-located triad
├── prompts/
│   ├── solve_math.txt
│   ├── process_judge.txt
│   └── error_classifier.txt
├── data/
│   ├── sample_problems.txt
│   ├── demo_cases.json         # 6 built-in Streamlit showcase cases
│   ├── benchmark/
│   │   ├── evaluator_validation.jsonl
│   │   ├── model_benchmark.jsonl
│   │   └── heldout/            # 56-sample blind held-out
│   │       ├── heldout_ai_gold.jsonl
│   │       └── heldout_blind.jsonl
│   ├── model_benchmark/        # 90 synthetic capability problems
│   └── model_benchmark_external/  # 90 MATH-500 capability problems
├── results/                    # frozen result files (all official numbers)
│   ├── heldout_metrics.json
│   ├── heldout_by_difficulty.csv
│   ├── heldout_by_error_type.csv
│   ├── error_type_confusion.csv
│   ├── heldout_mismatches.csv
│   ├── heldout_failure_cases.md
│   ├── model_benchmark_summary.json
│   ├── external_math500_summary.json
│   ├── external_math500_by_difficulty.csv
│   ├── external_math500_integrity_audit.json
│   ├── synthetic_vs_external_benchmark.csv
│   └── repeatability/
│       ├── consistency_run{1,2,3}.jsonl
│       ├── repeatability_summary.json
│       ├── repeatability_pairwise.csv
│       ├── repeatability_by_difficulty.csv
│       ├── repeatability_disagreements.csv
│       └── repeatability_error_type_flips.csv
├── scripts/
│   ├── smoke_test.py
│   ├── test_answer_checker.py
│   ├── test_process_judge.py
│   ├── test_error_locator.py
│   ├── test_error_classifier.py
│   ├── test_pipeline.py
│   ├── test_benchmark.py
│   ├── test_demo_offline.py
│   ├── make_figures.py         # regenerates all PNGs from frozen files
│   ├── check_readme_links.py   # audit all README / docs links & images
│   ├── run_model_benchmark.py
│   ├── run_evaluator_validation.py
│   └── calc_metrics.py
└── docs/
    ├── experiment_report.md    # full 16-section experimental report
    ├── error_taxonomy.md       # bilingual quick ref + detailed spec
    ├── demo_video_script.md    # ~2-minute demo video script (draft)
    ├── demo_video_script_final.md  # 120-s final recording script
    ├── demo_capture_guide.md   # how to capture real demo screenshots / GIF
    ├── release_notes_v1.0.md   # v1.0 release notes
    ├── final_submission_checklist.md  # v1.0 submission checklist
    ├── benchmark_protocol.md
    ├── blind_evaluation_protocol.md
    └── human_annotation_guide.md
    └── assets/
        ├── results/            # 6 generated PNGs (Phase 5)
    └── demo/
        ├── demo.mp4        # real CAIR demo recording (PENDING — not yet in repo)
        ├── demo.gif        # real demo GIF (Phase 6B; regenerate from demo.mp4 pending)
        ├── main_demo.png   # real Streamlit main UI screenshot
        ├── cair_demo.png   # real CAIR result-card + banner screenshot
        └── step_evaluation.png  # real step-level diagnosis screenshot
```

---

## Reproducibility

- The held-out experiment, the synthetic capability experiment, the
  external MATH-500 experiment, and the 3-run repeatability
  experiment are all in `results/` as immutable JSON / CSV / MD
  files. Every numeric claim on the front page is traceable to one
  of these files.
- The figure script `scripts/make_figures.py` re-generates all six
  PNGs in `docs/assets/results/` from the frozen files. No figure
  hand-types a number.
- The `evaluator-v1-benchmark` configuration, the prompts
  (`prompts/*.txt`) and the error taxonomy (`docs/error_taxonomy.md`)
  are frozen. Modifying them invalidates the held-out numbers.
- Run the offline tests (no API key required):

  ```bash
  python scripts/test_demo_offline.py
  python scripts/test_answer_checker.py
  python scripts/test_process_judge.py
  python scripts/test_error_locator.py
  python scripts/test_error_classifier.py
  python scripts/test_pipeline.py
  python scripts/test_benchmark.py
  ```

---

## Limitations

The following are documented limitations of the entire project, **not
just one phase**. None of them are hidden.

1. **AI-consensus pseudo-gold is not human gold.** All 56 held-out
   process labels were produced by Hy3 itself. Both the gold-labelling
   model and the evaluator model are Hy3 — a known same-model bias.
2. **Small held-out set (n = 56).** Confidence intervals are wide. The
   Medium-difficulty classification score (52.6%) is based on 19
   errors and should be re-estimated on a larger pool.
3. **Repeatability subset is small and skewed (20 × 3).** All three
   runs were 100% in agreement, but the subset over-represents clean
   single-error cases.
4. **E08 Contradiction is a weakness** (25% recall). Three of four
   gold-E08 cases were predicted as E05 or E06.
5. **Public MATH-500 contamination cannot be ruled out.** The 100%
   external number is not an unbiased capability estimate.
6. **MATH-500 solver-input isolation could not be proven from an
   independent API transcript.** The integrity audit cannot rule out
   implementation-level metadata leaking into the solver prompt.
7. **AnswerChecker is deterministic but not semantically complete.**
   It supports integers, decimals (with tolerance), simple fractions,
   algebraic equivalences via SymPy, unordered multisets, π
   coefficients, matrices and short word matches. It does not handle
   free-text claims beyond direct lexical matching and is known to
   produce false positives on natural-language answers (e.g.
   interpreting "All A are B" and "All B are A" as equivalent under
   product-of-symbols form).
8. **No formal mathematical proof verification.** The evaluator judges
   what the model wrote, not whether the underlying math is true.
9. **Evaluation results are model-assisted diagnostics, not formal
   verification.**

---

## Disclaimer

This is an independent open-source project built for the Rhino-Bird
open-source practice challenge. It is **not** an official Tencent or
Hunyuan product. Evaluation results should be treated as
**model-assisted diagnostics** rather than formal mathematical
proof verification.

---

## License

[MIT](LICENSE) © 2026 愚者
