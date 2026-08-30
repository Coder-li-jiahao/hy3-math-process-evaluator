# Held-out Evaluation Summary — evaluator-v1 (Phase 3.6)

## Evaluation setting

- Evaluator version: `evaluator-v1-benchmark`
- Prediction mode: `workbuddy_hy3_blind` (model: `hy3`)
- Reference annotation method: `AI_CONSENSUS`
- Sample size: **56** held-out items

> **Disclaimer:** Reference labels are **multi-pass Hy3 AI-consensus pseudo-gold**, *not* human gold. 
> All numbers below report **agreement with AI-consensus reference labels** and must not be read as human accuracy / human agreement.

## Main metrics (agreement with AI-consensus reference labels)

| Metric | Value |
|---|---|
| Process error detection rate (recall of errors) | 97.8% |
| Process accuracy | 96.4% |
| Process precision | 97.8% |
| Process recall | 97.8% |
| Process F1 | 97.8% |
| First-error localization accuracy (strict, MAIN) | 97.8% |
| Localization coverage | 97.8% |
| First-error localization accuracy (on located) | 100.0% |
| Error classification accuracy (strict, MAIN) | 73.9% |
| Classification coverage | 97.8% |
| Error classification accuracy (on classified) | 75.6% |
| Macro error-type F1 | 63.0% |
| Clean false-positive rate | 10.0% |
| Clean uncertain rate | 0.0% |
| CAIR detection rate | 100.0% |

## By difficulty

| Difficulty | N | Process acc | Proc err det | Loc strict | Loc cov | Cls strict | Cls cov | Clean FP | CAIR det |
|---|---|---|---|---|---|---|---|---|---|
| Easy | 16 | 100.0% | 100.0% | 100.0% | 100.0% | 90.9% | 100.0% | 0.0% | n/a |
| Medium | 24 | 91.7% | 94.7% | 94.7% | 94.7% | 52.6% | 94.7% | 20.0% | 100.0% |
| Hard | 16 | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | n/a | 100.0% |

## Failure modes

- Total mismatches: **13 / 56**.
- Mismatch type counts:
  - FALSE_POSITIVE: 1
  - FALSE_NEGATIVE: 1
  - LOCALIZATION_ERROR: 1
  - CLASSIFICATION_ERROR: 11
  - CAIR_FALSE_POSITIVE: 1

### Systematic confusion pairs (gold X -> pred Y)
- E06_CALCULATION_ERROR<->E07_LOGIC_GAP: 1
- E04_FORMULA_MISUSE<->E05_INVALID_INFERENCE: 0
- E01_PROBLEM_MISREAD<->E05_INVALID_INFERENCE: 0
- E03_CONCEPT_ERROR<->E04_FORMULA_MISUSE: 0

## Limitations

- Reference labels are AI-consensus pseudo-gold, not human-verified; absolute levels may not reflect true human agreement.
- Held-out set is small (N=56) and AI-consensus labels can share blind spots with the evaluator (both use Hy3), likely inflating agreement.
- These 56 items are now exposed and MUST NOT be used for evaluator-v1 tuning/selection.
