"""Benchmark 框架离线测试（Phase 3.1）。

不调用真实 Hy3 API，全部使用 gold-driven 的 fake client 验证：
1. evaluate_candidate 接线正确（不调用 Solver，直接解析候选解答）
2. metrics 八项指标公式正确（独立单元校验）
3. run_evaluator_validation 端到端：用「完美评估器」复现 gold → 全部检出类指标 100%
4. 「有 bug 的评估器」：1 个 clean 样本被误报 → clean_false_positive_rate=1/3，且不影响其他指标

运行：python scripts/test_benchmark.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from src.solver import parse_solution
from src.evaluator.pipeline import evaluate_candidate
from src.evaluator.metrics import (
    record_from_eval_result,
    compute_all_metrics,
    first_error_localization_accuracy_strict,
    localization_coverage,
    first_error_localization_accuracy_on_located,
    error_classification_accuracy_strict,
    classification_coverage,
    error_classification_accuracy_on_classified,
    compute_group_stats,
)
import run_evaluator_validation as rev_mod


# ---------- fake clients（按 FIFO 消费预存响应） ----------

class FakeJudgeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def chat(self, messages, temperature=0.0):
        self.calls += 1
        if not self.responses:
            raise RuntimeError("FakeJudgeClient 响应已耗尽（调用顺序/数量不匹配）")
        return self.responses.pop(0)


class FakeClassifierClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def chat(self, messages, temperature=0.0):
        self.calls += 1
        if not self.responses:
            raise RuntimeError("FakeClassifierClient 响应已耗尽")
        return self.responses.pop(0)


# ---------- 由 gold 标签构造「完美评估器」响应 ----------

def _judge_array(steps, gfes):
    n = len(steps)
    if gfes is None:
        # 难例：CORRECT 之后出现 UNCERTAIN，再 INCORRECT → 应得 AMBIGUOUS
        if n >= 2:
            statuses = ["CORRECT"] + ["UNCERTAIN"] * (n - 2) + ["INCORRECT"]
        else:
            statuses = ["CORRECT", "INCORRECT"]
    else:
        k = gfes
        statuses = ["CORRECT"] * (k - 1) + ["INCORRECT"] + ["CORRECT"] * (n - k)
    return [{"step_id": s["index"], "status": st, "reason": "gold-driven", "confidence": 0.95}
            for s, st in zip(steps, statuses)]


def build_perfect_clients(items):
    judge_resp, class_resp = [], []
    for it in items:
        steps = parse_solution(it["candidate_solution"])["steps"]
        gfes = it.get("gold_first_error_step")
        # 区分三类：clean（全正确）/ 确定错误（LOCATED）/ 难例（AMBIGUOUS）
        if it["gold_process_correct"] is True:
            arr = [{"step_id": s["index"], "status": "CORRECT", "reason": "gold-driven", "confidence": 0.95}
                   for s in steps]
        else:
            arr = _judge_array(steps, gfes)
        judge_resp.append(json.dumps(arr))
        if gfes is not None:
            class_resp.append(json.dumps({
                "error_type": it["gold_error_type"], "reason": "gold-driven", "confidence": 0.95}))
    return FakeJudgeClient(judge_resp), FakeClassifierClient(class_resp)


# ---------- 测试 1：evaluate_candidate 接线 ----------

def test_evaluate_candidate_wiring():
    candidate = "Step 1: 12 * 3 = 35.\nFinal Answer: 35"
    jc = FakeJudgeClient(['[{"step_id":1,"status":"INCORRECT","reason":"x","confidence":0.9}]'])
    # classify_error=False：即便 LOCATED 也不调用 classifier
    res = evaluate_candidate("Compute 12 * 3.", "36", candidate,
                             judge_client=jc, classifier_client=FakeClassifierClient([]),
                             classify_error=False)
    assert res.model_final_answer == "35", res.model_final_answer
    assert res.answer_correct is False
    assert res.steps[0].content.startswith("12 * 3 = 35")
    assert res.localization_status == "LOCATED"
    assert res.first_error_step == 1
    assert res.primary_error_type is None
    assert jc.calls == 1, "Judge 应只被调用一次"

    # classify_error=True + 提供 classifier → 填写 primary_error_type
    jc2 = FakeJudgeClient(['[{"step_id":1,"status":"INCORRECT","reason":"x","confidence":0.9}]'])
    cc2 = FakeClassifierClient(['{"error_type":"E06_CALCULATION_ERROR","reason":"x","confidence":0.9}'])
    res2 = evaluate_candidate("Compute 12 * 3.", "36", candidate,
                              judge_client=jc2, classifier_client=cc2, classify_error=True)
    assert res2.primary_error_type == "E06_CALCULATION_ERROR"
    assert jc2.calls == 1 and cc2.calls == 1
    print("[PASS] evaluate_candidate: 不调用 Solver，直接解析候选解答；classify 开关生效")


# ---------- 测试 2：metrics 公式单元校验 ----------

def test_metrics_unit():
    recs = [
        dict(answer_correct=True, process_correct=True, localization_status="NO_ERROR",
             first_error_step=None, primary_error_type=None, correct_answer_invalid_reasoning=False,
             gold_process_correct=True, gold_first_error_step=None, gold_error_type=None, gold_correct_answer_invalid_reasoning=False),
        dict(answer_correct=False, process_correct=False, localization_status="LOCATED",
             first_error_step=2, primary_error_type="E06_CALCULATION_ERROR", correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=2, gold_error_type="E06_CALCULATION_ERROR", gold_correct_answer_invalid_reasoning=False),
        dict(answer_correct=False, process_correct=False, localization_status="LOCATED",
             first_error_step=1, primary_error_type="E03_CONCEPT_ERROR", correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=1, gold_error_type="E06_CALCULATION_ERROR", gold_correct_answer_invalid_reasoning=False),
        dict(answer_correct=True, process_correct=False, localization_status="LOCATED",
             first_error_step=1, primary_error_type="E06_CALCULATION_ERROR", correct_answer_invalid_reasoning=True,
             gold_process_correct=False, gold_first_error_step=1, gold_error_type="E06_CALCULATION_ERROR", gold_correct_answer_invalid_reasoning=True),
        dict(answer_correct=False, process_correct=False, localization_status="AMBIGUOUS",
             first_error_step=None, primary_error_type=None, correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=None, gold_error_type=None, gold_correct_answer_invalid_reasoning=False),
        dict(answer_correct=True, process_correct=None, localization_status="AMBIGUOUS",
             first_error_step=None, primary_error_type=None, correct_answer_invalid_reasoning=False,
             gold_process_correct=True, gold_first_error_step=None, gold_error_type=None, gold_correct_answer_invalid_reasoning=False),
        dict(answer_correct=True, process_correct=False, localization_status="LOCATED",
             first_error_step=3, primary_error_type="E07_LOGIC_GAP", correct_answer_invalid_reasoning=False,
             gold_process_correct=True, gold_first_error_step=None, gold_error_type=None, gold_correct_answer_invalid_reasoning=False),
    ]
    m = compute_all_metrics(recs)
    assert m["final_answer_accuracy"] == 4 / 7, m
    assert m["process_correct_rate"] == 1 / 7, m
    assert m["process_error_detection_rate"] == 1.0, m
    assert m["first_error_localization_accuracy"] == 1.0, m
    assert abs(m["error_classification_accuracy"] - 2 / 3) < 1e-9, m
    assert abs(m["clean_false_positive_rate"] - 1 / 3) < 1e-9, m
    assert abs(m["ambiguous_rate"] - 2 / 7) < 1e-9, m
    assert m["correct_answer_invalid_reasoning_detection_rate"] == 1.0, m
    assert abs(m["clean_uncertain_rate"] - 1 / 3) < 1e-9, m
    print("[PASS] metrics unit: 八项指标 + clean_uncertain 公式锁定")


# ---------- 测试 3：完美评估器复现 gold ----------

def test_perfect_run():
    items = rev_mod.load_jsonl(rev_mod._DEFAULT_DATA)
    jc, cc = build_perfect_clients(items)
    records = rev_mod.run_evaluator_validation(items, judge_client=jc, classifier_client=cc)
    recs = [record_from_eval_result(r["eval"], r["gold"]) for r in records]
    m = compute_all_metrics(recs)
    assert m["n_items"] == len(items)
    assert m["process_error_detection_rate"] == 1.0, m
    assert m["first_error_localization_accuracy"] == 1.0, m
    assert m["error_classification_accuracy"] == 1.0, m
    assert m["clean_false_positive_rate"] == 0.0, m
    assert m["clean_uncertain_rate"] == 0.0, m
    assert m["correct_answer_invalid_reasoning_detection_rate"] == 1.0, m
    # 描述性指标反映数据设计（非 100%）：
    #   answer_correct True = 3 clean + 2 cair selfcancel + ambiguous_l2 = 6
    #   ambiguous = 2
    assert m["final_answer_accuracy"] == 6 / 16, m
    assert m["ambiguous_rate"] == 2 / 16, m
    print("[PASS] perfect run: gold 全部复现，全部检出类指标=100%，描述性指标与数据设计一致")


# ---------- 测试 4：有 bug 的评估器（clean 误报） ----------

def test_buggy_run():
    items = rev_mod.load_jsonl(rev_mod._DEFAULT_DATA)
    jc, cc = build_perfect_clients(items)
    # 让第 0 条（clean_quadratic，gold 正确）被误判为全 INCORRECT
    steps0 = parse_solution(items[0]["candidate_solution"])["steps"]
    bad = json.dumps([{"step_id": s["index"], "status": "INCORRECT", "reason": "bug", "confidence": 0.9}
                      for s in steps0])
    jc.responses[0] = bad
    # 该 clean 项现在 LOCATED → 会调用 classifier，补一条 dummy 响应到队首
    cc.responses.insert(0, json.dumps({"error_type": "E06_CALCULATION_ERROR", "reason": "bug", "confidence": 0.9}))

    records = rev_mod.run_evaluator_validation(items, judge_client=jc, classifier_client=cc)
    recs = [record_from_eval_result(r["eval"], r["gold"]) for r in records]
    m = compute_all_metrics(recs)
    # 3 个 clean 中 1 个被误报 → 1/3；其余 2 个仍为正确（不确定率=0）
    assert abs(m["clean_false_positive_rate"] - 1 / 3) < 1e-9, m
    assert m["clean_uncertain_rate"] == 0.0, m
    # 仅 clean 样本被改，其他检出类指标不受影响
    assert m["process_error_detection_rate"] == 1.0, m
    assert m["first_error_localization_accuracy"] == 1.0, m
    assert m["error_classification_accuracy"] == 1.0, m
    print("[PASS] buggy run: clean_false_positive_rate=1/3，clean_uncertain=0，其他指标保持 100%")


# ---------- 测试 5：数据文件覆盖校验 ----------

def test_data_coverage():
    items = rev_mod.load_jsonl(rev_mod._DEFAULT_DATA)
    correct = [it for it in items if it["gold_process_correct"] is True]
    definite = [it for it in items if it.get("gold_first_error_step") is not None]
    ambiguous = [it for it in items if it.get("gold_first_error_step") is None and it["gold_process_correct"] is False]
    cair = [it for it in items if it["gold_correct_answer_invalid_reasoning"] is True]
    types = {it["gold_error_type"] for it in definite}
    assert len(correct) >= 3, "至少 3 个完全正确过程"
    assert len(definite) >= 9, "至少覆盖 9 类错误"
    assert len(ambiguous) >= 2, "至少 2 个 AMBIGUOUS 难例"
    assert len(cair) >= 2, "至少 2 个答案正确但过程错误"
    # 9 类 taxonomy 全覆盖
    expected = {f"E0{i}_{name}" for i, name in enumerate(
        ["PROBLEM_MISREAD", "CONDITION_OMISSION", "CONCEPT_ERROR", "FORMULA_MISUSE",
         "INVALID_INFERENCE", "CALCULATION_ERROR", "LOGIC_GAP", "CONTRADICTION", "HALLUCINATION"], start=1)}
    assert expected.issubset(types), f"缺少错误类型：{expected - types}"
    print(f"[PASS] data coverage: 正确={len(correct)} 确定错误={len(definite)}（9类全含） ambiguous={len(ambiguous)} cair={len(cair)}")


# ---------- 测试 6：strict / coverage / on_located 指标（含 AMBIGUOUS 不计为排除） ----------

def test_strict_coverage_metrics():
    recs = [
        # 1: gold step 2, pred LOCATED 且定位正确
        dict(answer_correct=False, process_correct=False, localization_status="LOCATED",
             first_error_step=2, primary_error_type="E06_CALCULATION_ERROR", correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=2, gold_error_type="E06_CALCULATION_ERROR",
             gold_correct_answer_invalid_reasoning=False),
        # 2: 【关键用例】gold step 2, pred AMBIGUOUS(first_error_step=None) → 必须计为错误且不从分母排除
        dict(answer_correct=False, process_correct=False, localization_status="AMBIGUOUS",
             first_error_step=None, primary_error_type=None, correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=2, gold_error_type="E06_CALCULATION_ERROR",
             gold_correct_answer_invalid_reasoning=False),
        # 3: gold step 1, pred LOCATED 但首错步错位（定位到 step 2，gold 是 1）→ 定位错误；分类也错(E03 vs E06)
        dict(answer_correct=False, process_correct=False, localization_status="LOCATED",
             first_error_step=2, primary_error_type="E03_CONCEPT_ERROR", correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=1, gold_error_type="E06_CALCULATION_ERROR",
             gold_correct_answer_invalid_reasoning=False),
        # 4: gold step 3, pred LOCATED 定位+分类都正确
        dict(answer_correct=False, process_correct=False, localization_status="LOCATED",
             first_error_step=3, primary_error_type="E08_CONTRADICTION", correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=3, gold_error_type="E08_CONTRADICTION",
             gold_correct_answer_invalid_reasoning=False),
    ]

    # 首错定位 strict：4 个 gold 首错样本，定位正确 = rec1 + rec4 = 2/4
    assert first_error_localization_accuracy_strict(recs) == 2 / 4, first_error_localization_accuracy_strict(recs)
    # rec2 是 AMBIGUOUS → 计为不正确定位，分母仍是 4（未被排除）
    # 定位覆盖率：gold 首错样本中被 LOCATED 的 = rec1, rec3, rec4 = 3/4
    assert localization_coverage(recs) == 3 / 4, localization_coverage(recs)
    # on_located：仅 LOCATED 子集(rec1,rec3,rec4) 中定位正确的 = rec1(step2==2), rec4(step3==3) = 2/3
    # （rec3 定位到 step2 ≠ gold step1，故不计正确）
    assert abs(first_error_localization_accuracy_on_located(recs) - 2 / 3) < 1e-9, \
        first_error_localization_accuracy_on_located(recs)

    # 错误分类 strict：4 个 gold 错误类型样本，分类正确 = rec1 + rec4 = 2/4
    assert error_classification_accuracy_strict(recs) == 2 / 4, error_classification_accuracy_strict(recs)
    # rec2 无分类(AMBIGUOUS) → 计为未正确分类，分母仍是 4（未被排除）
    # 分类覆盖率：gold 错误类型样本中被 LOCATED 的 = rec1, rec3, rec4 = 3/4
    assert classification_coverage(recs) == 3 / 4, classification_coverage(recs)
    # on_classified：仅 LOCATED 子集(rec1,rec3,rec4) 中分类正确的 = rec1, rec4 = 2/3
    assert abs(error_classification_accuracy_on_classified(recs) - 2 / 3) < 1e-9, \
        error_classification_accuracy_on_classified(recs)
    print("[PASS] strict/coverage/on_located: AMBIGUOUS 计为错误且不从分母排除；coverage 与 on_located 正交")


# ---------- 测试 7：分组统计 ----------

def test_group_stats():
    recs = [
        dict(answer_correct=True, process_correct=True, localization_status="NO_ERROR",
             first_error_step=None, primary_error_type=None, correct_answer_invalid_reasoning=False,
             gold_process_correct=True, gold_first_error_step=None, gold_error_type=None,
             gold_correct_answer_invalid_reasoning=False,
             difficulty="easy", source="demo", perturbation_type="none", error_type=None),
        dict(answer_correct=False, process_correct=False, localization_status="LOCATED",
             first_error_step=2, primary_error_type="E06_CALCULATION_ERROR", correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=2, gold_error_type="E06_CALCULATION_ERROR",
             gold_correct_answer_invalid_reasoning=False,
             difficulty="easy", source="demo", perturbation_type="calculation", error_type="E06_CALCULATION_ERROR"),
        dict(answer_correct=False, process_correct=False, localization_status="AMBIGUOUS",
             first_error_step=None, primary_error_type=None, correct_answer_invalid_reasoning=False,
             gold_process_correct=False, gold_first_error_step=2, gold_error_type="E06_CALCULATION_ERROR",
             gold_correct_answer_invalid_reasoning=False,
             difficulty="hard", source="aime", perturbation_type="uncertain_then_wrong", error_type="E06_CALCULATION_ERROR"),
    ]

    by_diff = compute_group_stats(recs, "difficulty")
    assert set(by_diff.keys()) == {"easy", "hard"}, by_diff.keys()
    assert abs(by_diff["easy"]["final_answer_accuracy"] - 0.5) < 1e-9  # rec0(True)+rec1(False)=1/2
    assert by_diff["hard"]["final_answer_accuracy"] == 0.0

    by_et = compute_group_stats(recs, "error_type")
    assert set(by_et.keys()) == {"E06_CALCULATION_ERROR", "UNKNOWN"}, by_et.keys()
    assert by_et["E06_CALCULATION_ERROR"]["n_items"] == 2  # rec1 + rec2
    assert by_et["UNKNOWN"]["n_items"] == 1               # rec0

    by_pt = compute_group_stats(recs, "perturbation_type")
    assert set(by_pt.keys()) == {"none", "calculation", "uncertain_then_wrong"}, by_pt.keys()

    by_src = compute_group_stats(recs, "source")
    assert set(by_src.keys()) == {"demo", "aime"}, by_src.keys()

    # 非法分组维度必须抛错
    try:
        compute_group_stats(recs, "bogus")
        raise AssertionError("compute_group_stats 应对非法维度抛 ValueError")
    except ValueError:
        pass

    print("[PASS] group stats: 按 difficulty/error_type/perturbation_type/source 分组；"
          "缺失维度归入 UNKNOWN；非法维度抛错")


if __name__ == "__main__":
    tests = [
        test_evaluate_candidate_wiring,
        test_metrics_unit,
        test_perfect_run,
        test_buggy_run,
        test_data_coverage,
        test_strict_coverage_metrics,
        test_group_stats,
    ]
    failed = 0
    for t in tests:
        try:
            t()
        except AssertionError as e:
            failed += 1
            print(f"[FAIL] {t.__name__}: {e}")
        except Exception as e:  # noqa
            failed += 1
            print(f"[FAIL] {t.__name__}: 异常 {type(e).__name__}: {e}")
    print(f"\n{'ALL GREEN ✅' if failed == 0 else f'{failed} 个测试失败 ❌'}")
    sys.exit(1 if failed else 0)
