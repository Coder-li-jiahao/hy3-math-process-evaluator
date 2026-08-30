# Final Demo Video Script (Recording Version, ~120 s)

> Phase 6A. **All numbers below are taken verbatim from frozen result files**
> (`results/heldout_metrics.json`, `results/repeatability/repeatability_summary.json`).
> Do not edit any metric. CAIR is the core demonstration. MATH-500 is mentioned
> in exactly one sentence, with its contamination caveat, and is never a climax.

**Total runtime:** 120 s (2:00)
**Voice-over:** English (primary). Optional Mandarin subtitles.
**Capture:** Streamlit at `http://localhost:8501`, browser `1440 × 900`, 30 fps.
**On-screen text rule:** every numeric claim must use the exact wording below
(identical to README / report) to prevent drift.

---

## 0:00 – 0:12  Motivation  (12 s)

**[Visual]** Black → white title card:

> *Hy3 Math Process Evaluator*
> *Beyond final answers: is the reasoning actually valid?*

then cut to the line:

> *"A correct final answer does not guarantee correct reasoning."*

**[Narration]**
> "A model can give the right final answer for the wrong reason. Standard
> grading never sees that. Hy3 Math Process Evaluator asks a harder question:
> not just *is the final answer right?* — but *is every step right, where did
> the reasoning first break, and what kind of error was it?*"

---

## 0:12 – 0:28  Architecture  (16 s)

**[Visual]** README `## System Architecture` Mermaid diagram. Animate focus on
the five result cards: **Final Answer · Process · Localization · First Error ·
Error Type · CAIR**.

**[Narration]**
> "The pipeline: a deterministic Final-Answer Checker — SymPy, fractions,
> matrices, π — feeds a step-level Process Judge at temperature zero. A
> deterministic Error Locator consumes the per-step verdicts and emits
> NO_ERROR, LOCATED, or AMBIGUOUS. The Error Classifier only touches the first
> confirmed wrong step. CAIR is a deterministic combination: correct final
> answer **and** incorrect process."

---

## 0:28 – 1:10  Streamlit CAIR Demo  (42 s)  ← core of the video

**[Visual]** App, Mode A. **Load Example → "Correct Final Answer + Invalid
Reasoning (CAIR)"** (the interior-angles-of-a-triangle case). Click
**Evaluate**. Hold on the five cards, then scroll to the red CAIR banner, then
to the step table with **FIRST ERROR** on Step 2.

**[On-screen, exact wording]**
```
Final Answer:  ✅ Correct
Process:       ❌ Incorrect
Localization:  LOCATED
First Error:   Step 2
Error Type:    E05_INVALID_INFERENCE · Invalid Inference
CAIR:          True ⚠  Correct Answer, Invalid Reasoning
```

**[Narration]**
> "Live demo. We load the built-in CAIR case: the sum of a triangle's interior
> angles. The candidate assumes every angle is 60 degrees — as if it were
> equilateral — and computes 3 × 60 = 180. That *happens* to be the right
> answer. But watch the cards. Final Answer: correct. Process: incorrect.
> Localization: LOCATED, first error at Step 2. Error type: E05 Invalid
> Inference. And the CAIR banner lights up — correct answer, invalid reasoning.
> This is exactly the failure mode final-answer-only checks are blind to."

---

## 1:10 – 1:32  Blind Held-out Results  (22 s)

**[Visual]** App "Benchmark Evidence" cards, or `docs/assets/results/fig1`.
Show the four headline numbers with the AI-consensus disclaimer directly below.

**[On-screen, exact wording]**
```
Process Error Detection ............ 97.8%
Strict First-error Localization .... 97.8%
Strict Error Classification ........ 73.9%
CAIR Detection ..................... 100% (8/8)
(56-sample blind held-out; AI-consensus pseudo-gold, not human gold)
```

**[Narration]**
> "On the 56-sample blind held-out set, with multi-pass Hy3 AI-consensus
> reference labels, the evaluator reaches 97.8% on process error detection,
> 97.8% on strict first-error localization, 73.9% on strict error
> classification, and a perfect 100% CAIR recall — 8 out of 8. These are
> agreement rates against AI-consensus pseudo-gold, not human-verified gold;
> the disclaimer sits directly under the numbers."

---

## 1:32 – 1:46  Failure Analysis  (14 s)

**[Visual]** `docs/assets/results/fig3_error_type_performance.png` (E08 red bar)
and `fig4_error_type_confusion.png`.

**[Narration]**
> "Where does it slip? Strict error *classification* is the weakest layer at
> 73.9% — fine-grained root causes like E08 Contradiction are often
> mislabeled. Process detection and first-error localization, by contrast,
> stay above 97%. The diagnosis tells you *which* layer to improve next."

---

## 1:46 – 1:56  Repeatability  (10 s)

**[Visual]** `docs/assets/results/fig5_repeatability.png` or the repeatability
cards.

**[Narration]**
> "Reliability: 20 samples, three physically isolated independent runs — sixty
> evaluations — every tracked field in 100% exact agreement, Fleiss' κ = 1.0
> on this subset. Caveat: this is a small, single-error-skewed subset, not
> proof of determinism on all inputs."

---

## 1:56 – 2:00  GitHub + Closing  (4 s)

**[Visual]** GitHub repo URL + "MIT" + project name.

**[Narration]**
> "Open source, MIT-licensed: the frozen evaluator, prompts, taxonomy,
> benchmark data, and full report are all public. Links in the description."

---

## One-sentence MATH-500 note (do NOT make this a segment)

If a "bonus" slide is desired, append **after** the closing, as a single
caption with no emphasis:

> *We also ran an external MATH-500 subset as an additional model-capability
> experiment; public-benchmark contamination cannot be ruled out, so it is
> shown only as supplementary context.*

Do **not** put "100%" on screen for MATH-500, and do **not** let it become a
climax of the video.

---

## Production checklist

- [ ] All four headline numbers match `heldout_metrics.json` (97.8 / 97.8 / 73.9 / 100%).
- [ ] CAIR demo uses the triangle case; Step 2 flagged FIRST ERROR; E05 shown.
- [ ] Repeatability stated as **20 × 3 runs, 100% exact agreement on this subset**.
- [ ] MATH-500 is one sentence with contamination caveat, never a headline.
- [ ] No fake inference, no re-scored results, no altered evaluator output.
- [ ] Caption / subtitle track recommended for accessibility.
