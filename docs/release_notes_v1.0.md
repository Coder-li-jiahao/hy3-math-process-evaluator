# Hy3 Math Process Evaluator v1.0.0 — Release Notes

> Status: **v1.0.0 release package prepared.**
> The in-browser "Load Example" button blocker (Phase 7A) is resolved;
> the demo now loads any built-in case and evaluates it end-to-end with
> no `StreamlitAPIException`. All experimental results, frozen result
> files, repeatability runs and offline demo-engine behaviour are final
> and unchanged from prior phases.

---

## Highlights

| Metric | Value | Notes |
|---|---|---|
| Process Error Detection | **97.8 %** (45 / 46) | blind held-out (n = 56) |
| Strict First-error Localization | **97.8 %** (45 / 46) | strict = exact step match |
| Strict Error Classification | **73.9 %** (34 / 46) | weakest layer |
| Macro Error-type F1 | **63.0 %** | 10-class, including UNKNOWN |
| CAIR Detection Recall | **100 %** (8 / 8) | 1 false positive |
| Repeatability exact agreement | **100 %** on 20 × 3 subset | Fleiss' κ = 1.0 |

> Held-out process reference labels are **multi-pass Hy3 AI-consensus
> pseudo-gold**, not human-annotated gold. All numbers above report
> agreement with the AI-consensus reference.

---

## Features

- **evaluator-v1** — five-stage pipeline: deterministic answer check →
  per-step process judge → first-error localization → error-type
  classification → CAIR detection. The first / localization / CAIR
  stages are fully deterministic; the judge and classifier are
  temperature-0 LLM calls to the frozen prompt files.
- **Answer Checker** — algebraic / numeric equivalence (sympy), set /
  multi-root handling, configurable tolerance.
- **Process Judge** — labels every explicit step as `CORRECT /
  INCORRECT / UNCERTAIN` with confidence; structured-JSON only, schema-
  validated, no free-text.
- **Error Locator** — deterministic first-error localization; four
  outcomes (`NO_ERROR / LOCATED / AMBIGUOUS`).
- **Error Classifier** — assigns exactly one fixed-taxonomy root cause
  to the first located error (E01–E09 + UNKNOWN); never classifies a
  clean solution.
- **CAIR detection** — `answer_correct ∧ ¬process_correct`; the
  "correct answer, invalid reasoning" failure mode.
- **Streamlit Demo** — two modes (A: evaluate existing, B: solve +
  evaluate), 6 built-in demo cases covering every error category, the
  CAIR example, a benchmark-evidence panel, the error taxonomy, and a
  pipeline diagram. Runs with **no API key** (built-in cases replay
  the frozen reference output and recompute the deterministic layer
  live); the live Solve + Evaluate mode requires `HY3_API_KEY` and is
  always disabled when the key is absent.

---

## Architecture

```
Problem / Candidate Solution
         |
         +-- Deterministic Answer Checker   (sympy, algebraic / numeric)
         |
         +-- Hy3 Process Judge              (temperature 0, structured JSON)
                    v
              Error Locator                  (deterministic, NO_ERROR / LOCATED / AMBIGUOUS)
                    v
              Error Classifier               (E01-E09 + UNKNOWN; only when LOCATED)
                    v
              EvaluationResult
                    v
              CAIR = answer_correct and not process_correct
```

See `docs/experiment_report.md` section 2 for the full pipeline and
`docs/error_taxonomy.md` for the bilingual taxonomy spec.

---

## Main Blind Evaluation Results

Blind held-out, n = 56, AI-consensus pseudo-gold:

| Metric | Value |
|---|---|
| Process error detection rate | 97.8 % |
| Strict first-error localization | 97.8 % |
| Strict error classification | 73.9 % |
| Macro error-type F1 | 63.0 % |
| CAIR detection recall | 100 % (8 / 8) |
| n (held-out) | 56 |

By difficulty: Easy 16 / Medium 24 / Hard 16. By error type: all nine
codes E01-E09 are represented, with E04 / E06 / E09 at 100 % strict
classification, E08 at 25 % (the main failure mode).

Full numbers in `results/heldout_metrics.json`, per-difficulty /
per-type breakdowns in `results/heldout_by_difficulty.csv` and
`results/heldout_by_error_type.csv`, and the 11 x 11 confusion matrix
in `results/error_type_confusion.csv`. The full failure analysis
(13 mismatches) is in `results/heldout_failure_cases.md`.

---

## Repeatability

20 samples x 3 independent runs (60 evaluations). Every tracked field
shows **100 % exact agreement** across the three runs on this subset:

- `answer_correct` 20 / 20, `process_correct` 20 / 20,
  `localization_status` 20 / 20, `first_error_step` 20 / 20,
  `primary_error_type` 20 / 20, `correct_answer_invalid_reasoning`
  20 / 20, `step_status` (aligned) 60 / 60.
- Fleiss' kappa, `process_correct`: **1.0**. `localization_status`: **1.0**.
- `disagreement_sample_count = 0`, `error_type_flip_count = 0`,
  `structure_mismatch_count = 0`.

> **Caveat.** The 20-sample repeatability subset is skewed toward
> clear, single-error cases. 100 % agreement on this subset does not
> prove deterministic behaviour on all possible inputs.

