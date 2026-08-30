# Demo Video Script (Draft, ~2 minutes)

> Phase 5 draft. Detailed line-by-line script; visuals placeholder
> in `[VISUAL: ...]`. Phase 6 will record, time-cut, and add
> real screenshots / screen-capture from the Streamlit app.

---

## 0:00 – 0:15  Problem / Motivation  (15s)

> *Visuals: black screen → large "Correct final answer, wrong reasoning" quote → cut to a worked example where the final number is right but a step earlier is wrong.*

**Narration**

> "A model can give the right final answer for the wrong reason.
> That is invisible to any final-answer-only check.
> `Hy3 Math Process Evaluator` answers the question: not just *is the
> final answer right?* but *is every step right, where did the
> reasoning first break, and what kind of error was it?*"

---

## 0:15 – 0:35  Architecture  (20s)

> *Visuals: simple Mermaid / arrow diagram (from README) — Problem / Candidate Solution → Final Answer Checker + Hy3 Process Judge → Error Locator → Error Classifier → EvaluationResult. Five core cards highlighted: Final Answer / Process / Localization / First Error / Error Type / CAIR.*

**Narration**

> "The pipeline has five stages. The Final-Answer Checker is
> deterministic — SymPy, fractions, matrices, π coefficients. The
> Process Judge is a step-level LLM judge with T=0. The Error Locator
> is deterministic; it consumes the judge's per-step verdicts and
> outputs NO_ERROR, LOCATED, or AMBIGUOUS. The Error Classifier only
> touches the first confirmed wrong step. CAIR is a deterministic
> combination: correct final answer plus incorrect process."

---

## 0:35 – 1:15  CAIR live demo  (40s)

> *Visuals: Streamlit app — Mode A: load the built-in "CAIR" demo case (data/demo_cases.json case 3). Show the five result cards highlight in sequence. Then the step-by-step table with the first error flagged. Then the CAIR warning banner appears.*

**Narration**

> "Live demo. We load the built-in CAIR case: the sum of the interior
> angles of a triangle. The candidate reasons that each angle is 60
> degrees (as if equilateral) and multiplies 3 × 60 to get 180 — which
> *happens* to be the right answer. Watch the five cards. Final Answer:
> ✅ correct. Process: ❌ incorrect. Localization: LOCATED, first error
> at step 2. Error type: E05 invalid inference. And the CAIR card
> lights up: correct answer, invalid reasoning. This is the failure
> mode that final-answer accuracy alone cannot see."

---

## 1:15 – 1:40  Blind held-out metrics  (25s)

> *Visuals: switch to the README "Benchmark Evidence" card. Show the four headline numbers with the AI-consensus disclaimer directly below.*

**Narration**

> "On the 56-sample held-out set, with multi-pass Hy3 AI-consensus
> reference labels, the evaluator reaches 97.8% on process error
> detection, 97.8% on strict first-error localization, 73.9% on
> strict error classification, and a perfect 100% CAIR recall.
> These are agreement rates against AI-consensus pseudo-gold, not
> human-verified gold — the disclaimer sits directly under the
> numbers in the README and report."

---

## 1:40 – 1:55  Repeatability  (15s)

> *Visuals: the repeatability bar chart, then a short note about Fleiss' κ.*

**Narration**

> "Twenty samples, three physically isolated independent Hy3 runs,
> sixty evaluations. Every tracked field is in 100% exact agreement
> across runs. Fleiss' κ is 1.0 for both process and localization,
> and it is well-defined — not a forced assignment. The full caveat
> is in the report: this is a small, single-error-skewed subset,
> not proof of determinism on all inputs."

---

## 1:55 – 2:00  Closing  (5s)

> *Visuals: GitHub link + "MIT" + project name.*

**Narration**

> "Open source, MIT-licensed, with the evaluator, prompts, taxonomy,
> benchmark data and full experimental report all public. Links in
> the description. Thank you."

---

## Production notes (for Phase 6)

- Total target: **120 seconds** (2:00).
- VO language: English (primary). Optional Mandarin sub-track.
- Capture: Streamlit screen capture, 1920×1080, 30 fps.
- Cuts: jump from "Architecture" diagram to Streamlit app at 0:35;
  jump from CAIR demo to "Benchmark Evidence" at 1:15.
- On-screen text: keep all numeric claims in the exact same wording
  as the README to avoid drift.
- Caption / subtitles recommended for accessibility.
- This is a draft script; refine wording and timing in Phase 6.
