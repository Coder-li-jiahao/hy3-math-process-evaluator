# Phase 3.8C — Evaluator-v1 Repeatability & Consistency Analysis

## Scope
Three physically isolated, independent evaluation passes (Run 1 / Run 2 / Run 3)
of the same 20 candidate solutions, using the **frozen** `evaluator-v1-benchmark`.
This analysis is the first point at which the three predictions are compared.
No gold labels were read; Hy3 and the evaluator were not re-run; no prediction,
prompt, taxonomy, or evaluator was modified.

## Dataset
- samples = 20 (Easy 6 / Medium 8 / Hard 6)
- runs = 3  →  total evaluations = 60
- 3 candidate solutions each contain exactly one injected error; ho030 is fully correct.

## Headline result
**100% exact agreement was observed on this 20-sample, 3-run repeatability subset.**
Every id is unanimous across all three runs on every main field
(answer correctness, process correctness, localization, first-error step,
error classification, CAIR) and on every one of the 60 individual steps.

## Per-metric unanimous agreement (numerator / denominator = rate)
| Metric | Unanimous | Rate |
| --- | --- | --- |
| Answer correct | 20/20 | 100.0% |
| Process correct | 20/20 | 100.0% |
| Localization status | 20/20 | 100.0% |
| First-error step | 20/20 | 100.0% |
| Error classification | 20/20 | 100.0% |
| CAIR | 20/20 | 100.0% |
| Step status (60 steps) | 60/60 | 100.0% |

## Pairwise agreement (per field, all = 100%)
Run1-Run2, Run1-Run3, Run2-Run3 each show 100% exact-match on all six main fields.
Step-level pairwise agreement is also 100% (60/60 steps per pair).

## Is evaluator-v1 stable across repeated independent Hy3 evaluations?
**Yes — on this repeatability subset.** All 20 samples and all 60 steps were judged
identically across the three independent runs. The evaluator showed no run-to-run
variation in process detection, error localization, or error classification.

## Is error classification less stable than process detection / localization?
**No — not on this subset.** Error classification was also 100% unanimous
(20/20), matching process detection and first-error localization exactly.
There were **0 error-type flips** (including none of the flagged pairs
E06↔E07, E04↔E05, E05↔E08, E01↔E05, E03↔E04). Classification stability was
equal to, not weaker than, the other layers here.

## Fleiss' Kappa
- process_correct_fleiss_kappa = 1.0
- localization_status_fleiss_kappa = 1.0

Both are mathematically well-defined (expected agreement < 1), so kappa = 1.0
is the genuine computed value, not a forced assignment. The category
distributions are highly skewed (19/20 share one label), which limits the
strength of the kappa evidence but does not make it undefined.

## Caveats
- This is a **small 20-sample repeatability study**, not proof of deterministic
  behavior on all inputs.
- The subset was deliberately constructed so each candidate (except ho030)
  contains a single, clearly-labeled error; real-world noisy solutions may
  surface disagreement the homogeneous 20/0 split here cannot reveal.
- Kappa near 1.0 is partly an artifact of the degenerate-leaning category
  marginals; treat it as confirmatory, not conclusive.

## Disagreements & structure
- disagreement_sample_count = 0
- error_type_flip_count = 0
- structure_mismatch_count = 0