Full pairwise and per-difficulty breakdowns:
`results/repeatability/repeatability_pairwise.csv`,
`results/repeatability/repeatability_by_difficulty.csv`.

---

## Demo

- **Real screenshots (Phase 7B)** — the three named PNGs are now present
  as genuine Streamlit UI captures and integrated into the README Demo
  section:
  - `docs/assets/demo/main_demo.png` — Streamlit main UI.
  - `docs/assets/demo/cair_demo.png` — CAIR result cards + red
    **CAIR** banner (Correct Answer, Invalid Reasoning).
  - `docs/assets/demo/step_evaluation.png` — step-level diagnosis table
    with the **FIRST ERROR** step flagged.
- **Interactive GIF**: `docs/assets/demo/demo.gif` (real, ~ 1.2 MB,
  10 fps, 960 px) from the Phase 6B recording.
- **Demo video (`demo.mp4`) — PENDING.** The final CAIR demo recording
  has not yet been added to `docs/assets/demo/`. Once supplied, the GIF
  should be regenerated from it (an 8–15 s slice showing *Load Example →
  CAIR Example → Evaluate → Final Answer Correct → Process Incorrect →
  CAIR Warning → First Error*) and the walkthrough video linked in the
  README and here. No fake video or screenshots are produced.

---

## Reproducibility

- All frozen result files are committed under `results/` and are
  read-only - every numeric claim on the front page is traceable to
  one of these files.
- `scripts/make_figures.py` regenerates all six PNGs in
  `docs/assets/results/` from the frozen files (no figure data is
  fabricated).
- `scripts/check_readme_links.py` audits every local link / image
  referenced by the README and the docs.
- The 6 unit / integration test scripts in `scripts/` (plus
  `test_demo_offline.py` and `check_readme_links.py`) cover the
  answer checker, process judge, error locator, error classifier,
  pipeline, benchmark, the offline Hy3-connection helper, the demo
  engine, and the link audit. All PASS.

---

## Known Limitations

1. **AI-consensus pseudo-gold, not human gold.** The held-out
   process reference labels are produced by a multi-pass Hy3
   AI-consensus annotation protocol (`annotation_method =
   AI_CONSENSUS` in `data/benchmark/heldout/heldout_ai_gold.jsonl`).
   Strict error classification at 73.9 % is the weakest layer and the
   main room for improvement.
2. **Small repeatability subset.** 100 % exact agreement was observed
   on a 20 x 3 subset that is skewed toward clear, single-error cases.
   It should not be interpreted as proof of deterministic behaviour
   on all inputs.
3. **Public MATH-500 contamination cannot be ruled out.** The
   external MATH-500 supplementary experiment
   (`results/external_math500_*`) reports 100 % final-answer accuracy
   on a 90-sample run, but `solver_input_isolation_proven = false` in
   the integrity audit and pretraining exposure for the sampled subset
   cannot be excluded. These numbers are therefore supplementary
   context, not a headline marketing metric.

---

## Release Readiness

| Item | Status |
|---|---|
| evaluator-v1 (algorithm, prompts, taxonomy, metrics) | DONE - FROZEN & unchanged since Phase 3.5B |
| Blind held-out predictions / metrics | DONE - FROZEN |
| Repeatability 3 runs | DONE - FROZEN |
| External MATH-500 supplementary | DONE - FROZEN (with contamination caveat) |
| Streamlit offline demo engine (`demo_engine.py`) | DONE - PASS, all 6 built-in cases via direct engine call |
| Streamlit no-key page boot (no `secrets.toml`) | DONE - PASS, no `StreamlitSecretNotFoundError` |
| Streamlit in-browser **Load Example** button | DONE - PASS (AppTest regression + real boot, no `StreamlitAPIException`) |
| Real demo recording (`demo.mp4`) | PENDING - not yet supplied to repo |
| Real demo GIF (regenerated from mp4) | BLOCKED - needs `demo.mp4` + ffmpeg; Phase 6B `demo.gif` remains referenced |
| Three named PNG screenshots (CAIR / Step / Main) | DONE - real screenshots integrated into README |
| All offline test scripts | DONE - PASS (9 / 9) |
| Secret scan (no real keys in repo / `.env` ignored) | DONE - PASS |
| `.gitignore` covers venv / `.env` / `.workbuddy` / `__pycache__` | DONE - PASS |

**`RELEASE_READY = true`** (Phase 7A + 7B). The in-browser "Load
Example" button blocker is resolved: the button now uses a Streamlit
`on_click` callback that writes the widget-backed session_state keys
*before* the next rerun instantiates the widgets, so loading any
built-in case (including the CAIR demo) and evaluating it works
end-to-end with no `StreamlitAPIException`. The three real CAIR /
step-level / main UI screenshots are integrated into the README (Phase
7B).

> **Demo-asset caveat (Phase 7B).** `FINAL_DEMO_ASSETS_READY = false`:
> the final `demo.mp4` recording has not been supplied to the repository,
> so the GIF could not be regenerated from the new CAIR flow and the
> walkthrough video link could not be added (a link to a missing file would
> be a broken link). Once `demo.mp4` is dropped into
> `docs/assets/demo/`, regenerate `demo.gif` and re-link the video; at
> that point `FINAL_DEMO_ASSETS_READY` becomes `true` and the release is
> fully demo-complete. The functional release package itself is complete
> and shippable now.
