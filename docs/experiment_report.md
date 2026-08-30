# Experimental Report

> Companion document to the README. Detailed experimental design, raw
> numbers and failure-mode analysis. All numbers in this report come
> directly from the frozen result files under `results/`. No metric is
> hand-typed.
>
> **Three experiments answer three different questions.** They must not
> be mixed up.
>
> | Phase | Question | Unit of analysis | What is measured |
> | --- | --- | --- | --- |
> | **3.6** | Is `evaluator-v1` effective? | 56 held-out candidate solutions | **Agreement with AI-consensus pseudo-gold** for process detection, first-error localization and error classification |
> | **3.7 / 3.7B** | Is Hy3 a competent solver? | 90 + 90 = 180 problems | **Model solving capability** (final-answer accuracy and process correctness on two benchmarks) |
> | **3.8** | Is `evaluator-v1` stable? | 20 candidates × 3 isolated runs | **Three-run exact-agreement** of all evaluator outputs |
>
> An evaluator can be effective (3.6) while a model happens to be perfect
> on a benchmark (3.7) — those facts do not validate each other.

---

## 1. Research Question

A correct final answer is **not** a guarantee of correct reasoning. This
project investigates whether large-language-model mathematical reasoning
can be evaluated **beyond** final-answer accuracy, by:

1. **Detecting** whether a per-step solution is correct in its reasoning
   (process-level evaluation);
2. **Localizing** the first step where reasoning breaks;
3. **Classifying** the root cause of that first error along a fixed
   taxonomy;
4. **Flagging** the case in which the final answer is correct but
   arrived at by invalid reasoning (**CAIR** = correct answer, invalid
   reasoning);
5. **Quantifying** whether the evaluator itself is repeatable and
   reproducible across independent invocations.

The system evaluated here is `evaluator-v1-benchmark`, an LLM-based
process judge plus a deterministic final-answer checker, error locator
and CAIR computer. The model judged is the WorkBuddy-Hy3
(`hy3`) chat model accessed via the TokenHub-compatible OpenAI API.

---

## 2. Evaluator Design

`evaluator-v1-benchmark` is a five-stage pipeline. Every stage is fixed
and was not modified after the 56-sample held-out was revealed.

| Stage | Module | Determinism | Backbone |
| --- | --- | --- | --- |
| Step Parser | `src/solver.py::parse_solution` | deterministic | regex-based |
| Final Answer Checker | `src/evaluator/answer_checker.py` | deterministic | SymPy, numeric tolerance, multiset and matrix matching |
| Process Judge | `src/evaluator/process_judge.py` | LLM, T=0.0 | per-step `CORRECT / INCORRECT / UNCERTAIN` |
| Error Locator | `src/evaluator/error_locator.py` | deterministic | consumes step judgments, three states |
| Error Classifier | `src/evaluator/error_classifier.py` | LLM, T=0.0 | classifies only the `first_error_step` root cause |

Two aggregation rules are non-LLM and cannot be moved by the LLM:

- `process_correct` = AND of step statuses; `null` only if all
  judgments are `UNCERTAIN`;
- `correct_answer_invalid_reasoning` (CAIR) =
  `answer_correct ∧ ¬process_correct`.

The system entry point `evaluate_candidate(problem, gold_answer,
candidate_solution, difficulty, domain)` reuses the same sub-linkage
as `evaluate()`; it does **not** call the Hy3 solver, making evaluator
verification possible without a live API.

---

## 3. Error Taxonomy

A fixed nine-class taxonomy plus an `UNKNOWN` placeholder is used. The
taxonomy is part of the frozen prompt (`prompts/error_classifier.txt`)
and the public specification (`docs/error_taxonomy.md`).

| Code | Label | One-line definition |
| --- | --- | --- |
| E01 | Problem Misread | The problem statement itself was misread or misunderstood. |
| E02 | Condition Omission | A problem-given condition that constrains the answer was dropped. |
| E03 | Concept Error | The underlying mathematical concept / definition / theorem is wrong. |
| E04 | Formula Misuse | The right situation for the formula was not met, or the wrong formula was selected. |
| E05 | Invalid Inference | The step's conclusion does not follow from prior steps (logical gap). |
| E06 | Calculation Error | Arithmetic / algebraic slip (the method is right; the number is wrong). |
| E07 | Logic Gap | A non-trivial intermediate step is missing. |
| E08 | Contradiction | The step contradicts an earlier established fact or the problem statement. |
| E09 | Hallucination | A fact / number / theorem was fabricated. |
| UNKNOWN | Unknown | Insufficient evidence; never force a label. |

