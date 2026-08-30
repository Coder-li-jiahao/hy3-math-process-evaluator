# Evaluator-v1 Repeatability Evaluation — Instructions (Phase 3.8A workspace)

## Purpose
This workspace supports a **repeatability / stability** experiment for the frozen
`evaluator-v1-benchmark`. The same 20 candidate solutions are each evaluated
**independently 3 times** by the Hy3 evaluator to measure result stability under
identical input (no gold labels are used during evaluation).

## Isolation rules
- This workspace contains **only**:
  - `consistency_20.jsonl` — the 20 inputs (blind-visible fields only)
  - `process_judge.txt` — frozen evaluator prompt (byte-identical to evaluator-v1-benchmark)
  - `error_classifier.txt` — frozen error-classification prompt (byte-identical)
  - `error_taxonomy.md` — frozen error taxonomy (byte-identical)
  - `consistency_instructions.md` — this file
  - `consistency_manifest.json` — sampling provenance
- **No gold / pseudo-gold / prediction / metrics / consensus labels are present.**
- `gold_answer` in `consistency_20.jsonl` is permitted **only** for the Final
  Answer Checker; it must NOT be used to derive or compare process judgements.

## Inputs per sample (from consistency_20.jsonl)
`id, problem, gold_answer, candidate_solution, difficulty, domain`

## Evaluation protocol (frozen evaluator-v1-benchmark)
For each of the 20 samples, run the evaluator **3 independent passes**:
1. **Final Answer Check**: compare candidate `Final Answer:` against `gold_answer`
   via deterministic mathematical-equivalence (no substring matching).
2. **Process Judge**: judge each step as CORRECT / INCORRECT / UNCERTAIN.
   - `process_correct = true` only if all steps CORRECT; `false` if any INCORRECT;
     `null` if only UNCERTAIN.
3. **Error Locator** (only if a step is INCORRECT): set `localization_status`
   (NO_ERROR / LOCATED / AMBIGUOUS), `first_error_step`, `first_uncertain_step`,
   `first_confirmed_incorrect_step`.
4. **Error Classifier** (only if LOCATED): assign `primary_error_type` from
   E01–E09 or UNKNOWN.
5. **CAIR**: `correct_answer_invalid_reasoning = answer_correct AND NOT process_correct`.

## Repeatability recording
- Each of the 3 passes is recorded separately (e.g. `consistency_runs.jsonl` with
  `run_index` 1/2/3) so that per-sample agreement across runs can be measured
  (later phase; NOT computed here).
- The evaluator prompts/taxonomy are frozen and MUST NOT be modified for this
  experiment.

## Red lines (this prep phase)
- Do NOT call the evaluator or compute any consistency metric in Phase 3.8A.
- Do NOT read heldout gold / predictions / metrics.
- Do NOT modify evaluator-v1, prompts, or taxonomy.
