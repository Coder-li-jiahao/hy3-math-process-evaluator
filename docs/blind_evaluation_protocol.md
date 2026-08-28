# Blind Held-out Evaluation Protocol (Phase 3.4A)

本文件定义「盲测 held-out」评估协议，目标是让 Phase 3.3 的 16 条 Pilot/Dev Set 与后续正式 held-out 彻底分离，避免评估器在已知 gold 标签上被间接调参。

> **当前发布状态说明**：本文件描述的是「人工确认（HUMAN_CONFIRMED）」的原始设计流程。实际首版 held-out（Phase 3.4-AUTO）已改为**全自动 AI 共识标注**：过程标签由多轮 Hy3 AI-consensus 生成，样本以 `annotation_method = AI_CONSENSUS` 标记，**不含 `HUMAN_CONFIRMED` / `human_annotation_note`**。请以 `docs/benchmark_protocol.md` 与 `README.md` 的「Held-out 盲测基准」小节为准。

## 1. Evaluator 版本冻结（evaluator-v1）

以下三个文件在本阶段（含后续 held-out 正式评测）**禁止修改**，构成评估器 v1 基线：

- `prompts/process_judge.txt`
- `prompts/error_classifier.txt`
- `docs/error_taxonomy.md`

评估器版本标记：

```
evaluator_version = "evaluator-v1"
pilot_size        = 16      # Phase 3.3 Pilot / Dev Set
heldout_target_size = 56    # 正式 held-out
total             = 72      # 16 + 56
```

**重要**：16 条 Pilot/Dev Set 只能作为 sanity check，其成绩**不能**作为最终 held-out 主结果。即使后续据此调整 Prompt，也必须使用独立的 held-out 测量。

## 2. Blind / Gold 双文件机制

目录：`data/benchmark/heldout/`

| 文件 | 角色 | 何时生成 | 是否含 gold |
|------|------|----------|-------------|
| `heldout_candidates.jsonl` | 构造阶段数据 | 数据构造期 | **禁止**含 `gold_*` |
| `heldout_gold.jsonl` | 人工确认后的 oracle | 人工复核后 | 仅 oracle 字段 |
| `heldout_blind.jsonl` | 评估时实际喂给模型的文件 | 由 build 工具生成 | **禁止**含任何 `gold_*` / 构造辅助信息 |

### 2.1 heldout_candidates.jsonl（构造阶段）

可包含（构造辅助，**非最终 gold**）：

```
id, problem, gold_answer, candidate_solution,
difficulty, source,
construction_intent, intended_perturbation, tags,
annotation_status
```

- `construction_intent` / `intended_perturbation` 仅为构造辅助，**不得**作为最终人工 gold。
- 不得出现任何 `gold_*` 字段。

### 2.2 heldout_gold.jsonl（人工确认后）

至少包含：

```
id
gold_process_correct
gold_localization_status
gold_first_error_step
gold_error_type
gold_correct_answer_invalid_reasoning
human_annotation_note
annotation_status
```

- 只有 `annotation_status == "HUMAN_CONFIRMED"` 的样本才允许进入正式 split。
- **禁止**使用评估器预测结果生成 gold。

### 2.3 heldout_blind.jsonl（评估期可见）

严格白名单字段：

```
id
problem
gold_answer
candidate_solution
reference_solution   # 可选
```

**禁止**包含：

```
gold_process_correct
gold_localization_status
gold_first_error_step
gold_error_type
gold_correct_answer_invalid_reasoning
construction_intent
intended_perturbation
human_annotation_note
annotation_status
```

也不得包含任何明显暗示错误类别的文件名、tags 或描述。

## 3. gold_localization_status 枚举（正式 benchmark 必需）

固定枚举：`NO_ERROR` / `LOCATED` / `AMBIGUOUS`

原因：`gold_first_error_step = None` 有两种含义——「确实没有错误」或「确实存在错误但首错无法唯一确定」。正式数据必须显式用 `gold_localization_status` 区分二者，不能只靠 `None`。

## 4. 工具链

### 4.1 build_blind_split.py

从「人工确认后的」候选/标注数据生成盲测双文件：

```
# 直接提供已确认的 gold jsonl
python scripts/build_blind_split.py \
    --candidates data/benchmark/heldout/heldout_candidates.jsonl \
    --gold data/benchmark/heldout/heldout_gold.jsonl

# 或由人工填写并确认的标注模板 CSV 转换（必须全部 HUMAN_CONFIRMED）
python scripts/build_blind_split.py \
    --candidates data/benchmark/heldout/heldout_candidates.jsonl \
    --from-csv data/benchmark/heldout/heldout_annotation_template.csv
```

防泄漏规则：

- 只要存在任意一条 gold 的 `annotation_status != HUMAN_CONFIRMED`，直接拒绝。
- blind 文件只保留白名单字段，其余一律丢弃。

### 4.2 validate_blind_split.py

静态防泄漏校验，发现违规立即以非零状态退出：

```
python scripts/validate_blind_split.py \
    --blind data/benchmark/heldout/heldout_blind.jsonl \
    --gold data/benchmark/heldout/heldout_gold.jsonl
```

校验项：

1. blind 与 gold 文件均存在；
2. 两者 ID 集合完全一致（无缺失 / 无多余）；
3. blind 内部、gold 内部均无重复 ID；
4. blind 的字段是白名单子集；
5. blind 中不存在任何以 `gold_` 开头的字段；
6. blind 中不存在构造辅助字段（`construction_intent` / `intended_perturbation` / `human_annotation_note`）；
7. gold 中每条 `annotation_status` 均为 `HUMAN_CONFIRMED`；
8. blind 行数 == gold 行数（由 2/3 推出）。

## 5. 人工确认流程（HUMAN_CONFIRMED）

```
heldout_candidates.jsonl
        │
        ▼
人工逐条审阅 heldout_annotation_template.csv
（仅依据 problem + candidate_solution，不参考评估器输出）
        │
        ▼
填写 gold_* 列 + human_annotation_note
并将 annotation_status 置为 HUMAN_CONFIRMED
        │
        ▼
build_blind_split.py  --from-csv  (拒绝任何 NEEDS_HUMAN_REVIEW)
        │
        ▼
validate_blind_split.py  (Gold 泄漏即报错)
        │
        ▼
heldout_blind.jsonl / heldout_gold.jsonl  ← 仅此才可用于正式评测
```

禁止：

- 用评估器预测结果生成 gold；
- 自动把 `NEEDS_HUMAN_REVIEW` 升级为 `HUMAN_CONFIRMED`；
- 查看预测结果后反写 gold。

## 6. 与现有 metrics 的兼容性

`heldout_gold.jsonl` 的字段名与 `src/evaluator/metrics.py` 完全对齐：

- `gold_process_correct`
- `gold_first_error_step`
- `gold_error_type`
- `gold_correct_answer_invalid_reasoning`
- （新增）`gold_localization_status` —— 供人工/脚本区分「无错误」与「错误但不可唯一定位」。

因此正式 held-out 评测可直接复用现有 `calc_metrics.py` 与 `analyze_mismatches.py`，无需改动核心算法。