Classifier prompts forbid the model from inventing labels and forbid
classifying secondary errors caused by an earlier wrong step.

---

## 4. Benchmark Construction

Three benchmarks are used, with very different roles.

### 4.1 Held-out benchmark (Phase 3.6) — measures **evaluator**

- 56 candidate solutions total (4 batches × 14).
- Each item carries `{id, problem, gold_answer, candidate_solution,
  difficulty, domain}` for the blind evaluator and a parallel
  `{gold_process_correct, gold_localization_status,
  gold_first_error_step, gold_error_type, gold_cair, …}` set of
  AI-consensus labels for scoring.
- Difficulty mix: Easy 16, Medium 24, Hard 16.
- The `heldout_blind.jsonl` file that the evaluator saw contains **no**
  gold-* fields, no construction metadata and no `gold_*` leakage.

### 4.2 Synthetic model benchmark (Phase 3.7) — measures **model**

- 90 problems, 30 / 30 / 30 across Easy / Medium / Hard.
- Source: synthetic, authored independently of any public benchmark.
- Used to validate that the same model is able to produce well-formed
  step-by-step solutions before external benchmarking.

### 4.3 External MATH-500 capability subset (Phase 3.7B) — measures **model**

- 90 problems sampled from `HuggingFaceH4/MATH-500` with
  `seed=42`, 30 / 30 / 30 by mapped difficulty (MATH level 1-2 → Easy,
  3-4 → Medium, 5 → Hard).
- Public benchmark; **contamination and pretraining exposure cannot
  be ruled out.** This is explicitly logged in
  `results/external_math500_summary.json` and the integrity audit.

---

## 5. AI-consensus Annotation Protocol

The 56 held-out process labels were produced by a **multi-pass Hy3
AI-consensus annotation** protocol, **not** human annotation. Every
item carries `annotation_method = AI_CONSENSUS` and the following
consensus metadata in `heldout_ai_gold.jsonl`:

- Three independent Hy3 annotation passes
  (`pass_a` / `pass_b` / `pass_c`):
  strict reviewer / independent second reviewer / skeptical reviewer.
- A consensus status:
  `UNANIMOUS` (3-of-3) or `MAJORITY_CONFIRMED` (2-of-3) or
  `LOW_CONSENSUS` (escalated to an adjudicator).
- An `adjudicator_reason` for every label that does not reach
  UNANIMOUS.
- An `agreement_count` integer 1–3.

The 56-item split: UNANIMOUS = 47, MAJORITY_CONFIRMED = 8,
LOW_CONSENSUS = 1. Every `gold_*` label in the released
`heldout_ai_gold.jsonl` is the post-consensus label. **No label is
labeled `HUMAN_CONFIRMED` or `human_gold`** — these terms are forbidden
in the project documentation.

Implication: all numbers below are **agreement rates with AI-consensus
pseudo-gold**, not human-verified accuracy. This is the only honest
framing for the held-out evaluation.

---

## 6. Blind Evaluation Protocol

The held-out experiment follows a strict reveal protocol.

1. The 56 blind inputs are written to
   `data/benchmark/heldout/heldout_blind.jsonl` containing exactly six
   fields.
2. The evaluator is run on the blind inputs by an out-of-loop process
   that has no access to `gold_*` labels.
3. The resulting `heldout_predictions.jsonl` is byte-frozen and signed
   with a SHA-256.
4. Predictions are joined to AI-consensus labels **only after** the
   prediction file is frozen, and joined by `id` (not array position).
5. A mismatch report is generated without re-running either the
   evaluator or the annotation passes.

No parameter of `evaluator-v1-benchmark` was adjusted based on the
reveal.

---

## 7. Main Held-out Results

Source: `results/heldout_metrics.json`, `results/heldout_by_difficulty.csv`,
`results/heldout_by_error_type.csv`, `results/error_type_confusion.csv`.

