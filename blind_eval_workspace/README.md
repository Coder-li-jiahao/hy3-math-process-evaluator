# Blind Evaluation Workspace (Phase 3.5A)

一个**完全隔离**的盲测评估工作区。本目录仅包含正式盲测必需文件，不含任何 Gold 过程标签、共识元数据或生成意图信息。

## 目录内容

```
blind_eval_workspace/
├── heldout_blind.jsonl              # 56 条正式盲测样本（仅 id/problem/gold_answer/candidate_solution/difficulty/domain）
├── process_judge.txt                # 冻结 evaluator-v1（禁止修改）
├── error_classifier.txt             # 冻结 evaluator-v1（禁止修改）
├── error_taxonomy.md                # 冻结 evaluator-v1（禁止修改）
├── blind_evaluation_instructions.md # 评估协议（不含任何样本 Gold）
└── README.md                        # 本文件
```

## 关键事实

- **数据来源**：`heldout_blind.jsonl` 由 `data/benchmark/heldout/heldout_blind.jsonl` 复制，不可编辑。
- **冻结文件**：`process_judge.txt` / `error_classifier.txt` / `error_taxonomy.md` 为 evaluator-v1 冻结版本，复制自 `prompts/` 与 `docs/`，且已校验字节一致，**不允许修改**。
- **样本量**：恰好 **56** 条 held-out 样本。
- **每条字段**（严格白名单 6 字段）：

  ```
  id, problem, gold_answer, candidate_solution, difficulty, domain
  ```

  - `gold_answer` 允许出现，仅供 Answer Checker 判定最终答案是否正确；任何**过程 Gold** 均不得出现。
- **无 Gold**：本目录不含任何 Gold 数据文件、任意过程 Gold 标签（gold 前缀字段）、各轮标注、共识状态、标注方法、构造意图、预期扰动、样本标签，也不含 `results/`、候选构造文件或任何既往预测 / mismatch 分析。

## 使用方式

评估器（evaluator-v1）在运行时读取本目录的 `heldout_blind.jsonl` 与三个冻结 Prompt/Taxonomy 文件，按 `blind_evaluation_instructions.md` 的协议逐步评估，**全程不接触任何 Gold**。

## 隔离校验

进入正式盲测前，已对 `blind_eval_workspace/` 全目录扫描，确认不存在任何过程 Gold 标签（如过程正确性、错误定位、首错步骤、错误类型、答案无效推理等 gold 前缀字段）、各轮标注、共识状态、标注方法、构造意图、预期扰动或样本标签，也不含任何 Gold 数据文件、既往预测或 mismatch 分析。

扫描结果：**PASS**（无泄漏）。
