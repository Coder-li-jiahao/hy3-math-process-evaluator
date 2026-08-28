# Benchmark 协议与指标定义（Phase 3.1 / 3.2）

本文档定义本项目的 Benchmark 数据结构、量化指标与正式规模规范。当前代码已具备
**基础设施 + 小规模人工验证 demo**（16 条验证 + 3 条模型），尚未扩展到正式规模
（见 §5 / §6）。

> **Phase 3.4A（盲测 held-out）**：评估器已冻结为 `evaluator-v1`（冻结文件见
> `docs/blind_evaluation_protocol.md`，其中定义了 Blind/Gold 双文件机制、
> `gold_localization_status` 枚举与防泄漏校验流程）。16 条 Pilot/Dev Set 不可作为
> 最终 held-out 主结果。

> **标注来源说明（Phase 3.4A held-out）**：`data/benchmark/heldout/` 的 56 条 held-out 过程标签由**多轮 Hy3 AI 共识标注**生成（`annotation_method = AI_CONSENSUS`），**并非人工 Gold 标注**；而 `evaluator_validation.jsonl`（16 条）才是人工标注 gold，专门用于验证评估器本身。两者用途不同，请勿混淆。
> 当前 held-out gold 属 **AI-consensus pseudo-gold**，尚未完成独立人工标注一致性验证。

---

## 1. 两类数据

### 1.1 ModelBenchmarkItem（`data/benchmark/model_benchmark.jsonl`）

用于评估**模型本身**（真正调用 Hy3 Solver 生成解答）。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | str | 题目标识 |
| `problem` | str | 数学题 |
| `gold_answer` | str | 标准答案（交由 AnswerChecker 做确定性比对） |
| `difficulty` | str | 难度（easy/medium/hard） |
| `source` | str | 来源（如 demo / aime / math） |
| `source_id` | str | 来源内部编号（可选） |
| `reference_solution` | str | 参考解答（可选，透传给 Judge/Classifier） |
| `tags` | list[str] | 标签（可选，如 `["algebra"]`） |

> 注意：模型评测集**不含 gold 过程标签**，因此 `calc_metrics` 中任何依赖 gold 过程标签的指标（定位/分类/误报/cair 等）会返回 `null`。模型集仅用于观察模型在真实生成下的答案准确率与过程错误分布。

### 1.2 EvaluatorValidationItem（`data/benchmark/evaluator_validation.jsonl`）

用于验证**评估器本身**的有效性（不调用 Solver，喂入预设候选解答）。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | str | 题目标识 |
| `problem` | str | 数学题 |
| `gold_answer` | str | 标准答案 |
| `candidate_solution` | str | 预先写好的候选解答（含 `Step 1..N` 与 `Final Answer`） |
| `gold_process_correct` | bool | 人工标注：该候选过程是否完全正确 |
| `gold_first_error_step` | int \| null | 人工标注：首个错误步骤；无明确首错（应为 AMBIGUOUS）时填 `null` |
| `gold_error_type` | str \| null | 人工标注：首错根因（固定 taxonomy，如 `E06_CALCULATION_ERROR`）；无明确首错时填 `null` |
| `gold_correct_answer_invalid_reasoning` | bool | 人工标注：是否「答案正确但过程无效」 |
| `difficulty` | str | 难度 |
| `perturbation_type` | str | 扰动类型（如 `calculation` / `condition_omission` / `uncertain_then_wrong`） |
| `source` | str | 来源 |
| `tags` | list[str] | 交叉标签：`cair`（答案对过程错）、`adversarial`（对抗扰动）、`intentionally_difficult`（刻意困难）；这些**不改动**错误 taxonomy，只用于切片分析 |

> **关键约束（gold 真实性）**：`gold_*` 必须由人工明确写入，**不得用当前评估器自身生成的标签当作 gold**（避免自证闭环）。所有正式 gold 标签须人工确定。

---

## 2. 端到端链路

```
ModelBenchmarkItem    → evaluate()            → Solver → Answer Checker → Judge → Locator → Classifier
EvaluatorValidationItem → evaluate_candidate() → [无Solver] → Answer Checker → Judge → Locator → Classifier
```

`evaluate_candidate()` 与 `evaluate()` 共享同一套 `_run_judging` 子链路，唯一区别是前者直接解析传入的 `candidate_solution`，**绝不调用 Solver**，从而保证评测可复现、可审计。

---

## 3. 指标定义与公式

设预测值来自 `EvaluationResult`，gold 来自 `EvaluatorValidationItem`。`n` 为总题数。

### 3.1 保持的现有指标（7 项）