| Metric | Value | 95% CI? |
| --- | --- | --- |
| Sample count | 56 | — |
| **Process error detection rate** | **97.8%** | (45/46 process-false detected) |
| Process accuracy | 96.4% | (10 process-true / 56) |
| **Strict first-error localization** | **97.8%** | strict = exact step match |
| Localization on-located | 100.0% | — |
| **Strict error classification** | **73.9%** | AMBIGUOUS counted as wrong |
| Classification on-classified | 75.6% | — |
| **CAIR detection rate** | **100%** | 8/8 gold CAIR recalled |
| Clean false-positive rate | 10.0% | 1 / 10 clean samples |
| Macro error-type F1 | 63.0% | (weighted across E01–E09) |
| Ambiguous rate | 0.0% | no predictions went AMBIGUOUS |

![Blind Held-out Evaluation](assets/results/fig1_heldout_main_metrics.png)

The headline interpretation: **process error detection and first-error
localization are strong (≈ 97.8%)** while **fine-grained root-cause
classification is the bottleneck (73.9% strict / 63% macro-F1)**. CAIR
is perfectly recalled on this subset.

---

## 8. Difficulty Analysis

| Difficulty | n | Process accuracy | Localization (strict) | Classification (strict) | CAIR detection |
| --- | --- | --- | --- | --- | --- |
| Easy | 16 | 100.0% | 100.0% | 90.9% | n/a (no gold CAIR) |
| Medium | 24 | 91.7% | 94.7% | **52.6%** | 100% (2/2) |
| Hard | 16 | 100.0% | 100.0% | 87.5% | 100% (6/6) |

![Held-out Performance by Difficulty](assets/results/fig2_heldout_by_difficulty.png)

The classification dip on **Medium** problems is the single largest
performance gap in the study (52.6% vs 87.5–90.9% on the other
difficulties). On Easy and Hard, errors tend to be either trivially
categorical (formula misuse, hallucination) or trivially absent
(perfect solutions). Medium problems are where two adjacent error
labels (e.g. E05 ↔ E03, E08 ↔ E06) are easy to confuse, which directly
drives classification noise.

---

## 9. Error-type Analysis

Per-error-type classification accuracy (gold error type → predicted
error type):

| Error type | n | Process detection | Localization (strict) | Classification |
| --- | --- | --- | --- | --- |
| E01 Problem Misread | 5 | 80% | 80% | 60% |
| E02 Condition Omission | 5 | 100% | 100% | 80% |
| E03 Concept Error | 5 | 100% | 100% | 60% |
| E04 Formula Misuse | 9 | 100% | 100% | **100%** |
| E05 Invalid Inference | 5 | 100% | 100% | 60% |
| E06 Calculation Error | 2 | 100% | 100% | 100% |
| E07 Logic Gap | 4 | 100% | 100% | 75% |
| E08 Contradiction | 4 | 100% | 100% | **25%** |
| E09 Hallucination | 6 | 100% | 100% | 100% |
| UNKNOWN | 1 | 100% | 100% | 0% (always predicted as a known class) |

![Error Type Classification Accuracy](assets/results/fig3_error_type_performance.png)

The error-type confusion matrix:

![Error Type Confusion Matrix](assets/results/fig4_error_type_confusion.png)

The E08 row is the most informative one: three of four gold-E08 cases
were mislabeled as E05 (Invalid Inference) or E06 (Calculation Error).
**E08 is systematically confused with E05 / E06.** The matrix shows
no E04↔E05, E01↔E05, or E03↔E04 confusion pair, but a confirmed
E06↔E07 pair (1 case, ho051).

---

## 10. Failure Analysis

The 13 mismatches break down as:

- 11 × `CLASSIFICATION_ERROR` (gold ↔ predicted label differs but
  step-level / process verdict matches)
- 1 × `FALSE_NEGATIVE` + `LOCALIZATION_ERROR` (ho003 — clean solution
  was scored as `NO_ERROR` when gold said `LOCATED` step 2 with E01)
- 1 × `FALSE_POSITIVE` + `CAIR_FALSE_POSITIVE` (ho020 — predicted an
  error that gold called clean, and consequently raised a CAIR flag
  the gold did not raise)
- 0 × AMBIGUOUS

Three representative failure modes are documented in
`results/heldout_failure_cases.md`:

