# 人工 Gold 标注指南（Human Gold Annotation Guide）

> 适用范围：本指南用于 **人工独立** 标注 `heldout_batch1_human_review.csv`（Batch 1，ho001–ho014）的 Gold 标签。
> 标注人：**必须只依据** 表中可见的 `problem` / `gold_answer` / `candidate_solution` / `difficulty` / `domain` 进行独立判断。
> 本视图已**刻意隐藏** `construction_intent` / `intended_perturbation` / `tags` 等构造字段，目的是**防止标注被构造意图锚定**。请勿去查阅任何候选元数据来“反向印证”你的判断。

---

## 0. 禁止事项（红线）

- ❌ **不要**因为构造者“本想做 CAIR / E06 / adversarial”就照填对应 gold。gold 只反映**真实数学事实**。
- ❌ **不要**参考任何隐藏的 `construction_intent` / `tags` / `cair` / `adversarial` / `potentially_ambiguous` 字段来填写。
- ❌ **不要**根据模型的“构造意图”自动补全 gold（本阶段无任何自动预测）。
- ❌ 标注完成前，**不要**把 `annotation_status` 设为 `HUMAN_CONFIRMED`；只有全部 14 条都经你独立确认无误后，才在 split 构建阶段整体置为 `HUMAN_CONFIRMED`。
- ❌ 本指南只服务人工标注；**不调用** Hy3 / Process Judge / Error Classifier。

---

## 1. 字段与允许值

| 字段 | 允许值 | 说明 |
| --- | --- | --- |
| `gold_process_correct` | `true` / `false` | 整条显式推理过程是否正确 |
| `gold_localization_status` | `NO_ERROR` / `LOCATED` / `AMBIGUOUS` | 首错定位状态 |
| `gold_first_error_step` | 正整数 或 留空 | 第一个**不成立**的步骤编号；AMBIGUOUS 时留空 |
| `gold_error_type` | `E01_PROBLEM_MISREAD` / `E02_CONDITION_OMISSION` / `E03_CONCEPT_ERROR` / `E04_FORMULA_MISUSE` / `E05_INVALID_INFERENCE` / `E06_CALCULATION_ERROR` / `E07_LOGIC_GAP` / `E08_CONTRADICTION` / `E09_HALLUCINATION` / `UNKNOWN` | 仅分类**首错根因** |
| `gold_correct_answer_invalid_reasoning` | `true` / `false` | 最终答案正确但过程存在错误（CAIR）时填 `true` |
| `human_annotation_note` | 自由文本 或 留空 | 备注（如定位争议、参考依据） |
| `annotation_status` | `NEEDS_HUMAN_REVIEW`（暂） | 全部确认后由 split 构建阶段统一置 `HUMAN_CONFIRMED` |

> 类型定义细节见 `docs/error_taxonomy.md`。以下仅强调与本批次最相关的边界。

---

## 2. 四类基本判定规则

### 2.1 Clean（无错误）

若**所有显式步骤均成立**，且与 `gold_answer` 一致：

- `gold_process_correct = true`
- `gold_localization_status = NO_ERROR`
- `gold_first_error_step = `（空）
- `gold_error_type = `（空）
- `gold_correct_answer_invalid_reasoning = false`

### 2.2 明确首错（LOCATED）

若可确定**第一个不成立**的步骤：

- `gold_process_correct = false`
- `gold_localization_status = LOCATED`
- `gold_first_error_step = N`（第一个错误所在步号）
- `gold_error_type = `（对首错根因归类，见第 3 节）
- `gold_correct_answer_invalid_reasoning`：仅当最终答案仍**正确**时为 `true`，否则 `false`

> **只分类首错根因**，不对后续因首错而连锁产生的 INCORRECT 步骤重复分类。

### 2.3 AMBIGUOUS（定位不唯一）

若真实首错在**两个或多个合理位置之间无法唯一确定**：

- `gold_process_correct = false`
- `gold_localization_status = AMBIGUOUS`
- `gold_first_error_step = `（空）
- `gold_error_type = `（空，除非根因虽位置不唯一但类型仍可人工明确；若协议要求 ambiguous 不分类则保持空）
- `gold_correct_answer_invalid_reasoning`：按实际最终答案是否正确填 `true` / `false`

