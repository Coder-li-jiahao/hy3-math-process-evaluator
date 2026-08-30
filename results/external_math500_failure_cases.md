# External MATH-500 Benchmark - Failure Cases

> Benchmark: HuggingFaceH4/MATH-500 (external, seed=42, 90 samples). Evaluator: frozen evaluator-v1-benchmark. Answer checker: deterministic math-equivalence.

## No failures detected

All 90 problems were solved with a correct final answer and an evaluator-estimated-correct process (Final Answer Accuracy = 100.00%, Process Correct Rate = 100.00%).

### Most demanding correctly-solved items (representative Hard cases)

**ext061** (counting & probability, level ?): A Senate committee has 5 Democrats, 5 Republicans, and 1 Independent.  In how many ways can they sit around a circular table if all the members of each party al...
- Candidate Final Answer: 28800
- Gold Answer: 28800
- Evaluator: process_correct=True, localization=NO_ERROR

**ext062** (algebra, level ?): The smallest distance between the origin and a point on the graph of $y=\frac{1}{\sqrt{2}}\left(x^2-3\right)$ can be expressed as $\sqrt{a}/b$, where $a$ and $b...
- Candidate Final Answer: 12
- Gold Answer: 12
- Evaluator: process_correct=True, localization=NO_ERROR

**ext063** (algebra, level ?): Consider the function \[ f(x) =
\begin{cases}
ax^2 & \text{if } x \geq a,\\
ax +2a& \text{if } x <a,
\end{cases}
\]where $a$ is some number.

What is the larges...
- Candidate Final Answer: 2
- Gold Answer: 2
- Evaluator: process_correct=True, localization=NO_ERROR

**ext064** (geometry, level ?): Let $ABCD$ be a regular tetrahedron with side length 2. The plane parallel to edges $AB$ and $CD$ and lying halfway between them cuts $ABCD$ into two pieces. Fi...
- Candidate Final Answer: 1+2\sqrt{3}
- Gold Answer: 1+2\sqrt{3}
- Evaluator: process_correct=True, localization=NO_ERROR

**ext065** (counting & probability, level ?): Two numbers, $x$ and $y$ are selected at random from the interval $(0,3)$.  What is the probability that a triangle with sides of length 1, $x$, and $y$ exists?...
- Candidate Final Answer: \frac{1}{2}
- Gold Answer: \frac{1}{2}
- Evaluator: process_correct=True, localization=NO_ERROR

**ext066** (number theory, level ?): If $x^3$ is a positive factor of $10!,$ how many possible integer values of $x$ are there?  (Reminder: For a positive integer $n$, the expression $n!$ stands fo...
- Candidate Final Answer: 6
- Gold Answer: 6
- Evaluator: process_correct=True, localization=NO_ERROR

**ext067** (intermediate algebra, level ?): Let
\[x^8 + 3x^4 - 4 = p_1(x) p_2(x) \dotsm p_k(x),\]where each non-constant polynomial $p_i(x)$ is monic with integer coefficients, and cannot be factored furt...
- Candidate Final Answer: 10
- Gold Answer: 10
- Evaluator: process_correct=True, localization=NO_ERROR

**ext068** (algebra, level ?): Denali and Nate work for a dog walking business and are paid for each dog they walk. Denali is responsible for $16$ dogs and Nate is responsible for $12$ dogs. ...
- Candidate Final Answer: 5
- Gold Answer: 5
- Evaluator: process_correct=True, localization=NO_ERROR

