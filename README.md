# hy3-math-process-evaluator

A personal Rhino-Bird Open Source Practice project for mathematical reasoning, process-level evaluation and error localization powered by Hy3.

> ⚠️ **个人活动作品声明**
> 本项目是作者个人参加「犀牛鸟开源实战——混元大语言模型项目」的活动作品，**并非腾讯官方项目**，与腾讯公司无隶属或背书关系。
> 文中涉及的 Hy3 / 混元相关接口与能力，仅作为活动技术实践的调用对象使用。

---

## 项目介绍

**目标定位**：构建一个面向数学推理的「可验证场景」工具链——对大模型生成的分步骤解答进行**过程评估与错误定位**。

完整愿景管线：

```
数学题
  → Hy3 生成完整分步骤解答
  → 最终答案校验
  → 推理过程正确性评估
  → 定位第一个错误步骤
  → 错误类型分类
  → 输出结构化评估报告
```

本项目**分阶段推进**：

- **Phase 1（已完成）**：数学题 → Hy3 分步骤解答（CLI 链路）。
- **Phase 2（已完成）**：最终答案确定性验证（Answer Checker）+ 统一评测数据结构 + 评测编排层（Pipeline）+ 过程正确性评估（Process Judge）+ 错误步骤定位（Error Locator）+ 错误类型分类（Error Classifier）。
- **Phase 3（进行中）**：Benchmark 基础设施与评估器有效性验证框架（3.1）→ 指标修正与正式规模规范（3.2）。新增 `evaluate_candidate()`（不调用 Solver 的候选解答评测入口）、两类 Benchmark 数据结构、首错定位/错误分类的 `strict`/`coverage`/`on-located` 三元组指标、分组统计与离线验证集。
- **后续阶段（未实现）**：大规模 Benchmark 自动评测 / Web UI。

---

## 当前能力状态

### Phase 1（已完成）
- 通过 OpenAI 兼容接口调用 **Hy3**（`tokenhub.tencentmaas.com/v1`）生成解题结果
- 强制模型以 `Step 1 / Step 2 / ... / Final Answer` 的结构化格式输出分步骤解答
- 结构化解析函数 `parse_solution()`
- 命令行入口 `app.py`（输入题目 → 输出完整解答）
- 离线冒烟测试 `scripts/smoke_test.py`
- 配置与密钥管理：`.env.example` + `.gitignore` 已忽略 `.env`

### Phase 2（当前进行中）
✅ 已实现：
- **Answer Checker**（`src/evaluator/answer_checker.py`）：确定性最终答案验证，**不调用 LLM**，支持
  - 整数比较
  - 浮点数比较（可配置容差）
  - 简单分数（如 `1/2`）
  - 简单代数表达式等价性（基于 SymPy，如 `x^2-1` 与 `(x-1)(x+1)`）
  - 多答案集合（如 `2, 3` 与 `3, 2` 视为等价）
- **统一数据结构**（`src/schemas.py`）：`SolutionStep` / `EvaluationResult`（Pydantic）
- `solver.build_evaluation_result()`：将解析结果整理为 `EvaluationResult`
- **评测编排层**（`src/evaluator/pipeline.py`）：串联 Solver + Answer Checker，生成统一 `EvaluationResult` 并写入 `results/*.json`（确定性，不引入 LLM）
- 离线单元测试 `scripts/test_answer_checker.py`
- 离线测试 `scripts/test_pipeline.py`
- **Process Judge**（`src/evaluator/process_judge.py`，Phase 2.2）：对显式 Step 1..N 逐步判定 **CORRECT / INCORRECT / UNCERTAIN**；`process_correct` 由代码按逐步状态聚合（不信任 LLM）；Judge 使用低 temperature（0.0）降低随机性
- 离线测试 `scripts/test_process_judge.py`
- **Error Locator**（`src/evaluator/error_locator.py`，Phase 2.3）：**确定性**，完全消费 Process Judge 产出的 `step_judgments` 进行首错定位，不调用 LLM；三态 `NO_ERROR` / `LOCATED` / `AMBIGUOUS`（首个 INCORRECT 之前若出现过 UNCERTAIN 则判为 AMBIGUOUS，不武断定位）
- 离线测试 `scripts/test_error_locator.py`
- **Error Classifier**（`src/evaluator/error_classifier.py`，Phase 2.4）：仅当 `localization_status == LOCATED` 时调用 LLM 对**首个错误步骤**做根因分类，使用固定 taxonomy（E01–E09 + UNKNOWN）；`primary_error_type` 由分类结果填充；低 temperature（0.0），非法 JSON 最多重试 1 次
- `correct_answer_invalid_reasoning`：由代码确定性计算（`answer_correct is True and process_correct is False`），不调用 LLM
- 离线测试 `scripts/test_error_classifier.py`
- 错误类型定义与判定规则见 `docs/error_taxonomy.md`

