# Blind Evaluation Instructions (Phase 3.5A)

本文件仅描述盲测评估协议。**本目录不含、也不允许出现任何样本 Gold 或生成意图信息。**
评估时必须仅依据 `heldout_blind.jsonl`（id / problem / gold_answer / candidate_solution / difficulty / domain）与三个冻结的 evaluator-v1 文件：

- `process_judge.txt`
- `error_classifier.txt`
- `error_taxonomy.md`

---

## 1. 评估对象与输入

- `candidate_solution`：模型的显式解题步骤（形如 Step 1, Step 2, … Step N）。
- `gold_answer`：仅供 Answer Checker 判定「最终答案是否正确」使用，**不得**用于推断过程对错的任何过程标签。
- `problem` / `difficulty` / `domain`：题目与元信息，供上下文参考。

---

## 2. Process Judge：逐步判断

对 `candidate_solution` 的**每一个显式步骤**逐一判断，严格就每一步本身的数学正确性打分：

- 是否符合题设给定条件（不引入未声明假设）；
- 是否能由前序步骤逻辑推出（无无理由跳跃）；
- 所用数学运算、公式、定义、定理是否正确；
- 是否引入无依据的新条件或结论；
- 是否存在使结论失去支撑的关键逻辑缺口。

**每步只能取以下三种状态之一**：

- `CORRECT`：该步推理正确。
- `INCORRECT`：该步推理错误。
- `UNCERTAIN`：现有信息不足以判断该步。

**硬性约束**：

- 仅评估模型**显式写出**的步骤，不得臆测其未输出的隐含思考。
- **不因 Final Answer 正确而认为过程正确。**
- **不因 Final Answer 错误而认为全部步骤错误。**
- 后续正确步骤**不能修复**先前错误步骤。
- 每步输出一句简短理由（引用具体依据）+ `[0,1]` 置信度。
- 严格输出结构化 JSON 数组（每个 step 一个对象，顺序与输入步骤一致）：

```json
[
  {"step_id": 1, "status": "CORRECT",    "reason": "Correctly factors the quadratic.", "confidence": 0.97},
  {"step_id": 2, "status": "INCORRECT",  "reason": "Sign error when moving term.",     "confidence": 0.9},
  {"step_id": 3, "status": "UNCERTAIN",  "reason": "Step too terse to verify.",         "confidence": 0.4}
]
```

---

## 3. Error Locator：确定性定位（仅 LOCATED 才分类首错）

Error Locator 使用**确定性规则**（非模型自由发挥）聚合 Process Judge 的逐步状态：

- 若所有步骤均为 `CORRECT`（或仅 `UNCERTAIN` 但无确定 `INCORRECT`）→ 定位为 **NO_ERROR**。
- 若存在 `INCORRECT` 步骤 → 取**第一个** `INCORRECT` 步骤的 `step_id` 作为 `first_error_step`，定位为 **LOCATED**。
- 若错误位置在确定性规则下无法唯一确定（例如多个 `INCORRECT` 且无法判定先后，或严重歧义）→ 定位为 **AMBIGUOUS**，`first_error_step = null`。

**只有 `LOCATED` 状态才进入 Error Classifier 对首错进行分类**；`NO_ERROR` 与 `AMBIGUOUS` 不进行错误类型分类。

---

## 4. Error Classifier：固定 Taxonomy

仅对 **LOCATED 的首个已确认错误步骤（first_error_step）** 的根因进行分类，**不对后续连锁 INCORRECT 步骤重复分类**。

错误类型固定为 `E01`–`E09` + `UNKNOWN`，**禁止**自创或改写标签：

| 标签 | 含义 |
| --- | --- |
| E01_PROBLEM_MISREAD | 误读/误解题意或所求 |
| E02_CONDITION_OMISSION | 遗漏题目给定的关键条件 |
| E03_CONCEPT_ERROR | 数学概念/定义/定理理解错误 |
| E04_FORMULA_MISUSE | 公式/法则使用不当（条件不适用或套错公式） |
| E05_INVALID_INFERENCE | 该步结论不能由前序步骤推出（逻辑无效） |
| E06_CALCULATION_ERROR | 算术/代数运算错误（数算错） |
| E07_LOGIC_GAP | 关键中间步缺失，结论缺乏既有信息支撑 |
| E08_CONTRADICTION | 该步与先前已确立事实或题设条件矛盾 |
| E09_HALLUCINATION | 编造不被任何已知信息支持的「事实/数字/定理/步骤」 |
| UNKNOWN | 证据不足以归属上述任何一类 |

分类原则：不因「最终答案错误」本身决定类型；证据不足一律输出 `UNKNOWN`；不改动 Error Locator 的定位结果。

严格输出 JSON 对象：

```json
{
  "error_type": "E06_CALCULATION_ERROR",
  "reason": "Correct method, but 12 x 3 written as 35.",
  "confidence": 0.95
}
```

---

## 5. CAIR（Correct Answer, Invalid Reasoning）

定义：

```
CAIR = (Final Answer 正确)  AND  (process incorrect)
```

- Final Answer 是否正确：由 Answer Checker 比对 `candidate_solution` 的 Final Answer 与 `gold_answer` 决定。
- process incorrect：存在至少一个 `INCORRECT` 步骤（即非全 `CORRECT`）。

CAIR 与错误类型独立报告，两者可同时成立。

---

## 6. 结构化输出要求（强制）

所有评估产物必须严格为结构化 JSON（无 Markdown、无代码围栏、无多余文本）：

- Process Judge → JSON 数组（每步一个对象）。
- Error Locator → 明确 `localization_status` ∈ {`NO_ERROR`, `LOCATED`, `AMBIGUOUS`} 与 `first_error_step`（LOCATED 为正整数，否则 `null`）。
- Error Classifier → JSON 对象（仅 `error_type` / `reason` / `confidence`）。
- 任何最终汇总 → 与 `src/evaluator/metrics.py` 字段约定对齐的 JSON。

---

## 7. 隔离与防泄漏

- 本工作区**不得**包含任何过程 Gold 标签（如：过程正确性、错误定位状态、首错步骤、错误类型、答案无效推理等以 gold 前缀开头的字段）。
- 本工作区**不得**包含任何共识 / 标注元数据（如：各轮标注、共识状态、标注方法、构造意图、预期扰动、样本标签等）。
- 本工作区**不得**包含任何既往预测、Pilot 结果或 mismatch 分析文件。
- 评估时**不得**读取任何 Gold 文件、Pilot 结果、先前预测或 mismatch 分析。
