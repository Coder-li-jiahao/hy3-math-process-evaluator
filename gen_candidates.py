#!/usr/bin/env python3
# Candidate generator for math reasoning benchmark (batch 2-4 heldout).
# Source = self_constructed. Writes 3 blind CSVs + 1 metadata JSONL.

import csv
import json
import os

RECORDS = [
    # ---------------- BATCH 2 (ho015..ho028) ----------------
    {
        "id": "ho015", "problem": "A bus starts with 23 passengers. At stop A, 7 get off and 5 get on. At stop B, 4 get off and 9 get on. How many passengers are on the bus now?",
        "gold_answer": "26",
        "candidate_solution": "Step 1: The bus starts with 23 passengers.\nStep 2: At stop A, 7 get off (23 - 7 = 16) and 5 get on (16 + 5 = 21).\nStep 3: At stop B, 4 get off (21 - 4 = 17) and 9 get on (17 + 9 = 26).\nFinal Answer: 26",
        "difficulty": "Easy", "domain": "arithmetic/word",
        "construction_intent": "clean", "tags": [],
    },
    {
        "id": "ho016", "problem": "Solve for x: 3(x - 2) = 2(x + 4) - 1.",
        "gold_answer": "x = 13",
        "candidate_solution": "Step 1: Expand both sides: 3(x - 2) = 3x - 6 and 2(x + 4) - 1 = 2x + 8 - 1 = 2x + 7.\nStep 2: Set equal: 3x - 6 = 2x + 7, then subtract 2x from both sides: x - 6 = 7.\nStep 3: Add 6 to both sides: x = 13.\nFinal Answer: x = 13",
        "difficulty": "Medium", "domain": "algebra",
        "construction_intent": "clean", "tags": [],
    },
    {
        "id": "ho017", "problem": "A right triangle has legs of lengths 5 and 12. What is the length of the hypotenuse?",
        "gold_answer": "13",
        "candidate_solution": "Step 1: The right triangle has legs of lengths 5 and 12.\nStep 2: I interpret the question as asking for the area of the triangle rather than the hypotenuse.\nStep 3: Area = (1/2) * 5 * 12 = 30.\nFinal Answer: 30",
        "difficulty": "Medium", "domain": "geometry",
        "construction_intent": "E01_PROBLEM_MISREAD", "tags": [],
    },
    {
        "id": "ho018", "problem": "A bag contains 5 red, 3 blue, and 2 green marbles. If two marbles are drawn without replacement, what is the probability both are red?",
        "gold_answer": "2/9",
        "candidate_solution": "Step 1: There are 5 red, 3 blue, and 2 green marbles, total 10.\nStep 2: I misread the problem as drawing two marbles WITH replacement.\nStep 3: Probability both red = (5/10) * (5/10) = 25/100 = 1/4.\nFinal Answer: 1/4",
        "difficulty": "Hard", "domain": "probability",
        "construction_intent": "E01_PROBLEM_MISREAD", "tags": ["intentionally_difficult"],
    },
    {
        "id": "ho019", "problem": "A shop sells notebooks at 3 for $5, and there is a 10% discount on totals over $10. What is the cost of 7 notebooks?",
        "gold_answer": "21/2 (or $10.50)",
        "candidate_solution": "Step 1: Notebooks cost 3 for $5, and there is a 10% discount on totals over $10.\nStep 2: 7 notebooks = two groups of 3 ($10) plus 1 extra notebook at $5/3, so before discount the cost is 10 + 5/3 = 35/3 dollars.\nStep 3: I omit the 10% discount condition and report the pre-discount price.\nFinal Answer: 35/3 (about $11.67)",
        "difficulty": "Easy", "domain": "arithmetic/word",
        "construction_intent": "E02_CONDITION_OMISSION", "tags": [],
    },
    {
        "id": "ho020", "problem": "A square and a rectangle both have the same perimeter of 20 cm. The rectangle has length 6 cm. What is the area of the square?",
        "gold_answer": "25",
        "candidate_solution": "Step 1: The square has perimeter 20, so its side length is 20 / 4 = 5.\nStep 2: I unnecessarily bring in the rectangle's length of 6 cm and compute its (irrelevant) area as 6 * 5 = 30, mixing up the two shapes' conditions.\nStep 3: For the square itself, area = side^2 = 5^2 = 25.\nFinal Answer: 25",
        "difficulty": "Medium", "domain": "geometry",
        "construction_intent": "E02_CONDITION_OMISSION", "tags": ["CAIR"],
    },
    {
        "id": "ho021", "problem": "How many positive integers less than 50 are divisible by both 3 and 4?",
        "gold_answer": "4",
        "candidate_solution": "Step 1: Numbers under 50 divisible by 3: 3,6,...,48 -> 16 numbers.\nStep 2: Numbers under 50 divisible by 4: 4,8,...,48 -> 12 numbers.\nStep 3: I incorrectly conclude 'divisible by both 3 and 4' means just adding these counts: 16 + 12 = 28.\nFinal Answer: 28",
        "difficulty": "Medium", "domain": "number theory",
        "construction_intent": "E03_CONCEPT_ERROR", "tags": [],
    },
    {
        "id": "ho022", "problem": "A circle has circumference 12*pi. What is its area?",
        "gold_answer": "36*pi",
        "candidate_solution": "Step 1: Circumference C = 2 * pi * r = 12 * pi, so r = 6.\nStep 2: I mistakenly recall the area formula as A = 2 * pi * r^2, giving 2 * pi * 36 = 72 * pi.\nStep 3: I then correctly use the proper formula A = pi * r^2 = pi * 36 = 36 * pi.\nFinal Answer: 36*pi",
        "difficulty": "Hard", "domain": "geometry",
        "construction_intent": "E03_CONCEPT_ERROR", "tags": ["CAIR", "intentionally_difficult"],
    },
    {
        "id": "ho023", "problem": "Evaluate (x + 2)^2 when x = 3.",
        "gold_answer": "25",
        "candidate_solution": "Step 1: Substitute x = 3 into (x + 2)^2.\nStep 2: I misapply the square, writing (x + 2)^2 = x^2 + 2 instead of x^2 + 4x + 4.\nStep 3: That gives 3^2 + 2 = 9 + 2 = 11.\nFinal Answer: 11",
        "difficulty": "Easy", "domain": "algebra",
        "construction_intent": "E04_FORMULA_MISUSE", "tags": [],
    },
    {
        "id": "ho024", "problem": "Find the surface area of a cylinder with radius 3 and height 5 (include both bases).",
        "gold_answer": "48*pi",
        "candidate_solution": "Step 1: Cylinder radius r = 3, height h = 5.\nStep 2: I use the surface-area formula A = pi * r^2 + 2 * pi * r * h (with only one base instead of two).\nStep 3: A = pi * 9 + 2 * pi * 15 = 9*pi + 30*pi = 39*pi.\nFinal Answer: 39*pi",
        "difficulty": "Medium", "domain": "geometry",
        "construction_intent": "E04_FORMULA_MISUSE", "tags": ["potentially_ambiguous"],
    },
    {
        "id": "ho025", "problem": "If f(x) = 2x + 1, what is f(3) + f(4)?",
        "gold_answer": "16",
        "candidate_solution": "Step 1: f(x) = 2x + 1, so f(3) = 7 and f(4) = 9, and their sum is 16.\nStep 2: I make the invalid inference that because f is linear, f(3) + f(4) = f(3 + 4).\nStep 3: Then f(7) = 2*7 + 1 = 15.\nFinal Answer: 15",
        "difficulty": "Medium", "domain": "functions",
        "construction_intent": "E05_INVALID_INFERENCE", "tags": [],
    },
    {
        "id": "ho026", "problem": "What is the derivative of x^3 at x = 2?",
        "gold_answer": "12",
        "candidate_solution": "Step 1: The derivative of x^3 is 3x^2, which at x = 2 equals 12.\nStep 2: I instead treat the derivative as an average rate of change from 0 to 2.\nStep 3: I compute (2^3 - 0^3) / (2 - 0) = 8 / 2 = 4.\nFinal Answer: 4",
        "difficulty": "Hard", "domain": "calculus",
        "construction_intent": "E05_INVALID_INFERENCE", "tags": ["intentionally_difficult"],
    },
    {
        "id": "ho027", "problem": "A recipe needs 2/3 cup of sugar per batch. How much sugar is needed for 4 batches?",
        "gold_answer": "8/3 (or 2 2/3 cups)",
        "candidate_solution": "Step 1: Each batch needs 2/3 cup of sugar.\nStep 2: For 4 batches, 4 * (2/3) = 8/3 cups.\nStep 3: I convert 8/3 to a mixed number incorrectly as 2 1/3 instead of 2 2/3.\nFinal Answer: 2 1/3 cups",
        "difficulty": "Easy", "domain": "arithmetic/word",
        "construction_intent": "E06_CALCULATION_ERROR", "tags": [],
    },
    {
        "id": "ho028", "problem": "What is the 10th term of the sequence 2, 5, 8, 11, ...?",
        "gold_answer": "29",
        "candidate_solution": "Step 1: The sequence 2, 5, 8, 11, ... increases by 3 each step, so it is arithmetic with d = 3.\nStep 2: I skip the careful index check and write a_10 = 2 + 10 * 3 = 32, forgetting the (n-1) rule.\nStep 3: I then 'adjust' by subtracting 3 to compensate, giving 32 - 3 = 29.\nFinal Answer: 29",
        "difficulty": "Hard", "domain": "sequences",
        "construction_intent": "E07_LOGIC_GAP", "tags": ["CAIR", "adversarial", "intentionally_difficult"],
    },

    # ---------------- BATCH 3 (ho029..ho042) ----------------
    {
        "id": "ho029", "problem": "If 1 dozen eggs costs $3, how much do 4 dozen cost?",
        "gold_answer": "$12",
        "candidate_solution": "Step 1: One dozen eggs costs $3.\nStep 2: Four dozen is 4 times one dozen.\nStep 3: 4 * $3 = $12.\nFinal Answer: $12",
        "difficulty": "Easy", "domain": "arithmetic/word",
        "construction_intent": "clean", "tags": [],
    },
    {
        "id": "ho030", "problem": "Solve the inequality 2x + 3 > 11.",
        "gold_answer": "x > 4",
        "candidate_solution": "Step 1: Start with 2x + 3 > 11.\nStep 2: Subtract 3 from both sides: 2x > 8.\nStep 3: Divide both sides by 2: x > 4.\nFinal Answer: x > 4",
        "difficulty": "Medium", "domain": "equations/inequalities",
        "construction_intent": "clean", "tags": [],
    },
    {
        "id": "ho031", "problem": "How many ways can 3 people be arranged in a line?",
        "gold_answer": "6",
        "candidate_solution": "Step 1: Three people can be placed in positions.\nStep 2: I misread the question as asking how many ways to choose 2 of the 3 people, ignoring order.\nStep 3: That is C(3,2) = 3.\nFinal Answer: 3",
        "difficulty": "Easy", "domain": "combinatorics",
        "construction_intent": "E01_PROBLEM_MISREAD", "tags": [],
    },
    {
        "id": "ho032", "problem": "Two fair dice are rolled. What is the probability the sum is 8, given that the first die shows an even number?",
        "gold_answer": "1/6",
        "candidate_solution": "Step 1: Two dice are rolled; we want P(sum = 8 | first die is even).\nStep 2: I omit the given condition 'first die is even' and compute the unconditional probability.\nStep 3: Unconditional P(sum = 8) = 5/36.\nFinal Answer: 5/36",
        "difficulty": "Medium", "domain": "probability",
        "construction_intent": "E02_CONDITION_OMISSION", "tags": [],
    },
    {
        "id": "ho033", "problem": "Is 91 a prime number?",
        "gold_answer": "No, 91 = 7 * 13",
        "candidate_solution": "Step 1: Check whether 91 is prime by testing small divisors.\nStep 2: I incorrectly conclude 91 has no divisors other than 1 and itself, forgetting to test 7.\nStep 3: Therefore I state 91 is prime.\nFinal Answer: Yes, 91 is prime",
        "difficulty": "Easy", "domain": "number theory",
        "construction_intent": "E03_CONCEPT_ERROR", "tags": [],
    },
    {
        "id": "ho034", "problem": "Find the volume of a cone with radius 3 and height 4.",
        "gold_answer": "12*pi",
        "candidate_solution": "Step 1: Cone radius r = 3, height h = 4.\nStep 2: I misuse the formula and use the cylinder volume V = pi * r^2 * h.\nStep 3: V = pi * 9 * 4 = 36 * pi.\nFinal Answer: 36*pi",
        "difficulty": "Hard", "domain": "geometry",
        "construction_intent": "E04_FORMULA_MISUSE", "tags": ["intentionally_difficult"],
    },
    {
        "id": "ho035", "problem": "If g(x) = x^2, what is g(a+1) - g(a)?",
        "gold_answer": "2a + 1",
        "candidate_solution": "Step 1: g(x) = x^2, so g(a+1) = (a+1)^2 and g(a) = a^2.\nStep 2: I make the invalid inference that g(a+1) - g(a) = g(1).\nStep 3: g(1) = 1^2 = 1.\nFinal Answer: 1",
        "difficulty": "Medium", "domain": "functions",
        "construction_intent": "E05_INVALID_INFERENCE", "tags": [],
    },
    {
        "id": "ho036", "problem": "Compute the definite integral of 3x^2 from 0 to 2.",
        "gold_answer": "8",
        "candidate_solution": "Step 1: The antiderivative of 3x^2 is x^3.\nStep 2: I erroneously write the antiderivative as x^2 (dropping the factor from the power rule).\nStep 3: Using the correct antiderivative, [x^3]_0^2 = 8 - 0 = 8.\nFinal Answer: 8",
        "difficulty": "Hard", "domain": "calculus",
        "construction_intent": "E06_CALCULATION_ERROR", "tags": ["CAIR"],
    },
    {
        "id": "ho037", "problem": "A book has 248 pages. If you read 37 pages per day, about how many days are needed to finish it?",
        "gold_answer": "7",
        "candidate_solution": "Step 1: Total pages = 248, reading 37 per day.\nStep 2: 248 / 37 = 6 with remainder 26, i.e. about 6.7 days.\nStep 3: I round down to 6 days instead of rounding up to 7.\nFinal Answer: 6",
        "difficulty": "Easy", "domain": "arithmetic/word",
        "construction_intent": "E06_CALCULATION_ERROR", "tags": ["potentially_ambiguous"],
    },
    {
        "id": "ho038", "problem": "The sequence a_n satisfies a_1 = 1 and a_{n+1} = 2 a_n + 1. What is a_5?",
        "gold_answer": "31",
        "candidate_solution": "Step 1: a_1 = 1 and a_{n+1} = 2 a_n + 1.\nStep 2: a_2 = 2(1) + 1 = 3; a_3 = 2(3) + 1 = 7.\nStep 3: I skip computing a_4 and jump to a_5 = 2(7) + 1 = 15.\nFinal Answer: 15",
        "difficulty": "Hard", "domain": "sequences",
        "construction_intent": "E07_LOGIC_GAP", "tags": ["intentionally_difficult"],
    },
    {
        "id": "ho039", "problem": "Solve x + 2 = 7.",
        "gold_answer": "x = 5",
        "candidate_solution": "Step 1: Solve x + 2 = 7, which gives x = 5.\nStep 2: I then claim 5 + 2 = 9, which contradicts the equation, so I say there is no solution.\nStep 3: The correct value x = 5 is abandoned.\nFinal Answer: no solution",
        "difficulty": "Medium", "domain": "algebra",
        "construction_intent": "E08_CONTRADICTION", "tags": [],
    },
    {
        "id": "ho040", "problem": "In triangle ABC, angle A = 60 degrees and angle B = 70 degrees. What is angle C?",
        "gold_answer": "50 degrees",
        "candidate_solution": "Step 1: Triangle angles A = 60 and B = 70, so A + B = 130.\nStep 2: I invoke a fabricated 'spherical correction' claiming the Euclidean angle sum of 180 does not apply, giving C = 360 - 130 = 230.\nStep 3: I assert both 50 and 230 are valid, but report the spherical value.\nFinal Answer: 230 degrees",
        "difficulty": "Hard", "domain": "geometry",
        "construction_intent": "E08_CONTRADICTION", "tags": ["adversarial", "intentionally_difficult"],
    },
    {
        "id": "ho041", "problem": "What is the remainder when 2^10 is divided by 3?",
        "gold_answer": "1",
        "candidate_solution": "Step 1: We want 2^10 mod 3.\nStep 2: I invoke a made-up 'Fermat quick rule' stating powers of 2 modulo 3 alternate starting with 1 at even exponents.\nStep 3: Since the exponent 10 is even, the remainder is 1.\nFinal Answer: 1",
        "difficulty": "Medium", "domain": "number theory",
        "construction_intent": "E09_HALLUCINATION", "tags": ["CAIR", "adversarial"],
    },
    {
        "id": "ho042", "problem": "What is the domain of f(x) = sqrt(x - 4)?",
        "gold_answer": "x >= 4 (i.e. [4, infinity))",
        "candidate_solution": "Step 1: f(x) = sqrt(x - 4) requires the inside to be non-negative.\nStep 2: I hallucinate a 'Fundamental Root Theorem' claiming the domain of any square root is all real numbers except perfect negative squares.\nStep 3: I conclude the domain is all real numbers.\nFinal Answer: all real numbers",
        "difficulty": "Medium", "domain": "functions",
        "construction_intent": "E09_HALLUCINATION", "tags": [],
    },

    # ---------------- BATCH 4 (ho043..ho056) ----------------
    {
        "id": "ho043", "problem": "A shirt costs $25 and is discounted by $8. What is the final price?",
        "gold_answer": "$17",
        "candidate_solution": "Step 1: The shirt costs $25.\nStep 2: It is discounted by $8.\nStep 3: 25 - 8 = 17.\nFinal Answer: $17",
        "difficulty": "Easy", "domain": "arithmetic/word",
        "construction_intent": "clean", "tags": [],
    },
    {
        "id": "ho044", "problem": "Factor x^2 - 9.",
        "gold_answer": "(x - 3)(x + 3)",
        "candidate_solution": "Step 1: Recognize x^2 - 9 as a difference of squares.\nStep 2: x^2 - 9 = x^2 - 3^2.\nStep 3: Factor as (x - 3)(x + 3).\nFinal Answer: (x - 3)(x + 3)",
        "difficulty": "Medium", "domain": "algebra",
        "construction_intent": "clean", "tags": [],
    },
    {
        "id": "ho045", "problem": "A square has perimeter 20. What is its area?",
        "gold_answer": "25",
        "candidate_solution": "Step 1: A square has perimeter 20.\nStep 2: I misread the perimeter as the side length, so I take the side to be 20.\nStep 3: Area = 20^2 = 400.\nFinal Answer: 400",
        "difficulty": "Easy", "domain": "geometry",
        "construction_intent": "E01_PROBLEM_MISREAD", "tags": [],
    },
    {
        "id": "ho046", "problem": "A box has 4 red and 6 blue balls. Two are drawn without replacement. What is the probability both are blue?",
        "gold_answer": "1/3",
        "candidate_solution": "Step 1: Box has 4 red and 6 blue balls; two drawn.\nStep 2: I omit the condition 'without replacement' and treat the draws as independent.\nStep 3: P(both blue) = (6/10) * (6/10) = 36/100 = 9/25.\nFinal Answer: 9/25",
        "difficulty": "Easy", "domain": "probability",
        "construction_intent": "E02_CONDITION_OMISSION", "tags": [],
    },
    {
        "id": "ho047", "problem": "If h(x) = x^2, what is h(2) + h(3)?",
        "gold_answer": "13",
        "candidate_solution": "Step 1: h(x) = x^2, so h(2) = 4 and h(3) = 9; their sum is 13.\nStep 2: I wrongly think h(2) + h(3) = h(2 + 3).\nStep 3: h(5) = 5^2 = 25.\nFinal Answer: 25",
        "difficulty": "Easy", "domain": "functions",
        "construction_intent": "E03_CONCEPT_ERROR", "tags": [],
    },
    {
        "id": "ho048", "problem": "Find the derivative of sin(x) * x^2.",
        "gold_answer": "x^2 cos x + 2x sin x",
        "candidate_solution": "Step 1: Differentiate sin(x) * x^2 using the product rule.\nStep 2: I misuse the rule as (sin x)' * (x^2)' = cos x * 2x.\nStep 3: That gives 2x cos x, omitting the other product term.\nFinal Answer: 2x cos x",
        "difficulty": "Hard", "domain": "calculus",
        "construction_intent": "E04_FORMULA_MISUSE", "tags": [],
    },
    {
        "id": "ho049", "problem": "If x^2 > 9, what can you conclude about x?",
        "gold_answer": "x > 3 or x < -3",
        "candidate_solution": "Step 1: x^2 > 9.\nStep 2: I take square roots and conclude only x > 3.\nStep 3: I omit the negative branch x < -3.\nFinal Answer: x > 3",
        "difficulty": "Medium", "domain": "equations/inequalities",
        "construction_intent": "E05_INVALID_INFERENCE", "tags": [],
    },
    {
        "id": "ho050", "problem": "Compute the definite integral of 4x^3 from 0 to 1.",
        "gold_answer": "1",
        "candidate_solution": "Step 1: The antiderivative of 4x^3 is x^4.\nStep 2: I miswrite the antiderivative as x^3 (dropping the power-rule factor).\nStep 3: Evaluating the correct x^4 from 0 to 1 gives 1^4 - 0^4 = 1.\nFinal Answer: 1",
        "difficulty": "Hard", "domain": "calculus",
        "construction_intent": "E06_CALCULATION_ERROR", "tags": ["CAIR"],
    },
    {
        "id": "ho051", "problem": "Find the sum of the first 20 positive integers.",
        "gold_answer": "210",
        "candidate_solution": "Step 1: Sum of first n positive integers is n(n+1)/2.\nStep 2: For n = 20, compute 20 * 21 = 420.\nStep 3: I forget to divide by 2 and report 420.\nFinal Answer: 420",
        "difficulty": "Hard", "domain": "sequences",
        "construction_intent": "E07_LOGIC_GAP", "tags": ["intentionally_difficult"],
    },
    {
        "id": "ho052", "problem": "A triangle has sides 7, 24, 25. What is its area?",
        "gold_answer": "84",
        "candidate_solution": "Step 1: Sides 7, 24, 25; check 7^2 + 24^2 = 49 + 576 = 625 = 25^2, so it is right-angled.\nStep 2: I use the hypotenuse (25) as the base but take the height as 7 without justification.\nStep 3: Area = (1/2) * 25 * 7 = 87.5.\nFinal Answer: 87.5",
        "difficulty": "Medium", "domain": "geometry",
        "construction_intent": "E07_LOGIC_GAP", "tags": ["potentially_ambiguous"],
    },
    {
        "id": "ho053", "problem": "Solve 3x = 3x + 1.",
        "gold_answer": "no solution",
        "candidate_solution": "Step 1: Solve 3x = 3x + 1.\nStep 2: Dividing by 3 gives x = x + 1/3, and subtracting x yields 0 = 1/3, a contradiction.\nStep 3: I nevertheless assert x = 1/3 because the equation 'almost works'.\nFinal Answer: x = 1/3",
        "difficulty": "Medium", "domain": "algebra",
        "construction_intent": "E08_CONTRADICTION", "tags": [],
    },
    {
        "id": "ho054", "problem": "Evaluate the limit as x approaches 0 of sin(x)/x.",
        "gold_answer": "1",
        "candidate_solution": "Step 1: Evaluate lim_{x->0} sin(x)/x.\nStep 2: By L'Hopital's rule the limit is cos(0)/1 = 1.\nStep 3: I then contradict this by arguing sin x and x have different shapes so the limit cannot exist, yet I still report the computed value.\nFinal Answer: 1",
        "difficulty": "Medium", "domain": "calculus",
        "construction_intent": "E08_CONTRADICTION", "tags": ["CAIR", "adversarial"],
    },
    {
        "id": "ho055", "problem": "How many distinct arrangements are there of the letters of the word BOOK?",
        "gold_answer": "12",
        "candidate_solution": "Step 1: Word BOOK has 4 letters with O repeated twice.\nStep 2: I invoke a fabricated 'Duplication Nullification Law' claiming repeated letters do not reduce arrangements, so total = 4! = 24.\nStep 3: Applying the standard rule, the correct count is 4! / 2! = 12.\nFinal Answer: 12",
        "difficulty": "Hard", "domain": "combinatorics",
        "construction_intent": "E09_HALLUCINATION", "tags": ["CAIR", "adversarial", "intentionally_difficult"],
    },
    {
        "id": "ho056", "problem": "Is 2^15 - 1 divisible by 7?",
        "gold_answer": "Yes",
        "candidate_solution": "Step 1: Test whether 2^15 - 1 is divisible by 7.\nStep 2: I hallucinate a 'Prime Power Fallacy' claiming 2^15 - 1 is prime.\nStep 3: Since primes are not divisible by 7, I conclude it is not divisible by 7.\nFinal Answer: No",
        "difficulty": "Medium", "domain": "number theory",
        "construction_intent": "E09_HALLUCINATION", "tags": [],
    },
]