### Phase 3（进行中：Benchmark 基础设施与评估器有效性验证）
✅ 已实现：
- **`evaluate_candidate()`**（`src/evaluator/pipeline.py`）：直接解析【已给定候选解答】并跑完 Step Parser → Answer Checker → Process Judge → Error Locator → Error Classifier 全链路，**不调用 Solver**，用于可复现、可审计的评估器验证
- **两类 Benchmark 数据结构**：
  - `ModelBenchmarkItem`（`data/benchmark/model_benchmark.jsonl`）：用于真正调用 Hy3 Solver 评估「模型本身」
  - `EvaluatorValidationItem`（`data/benchmark/evaluator_validation.jsonl`）：人工标注 gold，用于验证「评估器本身」的有效性
- **量化指标**（`src/evaluator/metrics.py`）：保持 7 项基础指标（`final_answer_accuracy` / `process_correct_rate` / `process_error_detection_rate` / `clean_false_positive_rate` / `ambiguous_rate` / `correct_answer_invalid_reasoning_detection_rate`，另含辅助 `clean_uncertain_rate`）；首错定位与错误分类各自拆为 `strict`（正式主指标）/ `coverage` / `on_located`(或 `on_classified`) 三元组，严格区分覆盖率与准确率，AMBIGUOUS 一律计入 strict 分母；并支持按 `difficulty` / `error_type` / `perturbation_type` / `source` 分组统计（JSON/CSV）。
- **离线验证集**：`data/benchmark/evaluator_validation.jsonl` 含 16 条人工标注样本，覆盖 3 个完全正确过程、9 类错误 taxonomy 全覆盖、3 个「答案正确但过程错误」、2 个需产出 AMBIGUOUS 的难例（gold 标签均为人工写入，非评估器自产）
- **运行与指标脚本**：`scripts/run_model_benchmark.py` / `scripts/run_evaluator_validation.py` / `scripts/calc_metrics.py`
- 离线框架测试 `scripts/test_benchmark.py`（完美评估器复现 gold → 检出类指标 100%；含 clean 误报注入验证）
- 协议与指标定义见 `docs/benchmark_protocol.md`

❌ 本轮**未实现**：
- 大规模自动数据生成与扩展评测
- Web UI

> 注：评估器验证集的 `gold_*` 标签由人工明确写入，绝不使用当前评估器自身生成的标签当作 gold（避免自证闭环）。`evaluate_candidate` 与 `evaluate` 共享同一套 `_run_judging` 子链路，行为一致。

---

## 目录结构

