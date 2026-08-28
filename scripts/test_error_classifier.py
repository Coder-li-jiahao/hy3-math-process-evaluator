"""Error Classifier 离线测试（Phase 2.4）。

不调用真实 Hy3 API，全部使用 Fake Client。

覆盖：
  Case A 计算错误        -> E06_CALCULATION_ERROR
  Case B 公式误用        -> E04_FORMULA_MISUSE
  Case C 条件遗漏        -> E02_CONDITION_OMISSION
  Case D 非法推导        -> E05_INVALID_INFERENCE
  Case E 证据不足        -> UNKNOWN
  Case F 答案正确但过程错 -> answer_correct=True, process_correct=False,
                             primary_error_type=E04, correct_answer_invalid_reasoning=True
  Case G NO_ERROR        -> 不调用分类 API（primary_error_type=None）
  Case H AMBIGUOUS       -> 不调用分类 API（primary_error_type=None）
以及解析/重试/校验容错。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator.error_classifier import ErrorClassifier
from src.evaluator.pipeline import evaluate
from src.schemas import SolutionStep


class FakeClassifierClient:
    """返回预设 JSON 的替身 client，并记录调用次数。"""

    def __init__(self, response: str):
        self.response = response
        self.call_count = 0

    def chat(self, messages, temperature=0.0):
        self.call_count += 1
        return self.response


class RaisingClient:
    """一旦被调用立即抛错，用于验证“不应请求 API”的场景。"""

    def __init__(self):
        self.called = False

    def chat(self, messages, temperature=0.0):
        self.called = True
        raise RuntimeError("Error Classifier 不应被调用（NO_ERROR / AMBIGUOUS）")


class SeqFakeClient:
    """按调用顺序依次返回预设响应的替身 client，并记录调用次数。"""

    def __init__(self, responses: list):
        self.responses = list(responses)
        self.call_count = 0

    def chat(self, messages, temperature=0.0):
        self.call_count += 1
        return self.responses[self.call_count - 1]


# ---------- 直接测试 classifier.classify ----------

def mk_steps(n: int):
    return [SolutionStep(step_id=i + 1, content=f"some step {i + 1}") for i in range(n)]


def classify_case(name, expected_type, response_json, first_error_step=2):
    fake = FakeClassifierClient(response_json)
    cls = ErrorClassifier(client=fake)
    res = cls.classify(
        problem="dummy problem",
        gold_answer="x = 2, x = 3",
        steps=mk_steps(max(2, first_error_step)),
        first_error_step=first_error_step,
        judge_reason="the judge flagged this step",
    )
    ok = res.error_type == expected_type and fake.call_count == 1
    print(f"[{'PASS' if ok else 'FAIL'}] {name} -> {res.error_type} (期望 {expected_type})")
    return ok


def main():
    results = []

    # Case A 计算错误
    results.append(classify_case(
        "Case A 计算错误", "E06_CALCULATION_ERROR",
        '{"error_type":"E06_CALCULATION_ERROR","reason":"12*3=36 not 35","confidence":0.95}'))

    # Case B 公式误用
    results.append(classify_case(
        "Case B 公式误用", "E04_FORMULA_MISUSE",
        '{"error_type":"E04_FORMULA_MISUSE","reason":"used formula outside scope","confidence":0.9}'))

    # Case C 条件遗漏
    results.append(classify_case(
        "Case C 条件遗漏", "E02_CONDITION_OMISSION",
        '{"error_type":"E02_CONDITION_OMISSION","reason":"ignored x>0","confidence":0.85}'))

    # Case D 非法推导
    results.append(classify_case(
        "Case D 非法推导", "E05_INVALID_INFERENCE",
        '{"error_type":"E05_INVALID_INFERENCE","reason":"conclusion not implied","confidence":0.8}'))

    # Case E 证据不足
    results.append(classify_case(
        "Case E 证据不足", "UNKNOWN",
        '{"error_type":"UNKNOWN","reason":"not enough evidence","confidence":0.4}'))

    # 容错：非法 JSON -> 重试一次成功
    retry_fake = SeqFakeClient([
        'not json at all',
        '{"error_type":"E06_CALCULATION_ERROR","reason":"ok","confidence":0.9}',
    ])
    retry_cls = ErrorClassifier(client=retry_fake, max_retries=1)
    r = retry_cls.classify("p", "g", mk_steps(2), 2, "reason")
    ok_retry = r.error_type == "E06_CALCULATION_ERROR" and retry_fake.call_count == 2
    print(f"[{'PASS' if ok_retry else 'FAIL'}] 容错:非法JSON重试一次成功 (calls={retry_fake.call_count})")
    results.append(ok_retry)

    # 校验：非法 error_type 必须抛 ValueError
    bad_type_fake = FakeClassifierClient('{"error_type":"E99_NOPE","reason":"x","confidence":0.5}')
    try:
        ErrorClassifier(client=bad_type_fake).classify("p", "g", mk_steps(2), 2, "r")
        print("[FAIL] 非法 error_type 未抛异常")
        results.append(False)
    except ValueError:
        print("[PASS] 非法 error_type -> 抛 ValueError")
        results.append(True)

    # 校验：confidence 越界必须抛 ValueError
    bad_conf_fake = FakeClassifierClient('{"error_type":"E06_CALCULATION_ERROR","reason":"x","confidence":1.7}')
    try:
        ErrorClassifier(client=bad_conf_fake).classify("p", "g", mk_steps(2), 2, "r")
        print("[FAIL] confidence 越界未抛异常")
        results.append(False)
    except ValueError:
        print("[PASS] confidence 越界 -> 抛 ValueError")
        results.append(True)

    # ---------- Pipeline 集成：Case F / G / H ----------

    solver_text_2 = (
        "Step 1: Identify the quadratic x^2 - 5x + 6 = 0.\n"
        "Step 2: Apply the wrong formula to get discriminant.\n"
        "Final Answer: x = 2, x = 3"
    )
    solver_text_3 = (
        "Step 1: Read the problem.\n"
        "Step 2: Do some work.\n"
        "Step 3: Conclude.\n"
        "Final Answer: x = 2, x = 3"
    )

    def fake_solver(text):
        class C:
            def chat(self, messages, temperature=0.0):
                return text
        return C()

    def fake_judge(array_json):
        class C:
            def chat(self, messages, temperature=0.0):
                return array_json
        return C()

    # Case F：答案正确但过程错
    judge_f_2 = ('[{"step_id":1,"status":"CORRECT","reason":"ok","confidence":1.0},'
                 '{"step_id":2,"status":"INCORRECT","reason":"wrong formula","confidence":0.9}]')
    cls_f = FakeClassifierClient(
        '{"error_type":"E04_FORMULA_MISUSE","reason":"wrong formula used","confidence":0.85}')
    rf = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                  client=fake_solver(solver_text_2),
                  judge_client=fake_judge(judge_f_2),
                  classifier_client=cls_f,
                  judge_process=True, classify_error=True, save=False)
    ok_f = (rf.answer_correct is True
            and rf.process_correct is False
            and rf.primary_error_type == "E04_FORMULA_MISUSE"
            and rf.correct_answer_invalid_reasoning is True
            and rf.localization_status == "LOCATED"
            and cls_f.call_count == 1)
    print(f"[{'PASS' if ok_f else 'FAIL'}] Case F 答案正确但过程错: "
          f"ans={rf.answer_correct} proc={rf.process_correct} "
          f"type={rf.primary_error_type} cair={rf.correct_answer_invalid_reasoning}")
    results.append(ok_f)

    # Case G：NO_ERROR，不应调用分类器
    judge_g = ('[{"step_id":1,"status":"CORRECT","reason":"ok","confidence":1.0},'
               '{"step_id":2,"status":"CORRECT","reason":"ok","confidence":1.0},'
               '{"step_id":3,"status":"CORRECT","reason":"ok","confidence":1.0}]')
    raise_g = RaisingClient()
    rg = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                  client=fake_solver(solver_text_3),
                  judge_client=fake_judge(judge_g),
                  classifier_client=raise_g,
                  judge_process=True, classify_error=True, save=False)
    ok_g = (rg.localization_status == "NO_ERROR"
            and rg.primary_error_type is None
            and raise_g.called is False)
    print(f"[{'PASS' if ok_g else 'FAIL'}] Case G NO_ERROR: status={rg.localization_status} "
          f"type={rg.primary_error_type} api_called={raise_g.called}")
    results.append(ok_g)

    # Case H：AMBIGUOUS，不应调用分类器
    judge_h = ('[{"step_id":1,"status":"CORRECT","reason":"ok","confidence":1.0},'
               '{"step_id":2,"status":"UNCERTAIN","reason":"unclear","confidence":0.5},'
               '{"step_id":3,"status":"INCORRECT","reason":"bad","confidence":0.9}]')
    raise_h = RaisingClient()
    rh = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                  client=fake_solver(solver_text_3),
                  judge_client=fake_judge(judge_h),
                  classifier_client=raise_h,
                  judge_process=True, classify_error=True, save=False)
    ok_h = (rh.localization_status == "AMBIGUOUS"
            and rh.primary_error_type is None
            and raise_h.called is False)
    print(f"[{'PASS' if ok_h else 'FAIL'}] Case H AMBIGUOUS: status={rh.localization_status} "
          f"type={rh.primary_error_type} api_called={raise_h.called}")
    results.append(ok_h)

    total = len(results)
    passed = sum(results)
    print(f"\n总计 {total} 项，通过 {passed} 项。")
    if passed != total:
        print("存在失败用例！")
        sys.exit(1)
    print("全部通过 ✅")


if __name__ == "__main__":
    main()
