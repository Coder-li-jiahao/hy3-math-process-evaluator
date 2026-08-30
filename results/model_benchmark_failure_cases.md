# Model Benchmark Failure Cases (Phase 3.7)

## Important note

Across all **90** synthetic benchmark problems, Hy3 produced **90/90 correct final
answers** and **90/90 process-correct** solutions (no step-level errors, no CAIR,
no misclassifications). **There are therefore no genuine failure cases to report.**

The cases below are the **most demanding Hard items** (calculus, Bayes, modular
arithmetic, geometric series, sphere volume). They are included as *representative
challenging solves* to illustrate the upper end of the tested difficulty — **not**
as failures. Every item was solved correctly.

> Credibility caveat: the same system authored both the problems and the
> solutions, and gold answers were verified deterministically in Python. This
> makes the 100% result an **upper bound / pipeline validation**, not an unbiased
> external capability estimate. A held-out public benchmark (GSM8K / MATH /
> AIME) would be required for an unbiased measurement.

---

## Representative Hard solves (all correct)

### mb062 — Definite integral (calculus)
**Problem:** Compute the definite integral of 4*x^2 from 0 to 4.
**Candidate solution:** Step 1: Integral of 4x^2 is (4/3)x^3. Step 2: Evaluate 0 to 4: (4/3)*64 = 256/3.
**Gold answer:** 256/3 — **Correct.**

### mb068 — Bayes' theorem (probability)
**Problem:** Diagnostic test, 95% sensitivity, 90% specificity, 1% prevalence. P(sick | positive)?
**Candidate solution:** P(+) = 0.95*0.01 + 0.10*0.99 = 0.1085; P(sick|+) = 0.0095/0.1085 = 19/217.
**Gold answer:** 19/217 — **Correct.**

### mb069 — Conditional probability (probability)
**Problem:** Two dice; given at least one 6, probability sum is 7?
**Candidate solution:** Reduced space 11 outcomes; favorable (1,6),(6,1): 2/11.
**Gold answer:** 2/11 — **Correct.**

### mb075 — Modular inverse (number theory)
**Problem:** Find x in 1..11 with 3x ≡ 1 (mod 11).
**Candidate solution:** x=4 gives 12 mod 11 = 1.
**Gold answer:** 4 — **Correct.**

### mb082 — Sphere volume (geometry)
**Problem:** Volume of sphere radius 2.
**Candidate solution:** (4/3)*pi*8 = 32/3*pi.
**Gold answer:** 32/3*pi — **Correct.**

### mb087 — Geometric series (sequences)
**Problem:** Geometric a=2, r=3, sum of first 4 terms.
**Candidate solution:** 2*(3^4 - 1)/(3 - 1) = 80.
**Gold answer:** 80 — **Correct.**

### mb061 — Derivative (calculus)
**Problem:** f(x)=5x^3+2x, compute f'(2).
**Candidate solution:** f'(x)=15x^2+2; f'(2)=62.
**Gold answer:** 62 — **Correct.**

### mb088 — Standard limit (functions)
**Problem:** lim_{x->0} sin(x)/x.
**Candidate solution:** Standard limit = 1.
**Gold answer:** 1 — **Correct.**

---

## Failure-mode summary

- **FALSE_POSITIVE / wrong-target / process errors:** 0
- **CAIR (answer correct, reasoning invalid):** 0
- **Answer incorrect:** 0
- **Most common process error type:** none observed (all E01–E09 + UNKNOWN counts = 0)

This indicates the synthetic benchmark, as constructed, did not surface reasoning
weaknesses in Hy3. To obtain a discriminating capability signal, replace the
synthetic items with externally-authored, difficulty-calibrated problems
(e.g., real MATH-500 / AIME subsets) and re-run the same pipeline.