```
hy3-math-process-evaluator/
├── app.py                  # Phase 1 CLI 入口
├── requirements.txt        # Python 依赖
├── .env.example            # 环境变量模板（复制为 .env 后填值）
├── src/
│   ├── __init__.py
│   ├── hy3_client.py       # Hy3 API 客户端封装
│   ├── solver.py           # 解题器：题目 → 分步骤解答
│   ├── schemas.py          # 统一评测数据结构（SolutionStep / StepJudgment / ErrorLocalizationResult / ErrorClassification / EvaluationResult）
│   └── evaluator/
│       ├── __init__.py
│       ├── answer_checker.py  # 确定性最终答案验证器（Phase 2）
│       ├── pipeline.py        # 评测编排层：evaluate() 串联 Solver + Checker；evaluate_candidate() 评测给定候选解答（Phase 3.1）
│       ├── process_judge.py   # 过程正确性评估（Process Judge，Phase 2.2）
│       ├── error_locator.py   # 错误步骤定位（Error Locator，Phase 2.3，确定性）
│       ├── error_classifier.py# 错误类型分类（Error Classifier，Phase 2.4）
│       └── metrics.py         # Benchmark 指标（strict/coverage/on-located 三元组 + 分组统计，Phase 3.2）
├── prompts/
│   ├── solve_math.txt      # 解题用 system prompt 模板
│   ├── process_judge.txt   # Process Judge 用 system prompt 模板
│   └── error_classifier.txt# Error Classifier 用 system prompt 模板
├── data/
│   ├── sample_problems.txt # 示例题目
│   └── benchmark/          # Benchmark 数据（Phase 3.1 / 3.4）
│       ├── model_benchmark.jsonl       # 模型评测集（调 Solver，无 gold 过程标签）
│       ├── evaluator_validation.jsonl  # 评估器验证集（人工标注 gold，16 条）
│       └── heldout/                    # 正式 held-out 盲测集（Phase 3.4，56 条）
│           ├── heldout_ai_gold.jsonl       # AI-consensus gold（oracle，含共识元数据）
│           ├── heldout_blind.jsonl         # 盲测输入（仅 6 字段，无 gold 泄漏）
│           ├── heldout_batch{1-4}_ai_gold.jsonl
│           └── heldout_batch{1-4}_blind.jsonl
├── scripts/
│   ├── smoke_test.py          # 离线冒烟测试（解析管道）
│   ├── test_answer_checker.py # Answer Checker 单元测试
│   ├── test_pipeline.py       # 评测编排层离线测试
│   ├── test_process_judge.py # Process Judge 离线测试
│   ├── test_error_locator.py # Error Locator 离线测试
│   ├── test_error_classifier.py # Error Classifier 离线测试
│   ├── test_benchmark.py     # Benchmark 框架离线测试（Phase 3.1）
│   ├── run_model_benchmark.py   # 运行模型评测（Phase 3.1，需 API Key）
│   ├── run_evaluator_validation.py # 运行评估器验证（Phase 3.1）
│   └── calc_metrics.py       # 计算并输出八项指标（Phase 3.1）
├── results/                # 存放评测结果（pipeline 输出的 *.json 报告 / benchmark 结果）
└── docs/
    ├── error_taxonomy.md   # 错误类型 taxonomy 与判定规则
    └── benchmark_protocol.md # Benchmark 协议、指标公式、正式规模规范（72/90，Phase 3.2）
```

---

## Python 环境要求

- **Python 3.10 或更高版本**（推荐 3.10 / 3.11 / 3.12）
- 需要可访问外网以调用 Hy3 接口

---

## 安装依赖

建议使用虚拟环境：

```bash
# 1) 在项目根目录创建虚拟环境
python -m venv .venv

# 2) 激活虚拟环境（按你使用的终端选择【其中一种】命令，不要混用）

# —— 方式 A：PowerShell ——
.venv\Scripts\Activate.ps1
# 若提示“无法加载脚本 / 禁止运行”，先执行一次：
# Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# —— 方式 B：Git Bash（含 VS Code 内置终端选择 Git Bash 时）——
source .venv/Scripts/activate

# 3) 安装依赖
pip install -r requirements.txt
```

`requirements.txt` 依赖：

- `openai>=1.40.0`：调用 Hy3（兼容 OpenAI 接口）
- `python-dotenv>=1.0.1`：加载 `.env` 环境变量
- `sympy>=1.12`：Answer Checker 的代数等价判断
- `pydantic>=2.0`：统一评测数据结构

---

## .env 配置方法

1. 复制模板：

   ```bash
   cp .env.example .env
   ```

2. 编辑 `.env`，填入你的真实 API Key：

   ```dotenv
   HY3_API_KEY=你的真实Key
   HY3_BASE_URL=https://tokenhub.tencentmaas.com/v1
   HY3_MODEL=hy3
   ```

3. `.env` 已在 `.gitignore` 中被忽略，**请勿将真实 Key 提交到 GitHub**。

> 安全说明：本项目**绝不硬编码**任何密钥；所有敏感配置仅通过环境变量注入。

---

## 运行方法

```bash
python app.py
```

按提示输入一道数学题，例如：

```
请输入数学题: Solve x^2 - 5x + 6 = 0.
```

程序将调用 Hy3 并打印完整的分步骤解答。

**离线冒烟测试**（无需 API Key，验证本地解析管道）：

```bash
python scripts/smoke_test.py
```

**调用评测编排层**（Phase 2.1，需真实 Hy3 API Key）：

```python
from src.evaluator.pipeline import evaluate

result = evaluate(
    "Solve x^2 - 5x + 6 = 0.",
    gold_answer="2, 3",        # 标准答案，交由 Answer Checker 做确定性比对
)
print(result.answer_correct)   # True / False
# 同时会在 results/<problem_id>.json 生成结构化报告
```