| Case | Gold | Predicted | Pattern |
| --- | --- | --- | --- |
| `ho011` (CAIR) | E03 (concept) | E05 (invalid inference) | Step-2 reasoning "terms→0 so series converges" is wrong, but the series *does* converge; gold=CAIR, pred=CAIR, but the label differs. |
| `ho025` (E05/E03) | E05 | E03 | `f(3)+f(4)=f(3+4)` is read by gold as an invalid inference and by the evaluator as a concept error. |
| `ho039` (E08/E06) | E08 (contradiction) | E06 (calculation) | The candidate writes `5+2=9`, which the gold labels as a self-contradiction and the evaluator as a calculation slip. |

The dominant failure pattern is **misclassification between adjacent
error labels** (E03 / E05 / E08, and E06 / E07). Process detection and
first-error localization rarely fail; **classification is the
remaining bottleneck.**

---

## 11. Repeatability Study (Phase 3.8)

Three independent runs were performed on the same 20-sample subset
(6 Easy / 8 Medium / 6 Hard, seed=42). Each run was executed in a
physically isolated workspace
(`consistency_run{1,2,3}_workspace/`) with byte-identical frozen
prompts (SHA-256 verified at clone time) and without cross-run
visibility.

| Field | Unanimous rate | n |
| --- | --- | --- |
| `answer_correct` | 100% | 20/20 |
| `process_correct` | 100% | 20/20 |
| `localization_status` | 100% | 20/20 |
| `first_error_step` | 100% | 20/20 |
| `primary_error_type` | 100% | 20/20 |
| `correct_answer_invalid_reasoning` | 100% | 20/20 |
| `step_status` (aligned steps) | 100% | 60/60 |

![Repeatability](assets/results/fig5_repeatability.png)

Fleiss' κ = **1.0** for both `process_correct` and
`localization_status`. Both κ's are well-defined
(`expected_agreement ≈ 0.905 < 1.0`) so the 1.0 is the genuine
computed value and is **not** a forced assignment for a degenerate
distribution. Disagreement samples = 0; error-type flip count = 0;
step-structure mismatch = 0. The pairwise agreement matrix
(`results/repeatability/repeatability_pairwise.csv`) is uniformly 100%
on all six tracked fields.

**This is a small 20-sample subset that is skewed toward clear,
single-error cases.** The result establishes *consistency under this
protocol* but is not proof of determinism for all possible inputs.

---

## 12. Synthetic Capability Sanity Check (Phase 3.7)

| Metric | Value |
| --- | --- |
| Sample count | 90 (30/30/30) |
| Final-answer accuracy | 100% |
| Process correct rate | 100% |
| CAIR rate | 0.0% |
| Average step count | 2.27 |

This is a **pipeline validation**, not a capability estimate. The
benchmark and the model live in the same system, so a perfect score
is expected if the pipeline is consistent with itself. It confirms
that the Hy3 chat model can produce well-formed step-by-step
solutions and that the deterministic AnswerChecker agrees with the
gold on every problem. The corresponding figure is shown in
section 13 alongside the external benchmark.

---

## 13. External MATH-500 Experiment (Phase 3.7B)

| Metric | Value |
| --- | --- |
| Sample count | 90 (30/30/30) |
| Final-answer accuracy | 100% |
| Process correct rate | 100% |
| CAIR rate | 0.0% |
| Average step count | 2.66 |
| Domain coverage | 7 (algebra, geometry, precalculus, intermediate algebra, prealgebra, counting & probability, number theory) |

![Synthetic vs External](assets/results/fig6_synthetic_vs_external.png)

### Credibility caveats (must not be omitted)

1. **Public benchmark contamination / pretraining exposure cannot be
   ruled out.** 100% on a publicly released benchmark is **not** an
   unbiased estimate of unseen mathematical capability.
2. `solver_input_isolation_proven = false`. The integrity audit could
   not, from independent API transcripts, strictly prove that the
   solver's prompt contained only the `problem` field. The solver
   log was not persisted; the audit re-implements the documented
   deterministic equivalence logic and re-runs the answer checker
   on the final answers (90/90 match), which confirms the AnswerChecker
   but **not** the solver-prompt isolation. This is logged in
   `results/external_math500_integrity_audit.json`.