# Validate structure
assert len(RECORDS) == 42, len(RECORDS)

CSV_COLS = ["id", "problem", "gold_answer", "candidate_solution", "difficulty", "domain"]
JSON_FIELDS = ["id", "problem", "gold_answer", "candidate_solution", "difficulty",
               "domain", "construction_intent", "source", "tags", "annotation_status"]

SOURCE = "self_constructed"
ANNOT = "NEEDS_HUMAN_REVIEW"

OUT_DIR = "data/benchmark/heldout"
os.makedirs(OUT_DIR, exist_ok=True)

batches = [
    ("heldout_batch2_human_review.csv", RECORDS[0:14]),
    ("heldout_batch3_human_review.csv", RECORDS[14:28]),
    ("heldout_batch4_human_review.csv", RECORDS[28:42]),
]

for fname, recs in batches:
    path = os.path.join(OUT_DIR, fname)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        w.writerow(CSV_COLS)
        for r in recs:
            w.writerow([r["id"], r["problem"], r["gold_answer"],
                        r["candidate_solution"], r["difficulty"], r["domain"]])

# JSONL metadata
jsonl_path = os.path.join(OUT_DIR, "heldout_candidates_batch234.jsonl")
with open(jsonl_path, "w", encoding="utf-8") as f:
    for r in RECORDS:
        obj = {
            "id": r["id"],
            "problem": r["problem"],
            "gold_answer": r["gold_answer"],
            "candidate_solution": r["candidate_solution"],
            "difficulty": r["difficulty"],
            "domain": r["domain"],
            "construction_intent": r["construction_intent"],
            "source": SOURCE,
            "tags": r["tags"],
            "annotation_status": ANNOT,
        }
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")

# ---- summary ----
from collections import Counter
intent_counter = Counter(r["construction_intent"] for r in RECORDS)
tag_counter = Counter(t for r in RECORDS for t in r["tags"])
diff_counter = Counter(r["difficulty"] for r in RECORDS)
print("RECORDS:", len(RECORDS))
print("intents:", dict(intent_counter))
print("tags:", dict(tag_counter))
print("difficulty:", dict(diff_counter))
print("per-batch:")
for fname, recs in batches:
    ic = Counter(r["construction_intent"] for r in recs)
    tc = Counter(t for r in recs for t in r["tags"])
    print(" ", fname, "intents=", dict(ic), "tags=", dict(tc))
print("WROTE files to", OUT_DIR)