**评测编排层离线测试**（无需 Key）：

```bash
python scripts/test_pipeline.py
```

**Benchmark 框架测试**（无需 Key，离线验证指标与数据）：

```bash
python scripts/test_benchmark.py
```

**评估器有效性验证**（Phase 3.1，需真实 Hy3 API Key 才能在线跑 Judge/Classifier；逻辑可用 fake client 离线验证）：

```bash
python scripts/run_evaluator_validation.py
python scripts/calc_metrics.py results/evaluator_validation_results.jsonl
```

**模型评测**（Phase 3.1，需真实 Hy3 API Key，真正调用 Solver）：

```bash
python scripts/run_model_benchmark.py
python scripts/calc_metrics.py results/model_benchmark_results.jsonl
```

---

## Held-out 盲测基准（Phase 3.4）

正式 held-out 盲测集位于 `data/benchmark/heldout/`，共 **56** 条（Batch 1–4 各 14 条），用于评估器 v1 的盲测主结果。

> **标注方法（重要）**：The held-out process labels are generated using a multi-pass Hy3 AI-consensus annotation protocol.
> 即：Held-out 过程标签采用多轮 Hy3 **AI 共识标注**生成，**并非人工 Gold 标注**。
> 每条样本在 `heldout_ai_gold.jsonl` 中以 `annotation_method = AI_CONSENSUS` 标记（绝不使用 `HUMAN_CONFIRMED` / `human_gold` / `human_annotation` 等表述）。
> 三路独立标注（严格审查员 / 独立第二审查员 / 怀疑性审查员）经共识裁决（UNANIMOUS / MAJORITY_CONFIRMED / LOW_CONSENSUS）后产出最终 `gold_*` 标签。

- `heldout_ai_gold.jsonl`：正式 AI-consensus gold（oracle），含 `gold_*` 字段及共识元数据（`consensus_status` / `agreement_count` / `pass_a/b/c` / `adjudicator_reason` / `annotation_method=AI_CONSENSUS`）。
- `heldout_blind.jsonl`：实际喂给模型的盲测输入，**仅含 6 个字段**（`id` / `problem` / `gold_answer` / `candidate_solution` / `difficulty` / `domain`），不含任何 `gold_*` 过程标签、`consensus_*`、`pass_*`、`annotation_*` 以及构造辅助字段（`construction_intent` / `intended_perturbation` / `tags`），防止评估器在已知标签上被间接调参。
- 统计：`results/ai_gold_summary.json` 与 `results/batch{1-4}_ai_gold_summary.json`（术语统一为 “multi-pass AI annotation agreement”，非 human agreement）。

### Limitations

> 当前 held-out gold 使用 **AI-consensus pseudo-gold**，尚未完成独立人工标注一致性验证。
> 在获得人工复核一致率之前，held-out 主结果应视为评估器能力的「初步指示」，而非最终基准成绩。

---

## 后续阶段规划（尚未实现）

| 模块 | 职责 | 状态 |
| --- | --- | --- |
| Benchmark（大规模） | 扩展评测集与量化指标、自动评测、分组聚合 | 🚧 基础设施已完成，待扩展规模 |
| Web UI | 可视化交互界面 | 🚧 未开始 |

> 注：Phase 2 的 Solver / Answer Checker / Process Judge / Error Locator / Error Classifier 与 Phase 3.1 的 Benchmark 基础设施均已完成，见上文「当前能力状态」。

---

## Run the Demo

运行交互式 Web Demo（Streamlit）：

```bash
streamlit run app.py
```

说明：
- 内置演示案例（Load Example）**无需 API Key 即可完整展示**「最终答案检查 + 过程评估 + 首错定位 + 错误分类 + CAIR 检测」全流程。
- **Solve + Evaluate（实时）模式**与自定义输入的实时步骤级 Process Judge 需要配置 `HY3_API_KEY`。
  - Key 仅从环境变量或 Streamlit secrets 读取，绝不硬编码、打印或落盘。
  - 复制 `.env.example` 为 `.env` 并填入 `HY3_API_KEY` 即可启用实时推理；未配置时页面会明确提示，且**不会伪造任何实时推理结果**。
- Demo 仅调用已冻结的 `evaluator-v1` 能力，不修改评测算法 / prompt / taxonomy / 正式 metrics。

---

## 许可证

[MIT](LICENSE) © 2026 愚者