3. The integrity audit ran 17 adversarial AnswerChecker cases
   (`$32,348` vs `$32348`, matrices, unordered sets, `30°` vs `30`, …)
   and all 17 returned the expected verdict — so the AnswerChecker
   was independently re-validated but the 100% number itself is not
   proof of capability.

Conclusion: the MATH-500 100% is best read as a positive signal that
the Hy3 chat model, with the documented prompting, can produce
well-formed step solutions for MATH-level problems **on this subset**.
It is not promoted to the front page for the reason above.

---

## 14. Integrity Audit (Phase 3.7B-Audit)

The integrity audit (a frozen, read-only audit — no re-solving, no
metric modification) confirmed:

- No reference-solution field was present in the solver-facing file
  (`forbidden_reference_fields_found = []`).
- No unexpected extra keys were found in solver input.
- The AnswerChecker was rebuilt from the documented equivalence logic
  and re-run on the 90 final answers: **90/90** match.
- 17 adversarial AnswerChecker cases all returned the expected
  verdict; no failures.
- 1 case (ext026) exceeded the lcs/jaccard 0.70 overlap screen
  (lcs_ratio = 0.73, jaccard = 0.53, longest common substring = 47
  chars < 80) but this is the canonical difference-of-squares method
  that any solver would reproduce; no large verbatim chunk was
  copied.
- `solver_input_isolation_proven = false` (cannot be proven from
  logs).
- `audit_pass = true` per the audit's own criteria.

---

## 15. Limitations

These are the limitations of the entire project, not just one phase.

1. **AI-consensus pseudo-gold is not human gold.** All 56 held-out
   process labels were produced by Hy3 itself. Both the gold-label
   model and the evaluator model are Hy3; this is a known
   same-model bias.
2. **Small held-out set (n = 56).** Confidence intervals are wide.
   The Medium-difficulty classification score (52.6%) is based on 19
   errors and should be re-estimated on a larger Medium pool.
3. **Repeatability subset is small and skewed (20 samples × 3 runs).**
   All three runs were 100% in agreement, but the subset over-
   represents clean, single-error cases; multi-error and ambiguous
   cases are under-represented.
4. **E08 Contradiction is a weakness** (25% recall). Three of four
   gold-E08 cases were predicted as E05 or E06. This is the largest
   open classification gap.
5. **Public MATH-500 contamination cannot be ruled out.** The 100%
   external number should not be cited as an unbiased capability
   estimate.
6. **MATH-500 solver-input isolation could not be proven from an
   independent API transcript.** The integrity audit cannot rule out
   the possibility that some implementation-level metadata leaked
   into the solver prompt at run time.
7. **AnswerChecker is deterministic but not semantically complete.**
   It supports integers, decimals (with tolerance), simple fractions,
   algebraic equivalences via SymPy, unordered multisets, π coefficients,
   matrices and short word matches. It does not currently handle
   free-text claims such as "the series converges" / "the series
   diverges" beyond direct lexical matching, which can produce
   known false positives (e.g. interpreting "All A are B" and "All B
   are A" as equal in product-of-symbols form).
8. **No formal mathematical proof verification.** The evaluator judges
   what the model wrote, not whether the underlying math is true.
9. **Evaluation results are model-assisted diagnostics, not formal
   verification.** This is also stated in the Streamlit Demo and the
   README disclaimer.

---

## 16. Conclusions

- `evaluator-v1-benchmark` **is effective on the held-out set**:
  process detection and first-error localization are ≈ 97.8%; CAIR is
  fully recalled; the only meaningful gap is fine-grained error-type
  classification (73.9% strict, 63% macro-F1).
- `evaluator-v1-benchmark` **is repeatable on the 20-sample subset**:
  three independent runs produced identical 60 evaluations across all
  six tracked fields. Fleiss' κ = 1.0 for process and localization
  is well-defined and not a forced assignment.
- **The Hy3 chat model produced well-formed step-by-step solutions on
  both the synthetic benchmark (90/90) and the external MATH-500
  subset (90/90),** with the contamination caveat explicitly logged.
- **Error classification is the bottleneck, not detection /
  localization.** The Medium-difficulty layer and the E08
  Contradiction class are the two most actionable improvement
  targets.
- **AI-consensus pseudo-gold is honest framing, not a workaround.**
  It is the only valid label source for this study; human-annotated
  gold would be stronger but is out of scope for this challenge
  entry.

---

*End of report.*
