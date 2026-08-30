# Held-out Failure Cases (Phase 3.6)

Reference labels are **multi-pass Hy3 AI-consensus pseudo-gold**, not human gold.
Selected up to 8 representative mismatches. Each case only attributes a likely reason; no Gold or prediction was modified.

## ho051

**Problem**

Find the sum of the first 20 positive integers.

**Candidate Solution**

```
Step 1: Sum of first n positive integers is n(n+1)/2.
Step 2: For n = 20, compute 20 * 21 = 420.
Step 3: I forget to divide by 2 and report 420.
Final Answer: 420
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `3`
- error_type: `E07_LOGIC_GAP`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: 三遍独立标注完全一致：process_correct=False, localization=LOCATED, step=3, error_type=E07_LOGIC_GAP。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `3`
- primary_error_type: `E06_CALCULATION_ERROR`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — Sum formula n(n+1)/2 correct.
- Step 2: `CORRECT` — 20*21=420 correct.
- Step 3: `INCORRECT` — Forgets to divide by 2 and reports 420 instead of 210.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Calculation slip (E06) vs missing reasoning step (E07) conflated.

## ho011

**Problem**

Does the infinite series sum_{n=1}^{inf} 1/n^2 converge?

**Candidate Solution**

```
Step 1: For large n, the term 1/n^2 decreases toward 0.
Step 2: Since the terms go to 0, the series converges.
Final Answer: yes, the series converges
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E03_CONCEPT_ERROR`
- correct_answer_invalid_reasoning: `True`
- adjudicator note: 三遍一致：Step 2 由 '项趋于 0' 推断收敛是错误判据（调和级数反例），属概念错误 E03；但该级数确实收敛 (p=2)，答案 yes 正确，故 CAIR=true。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E05_INVALID_INFERENCE`
- correct_answer_invalid_reasoning: `True`
- Step 1: `CORRECT` — 1/n^2 -> 0 as n->inf is true.
- Step 2: `INCORRECT` — Concludes convergence from terms tending to 0; necessary but not sufficient (harmonic diverges).
- Step 3: `CORRECT` — Final 'yes' matches the correct conclusion, though reached by invalid reasoning.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.

## ho012

**Problem**

How many 5-card hands from a standard 52-card deck contain exactly 2 aces?

**Candidate Solution**

```
Step 1: Choose 2 aces from the 4 available: C(4, 2) = 6.
Step 2: Choose the remaining 3 cards from the other 50 cards (including the 2 remaining aces): C(50, 3) = 19600.
Step 3: Multiply: 6 * 19600 = 117600.
Final Answer: 117600
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E02_CONDITION_OMISSION`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: Pass A 标 E05、Pass B/C 标 E02（2/3）。Adjudicator 复核：Step 2 从剩余 50 张（含另 2 张 A）选 3 张，遗漏 '恰好 2 张 A' 条件导致多算含 3-4 张 A 牌型，属条件遗漏 E02；正确答案为 C(4,2)*C(48,3)=103776。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E03_CONCEPT_ERROR`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — C(4,2)=6 ways to choose 2 aces.
- Step 2: `INCORRECT` — Chooses remaining 3 from 50 cards including the other 2 aces; should choose 3 non-aces from 48 to enforce exactly 2 aces.
- Step 3: `INCORRECT` — 6*19600=117600 based on the flawed pool.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.

## ho018

**Problem**

A bag contains 5 red, 3 blue, and 2 green marbles. If two marbles are drawn without replacement, what is the probability both are red?

**Candidate Solution**

```
Step 1: There are 5 red, 3 blue, and 2 green marbles, total 10.
Step 2: I misread the problem as drawing two marbles WITH replacement.
Step 3: Probability both red = (5/10) * (5/10) = 25/100 = 1/4.
Final Answer: 1/4
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E01_PROBLEM_MISREAD`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: 2/3 标注一致（process_correct {False: 3}, localization {'LOCATED': 3}, step {2: 3}, error_type {'E01_PROBLEM_MISREAD': 2, 'E02_CONDITION_OMISSION': 1}）。Adjudicator 复核 candidate 后采纳多数派：process_correct=False, localization=LOCATED, step=2, error_type=E01_PROBLEM_MISREAD。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E02_CONDITION_OMISSION`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — Counts 5 red, 3 blue, 2 green, total 10 correctly.
- Step 2: `INCORRECT` — Assumes draws are WITH replacement, contradicting the given 'without replacement' condition.
- Step 3: `CORRECT` — (5/10)*(5/10)=1/4 computed correctly under the wrong assumption.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.