| 指标 | 公式 | 说明 |
| --- | --- | --- |
| `final_answer_accuracy` | `#(answer_correct) / n` | 模型最终答案准确率 |
| `process_correct_rate` | `#(process_correct == True) / n` | 预测过程正确的比例 |
| `process_error_detection_rate` | 在 `gold_process_correct==False` 的题中，`#(predict process_correct==False) / #(gold 错误)` | 过程错误**召回** |
| `clean_false_positive_rate` | 在 `gold_process_correct==True` 的题中，`#(pred process_correct==False) / #(gold 正确)` | clean 样本**误报率** |
| `ambiguous_rate` | `#(localization_status == AMBIGUOUS) / n` | 模糊率，单独统计 |
| `correct_answer_invalid_reasoning_detection_rate` | 在 `gold_cair==True` 的题中，`#(pred cair==True) / #(gold cair)` | 「答案正确但过程无效」检出率 |
| `clean_uncertain_rate`（辅助） | 在 `gold_process_correct==True` 的题中，`#(pred process_correct is None) / #(gold 正确)` | clean 样本**不确定率**，不与误报率混淆 |

> AMBIGUOUS 的预测既不计入「正确定位」，也不计入「误报」；它只影响 `ambiguous_rate`。
> 分母为 0 时指标返回 `null`（无定义），而非抛错。

### 3.2 首错定位：strict / coverage / on_located 三元组（Phase 3.2）

为严格区分「覆盖率」与「准确率」，首错定位拆为三个指标：

| 指标 | 公式 | 性质 |
| --- | --- | --- |
| `first_error_localization_accuracy_strict` **（正式主指标）** | 分母 = 所有 `gold_first_error_step != None` 的样本；分子 = `pred.first_error_step == gold` | 主定位指标 |
| `localization_coverage` | 分母 = 所有 `gold_first_error_step != None` 的样本；分子 = `localization_status == "LOCATED"` | 覆盖率 |
| `first_error_localization_accuracy_on_located`（辅助） | 分母 = `gold_first_error_step != None` **且** `localization_status == "LOCATED"`；分子 = `pred.first_error_step == gold` | 仅 LOCATED 子集精度 |

**关键约定**：若预测为 AMBIGUOUS（`first_error_step=None`），其 `first_error_step` 不等于 gold 整数位置，自然计为「未正确定位」，且**从不被移出 `strict` 的分母**。这正是 `strict` 与 `coverage` / `on_located` 的本质区别——后两者允许用 LOCATED 子集「豁免」掉难例，会系统性高估真实定位能力，因此**不能取代 `strict` 作为正式报告主指标**。

### 3.3 错误分类：strict / coverage / on_classified 三元组（Phase 3.2）

| 指标 | 公式 | 性质 |
| --- | --- | --- |
| `error_classification_accuracy_strict` **（正式主指标）** | 分母 = 所有具有 `gold_error_type` 的错误样本；分子 = `pred.primary_error_type == gold` | 主分类指标 |
| `classification_coverage` | 分母 = 所有具有 `gold_error_type` 的样本；分子 = `localization_status == "LOCATED"` | 覆盖率 |
| `error_classification_accuracy_on_classified`（辅助） | 分母 = `gold_error_type != None` **且** `localization_status == "LOCATED"`；分子 = `pred.primary_error_type == gold` | 仅 LOCATED 子集精度 |

**关键约定**：若因 AMBIGUOUS / 未定位等原因没有输出分类（`primary_error_type` 为 `None`），**应在 `strict` 中计为错误，而不能从分母删除**。只有 `strict` 才如实反映「评估器面对全部错误样本时的分类能力」。

> 旧名 `first_error_localization_accuracy` / `error_classification_accuracy` 保留为严格值的向后兼容别名（数值等价），新代码请改用 `*_strict`。

---

## 4. 运行方法

```bash
# 评估器有效性验证（离线可跑，需注入 judge/classifier client；在线则需 HY3_API_KEY）
python scripts/run_evaluator_validation.py
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl

# 模型评测（需 HY3_API_KEY，真正调用 Solver）
python scripts/run_model_benchmark.py
python scripts/calc_metrics.py results/model_benchmark_results.jsonl
```

分组统计（仅输出 JSON/CSV，无可视化）：

```bash
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group difficulty
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group error_type
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group perturbation_type
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group source
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl --group difficulty --csv --out diff.csv
```

单元测试：

```bash
python scripts/test_benchmark.py
```

---

## 5. 正式 Evaluator Validation Set 规范（目标 72 条）

用于稳定衡量评估器本身的定位/分类能力。**所有 gold 标签必须人工确定，禁止使用当前评估器自身预测作为 gold。**

### 5.1 规模与构成