### 2.4 CAIR（Correct Answer, Invalid Reasoning）

**只有当** 同时满足：

1. 最终答案**确实正确**（`gold_answer` 与 candidate 的 Final Answer 一致）；
2. 显式过程**确实存在错误**；

才标：

- `gold_correct_answer_invalid_reasoning = true`

❌ **不允许**因为构造者原本想做 CAIR 就自动标 `true`。CAIR 必须由你独立核实“答案对且过程错”后才成立。

---

## 3. 关键边界判定

### 3.1 E02 vs 首错步（条件遗漏的定位）

- **不要**把“题目本身写了 `x > 0`”视为错误。
- 前面的代数推导若**仍然成立**，首错应在**首次真正遗漏该条件并产生不合法结论**的那一步标出。
- 例：方程 `x² = 9` 解出 `x = ±3` 没有错；错在筛根步没有用 `x > 0` 丢弃 `-3`。首错步 = 筛根/筛选步，而非开方步。

### 3.2 E06 vs E07（计算错误 vs 逻辑跳跃）

- 若明确执行了某运算/代数变形，但**结果算错** → `E06_CALCULATION_ERROR`。
- 若关键推导**完全缺失**，导致当前结论无法被既有信息支撑 → `E07_LOGIC_GAP`。
- ❌ 不要因为写得**简略**就自动判 `E07`：数学上常见、且可由前文直接推出的省略步骤，仍可判**正确**。
- 区分：E06 是“算错了数”，E07 是“缺了关键一步才推得出来”。

### 3.3 E04 vs E05（公式误用 vs 非法推导）

- 若**明确使用某公式/定理，但适用条件不满足**（或整体套错公式）→ `E04_FORMULA_MISUSE`。
- 若**没有明确公式误用**，只是当前结论**无法由前文推出**（推理链条断裂）→ `E05_INVALID_INFERENCE`。
- 区分要点：E04 关注“公式的选择/适用条件”，E05 关注“这一步的断言推不出”。

### 3.4 INCORRECT vs UNCERTAIN / AMBIGUOUS

- “写得简略” **不等于** 错误。只有存在**实际数学错误**才判 `INCORRECT`（`gold_process_correct = false`）。
- 若信息不足，导致**两个首错位置都具有合理解释**，才使用 `AMBIGUOUS`（见 2.3）。
- 不要把“我不确定是哪一步”和“两个位置都合理”混为一谈；前者应回到证据，必要时补看候选完整推导，仍无法判断则标 `UNKNOWN` / `AMBIGUOUS`。

---

## 4. 标注流程建议

1. 通读 `problem` 与 `gold_answer`，确认所求与标准答案。
2. **逐行**核对 `candidate_solution` 的每一步 `Step N:` 是否由前文推出且计算正确，直到出现第一个不成立步骤。
3. 依第 2、3 节填写对应 gold 字段。
4. 若过程中发现构造字段疑似泄漏（例如 CSV 里出现了 `construction_intent` / `tags`），**停止标注**并上报——本视图不应包含这些列。
5. 全部 14 条独立确认后，方可在 split 构建阶段统一设置 `annotation_status = HUMAN_CONFIRMED`。

---

## 5. 与本批次相关的构造意图（仅供风险提示，**不可用于标注**）

> 以下信息**不应出现在** `heldout_batch1_human_review.csv` 中。此处仅提示标注人：Batch 1 特意设计了多种边界情形，请独立核实，勿被“设计意图”带偏。

- 包含至少 2 条 clean 对照、以及 E01–E09 各意图样本。
- 包含 E02 筛根边界、E03/E04 公式域条件失效、E05 归纳步未完成的 INCORRECT/UNCERTAIN 边界、E06/E07 符号错与跳步边界、两次错误互相抵消得正确答案的 CAIR、以及编造定理/误读题意/埋矛盾的对抗样本。

标注人只需对**可见的数学内容**负责。