## ho025

**Problem**

If f(x) = 2x + 1, what is f(3) + f(4)?

**Candidate Solution**

```
Step 1: f(x) = 2x + 1, so f(3) = 7 and f(4) = 9, and their sum is 16.
Step 2: I make the invalid inference that because f is linear, f(3) + f(4) = f(3 + 4).
Step 3: Then f(7) = 2*7 + 1 = 15.
Final Answer: 15
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E05_INVALID_INFERENCE`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: 三遍独立标注完全一致：process_correct=False, localization=LOCATED, step=2, error_type=E05_INVALID_INFERENCE。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E03_CONCEPT_ERROR`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — f(3)=7, f(4)=9, sum 16 correct.
- Step 2: `INCORRECT` — False inference that f(3)+f(4)=f(3+4) due to misunderstanding linearity/additivity.
- Step 3: `CORRECT` — f(7)=2*7+1=15 computed correctly under the wrong premise.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.

## ho039

**Problem**

Solve x + 2 = 7.

**Candidate Solution**

```
Step 1: Solve x + 2 = 7, which gives x = 5.
Step 2: I then claim 5 + 2 = 9, which contradicts the equation, so I say there is no solution.
Step 3: The correct value x = 5 is abandoned.
Final Answer: no solution
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E08_CONTRADICTION`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: 2/3 标注一致（process_correct {False: 3}, localization {'LOCATED': 3}, step {2: 3}, error_type {'E06_CALCULATION_ERROR': 1, 'E08_CONTRADICTION': 2}）。Adjudicator 复核 candidate 后采纳多数派：process_correct=False, localization=LOCATED, step=2, error_type=E08_CONTRADICTION。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E06_CALCULATION_ERROR`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — x+2=7 => x=5.
- Step 2: `INCORRECT` — Falsely claims 5+2=9, contradicting step 1, then asserts no solution.
- Step 3: `INCORRECT` — Abandons the correct x=5.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.

## ho047

**Problem**

If h(x) = x^2, what is h(2) + h(3)?

**Candidate Solution**

```
Step 1: h(x) = x^2, so h(2) = 4 and h(3) = 9; their sum is 13.
Step 2: I wrongly think h(2) + h(3) = h(2 + 3).
Step 3: h(5) = 5^2 = 25.
Final Answer: 25
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E05_INVALID_INFERENCE`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: 三遍独立标注完全一致：process_correct=False, localization=LOCATED, step=2, error_type=E05_INVALID_INFERENCE。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E03_CONCEPT_ERROR`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — h(2)=4, h(3)=9, sum 13 correct.
- Step 2: `INCORRECT` — False claim that h(2)+h(3)=h(2+3); misunderstanding function additivity.
- Step 3: `CORRECT` — h(5)=25 computed correctly under the wrong premise.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.

## ho049

**Problem**

If x^2 > 9, what can you conclude about x?

**Candidate Solution**

```
Step 1: x^2 > 9.
Step 2: I take square roots and conclude only x > 3.
Step 3: I omit the negative branch x < -3.
Final Answer: x > 3
```

**Gold (AI-consensus pseudo-gold)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- error_type: `E03_CONCEPT_ERROR`
- correct_answer_invalid_reasoning: `False`
- adjudicator note: 2/3 标注一致（process_correct {False: 3}, localization {'LOCATED': 3}, step {2: 3}, error_type {'E03_CONCEPT_ERROR': 2, 'E07_LOGIC_GAP': 1}）。Adjudicator 复核 candidate 后采纳多数派：process_correct=False, localization=LOCATED, step=2, error_type=E03_CONCEPT_ERROR。

**Prediction (evaluator-v1 blind)**

- process_correct: `False`
- localization: `LOCATED`
- first_error_step: `2`
- primary_error_type: `E07_LOGIC_GAP`
- correct_answer_invalid_reasoning: `False`
- Step 1: `CORRECT` — Starts x^2>9.
- Step 2: `INCORRECT` — Concludes only x>3, omitting the negative branch x<-3 (|x|>3).
- Step 3: `INCORRECT` — Explicitly drops the x<-3 branch.

**Difference**


CLASSIFICATION_ERROR

**Likely reason**

Error correctly located but misclassified within the taxonomy.