| 类别 | 目标数量 | 说明 |
| --- | --- | --- |
| `clean`（过程完全正确） | **12** | `gold_process_correct=True`，`gold_first_error_step=null` |
| `E01_PROBLEM_MISREAD` | **≥ 6** | 题意误读 |
| `E02_CONDITION_OMISSION` | **≥ 6** | 条件遗漏 |
| `E03_CONCEPT_ERROR` | **≥ 6** | 概念错误 |
| `E04_FORMULA_MISUSE` | **≥ 6** | 公式误用 |
| `E05_INVALID_INFERENCE` | **≥ 6** | 非法推导 |
| `E06_CALCULATION_ERROR` | **≥ 6** | 计算错误 |
| `E07_LOGIC_GAP` | **≥ 6** | 逻辑跳步 |
| `E08_CONTRADICTION` | **≥ 6** | 自相矛盾 |
| `E09_HALLUCINATION` | **≥ 6** | 幻觉 |
| **合计** | **~72（至少 72）** | 12 + 9×6 = 66 为底线，建议每类略多以留出交叉标签余量 |

### 5.2 交叉标签（不改动 taxonomy）

`tags` 字段承载三类**交叉属性**，与 E01–E09 正交，可叠加：

- `cair`（correct-answer-invalid-reasoning，答案对但过程错）：**至少 10 条**。
- `adversarial`（对抗扰动，如刻意诱导错误结论、干扰信息）：**至少 8 条**。
- `intentionally_difficult`（刻意困难，如多步/高阶/边界情形）：**至少 6 条**。

> 类别标签（E01–E09）与交叉标签相互独立：一条样本可以同时是 `E06_CALCULATION_ERROR` 且 `adversarial` 且 `cair`。

### 5.3 约束

- 所有 gold 标签（含 `gold_first_error_step` / `gold_error_type` / `gold_correct_answer_invalid_reasoning`）必须**人工写入**。
- **禁止使用当前评估器自己的预测结果作为 gold**（避免自证闭环）。
- 至少包含若干 `gold_first_error_step=null` 的 AMBIGUOUS 难例（如 CORRECT 之后出现 UNCERTAIN 再 INCORRECT），用于校验 `strict` 不把这些样本移出分母。

---

## 6. 正式 Model Benchmark 规范（目标 90 条）

用于评估**模型本身**在数学解题上的表现（真实调用 Solver 生成解答）。

### 6.1 规模与难度分布

| 难度 | 数量 |
| --- | --- |
| Easy | **30** |
| Medium | **30** |
| Hard | **30** |
| **Total** | **90** |

### 6.2 每条必存字段

| 字段 | 说明 |
| --- | --- |
| `source` | 来源（如 `aime` / `math` / `gsm8k` / `demo`） |
| `source_id` | 来源内部编号（用于回溯，如 AIME 2024 Problem 12） |
| `difficulty` | easy / medium / hard |
| `problem` | 数学题 |
| `gold_answer` | 标准答案 |

> 模型评测集**不含** `gold_process_correct` / `gold_first_error_step` / `gold_error_type` 等过程标签。

### 6.3 第三方数据集许可

若第三方数据集（AIME / MATH / GSM8K 等）的再发布许可不明确：

- **优先保存** `source` / `source_id` 与**构建脚本**（从官方源拉取并转成本项目 JSONL 的程序），**不直接把完整题库复制进仓库**。
- 在 `data/benchmark/` 下仅保留构建脚本与「索引清单」（source + source_id + difficulty + gold_answer 摘要），完整 `problem` 文本在运行脚本时按需从官方源或本地缓存注入。
- 若许可允许且来源稳定，可缓存题目文本到非入库目录（如 `data/benchmark/cache/`，并在 `.gitignore` 中忽略），避免每次运行都请求外部源。

---

## 7. 如何扩展成正式 Benchmark

1. **扩充验证集到 72 条**：按 §5 比例覆盖 12 clean + E01–E09 各 ≥6 + 交叉标签（cair≥10 / adversarial≥8 / intentionally_difficult≥6），全部人工标注。
2. **扩充模型集到 90 条**：按 §6 难度分布，优先接入 AIME / MATH / GSM8K，遵循第三方许可（§6.3）。
3. **多模型 / 多温度**：对外暴露的 client 可替换为不同模型或不同温度，对比评估器稳定性。
4. **分组聚合报告**：在 `calc_metrics` 之上按 `difficulty` / `error_type` / `perturbation_type` / `source` 分组聚合，定位评估器弱项（见 §4 命令）。
5. **人工复核回路**：对评估器与 gold 不一致的样本建立人工复审流程，迭代修正 taxonomy 与 prompt。
6. **规模与成本**：大规模时建议分批、并发调用、缓存 Judge/Classifier 输出，并对 API 失败做断点续跑。

> 本阶段（Phase 3.2）**不实现** Web UI 与大规模自动数据生成；上述扩展留待后续阶段。
