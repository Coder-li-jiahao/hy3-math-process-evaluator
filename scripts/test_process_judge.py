"""Process Judge 离线测试（无需真实 API Key）。

使用替身 client 验证：
  - 逐步判定结构化输出（CORRECT/INCORRECT/UNCERTAIN + reason + confidence）
  - process_correct 由代码聚合（非 LLM 决定）
  - 四类业务用例（A 全对 / B 中间错 / C 含不确定 / D 结果对但过程错）
  - 解析容错：非法 JSON 重试一次；结构错误（步数/status/confidence）抛异常

运行：python scripts/test_process_judge.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluator.process_judge import ProcessJudge, aggregate_process_correct
from src.evaluator.pipeline import evaluate
from src.schemas import StepJudgment

# 一道会让最终答案正确（x=2 或 x=3）但中间步骤可被判错的 3 步解答
_SOLUTION = """Step 1: Identify the quadratic equation x^2 - 5x + 6 = 0.
Step 2: Factor the left-hand side as (x - 2)(x - 3) = 0.
Step 3: Apply the zero-product property to conclude x = 2 or x = 3.
Final Answer: x = 2 or x = 3"""


class FakeSolverClient:
    """替身 solver client：返回固定的 3 步解答。"""

    def chat(self, messages, **kwargs):
        return _SOLUTION


class FakeJudgeClient:
    """替身 judge client：按预设 payload 返回严格 JSON。"""

    def __init__(self, payload):
        self.payload = payload

    def chat(self, messages, **kwargs):
        return json.dumps(self.payload)


class FakeJudgeClientBadThenGood:
    """第一次返回非法 JSON，第二次返回合法 JSON（验证最多一次重试）。"""

    def __init__(self, good_payload):
        self.responses = ["this is not valid json at all", json.dumps(good_payload)]
        self.calls = 0

    def chat(self, messages, **kwargs):
        r = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        return r


class FakeJudgeClientAlwaysBad:
    """始终返回非法 JSON（验证重试耗尽后抛异常）。"""

    def chat(self, messages, **kwargs):
        return "totally not json"


def _payload(statuses):
    return [
        {"step_id": i + 1, "status": s, "reason": f"step {i + 1} is {s}", "confidence": 0.9}
        for i, s in enumerate(statuses)
    ]


_RESULTS = []


def _check(name, cond):
    _RESULTS.append((name, bool(cond)))
    print(f"  {'✅' if cond else '❌'} {name}")


def test_aggregation():
    print("[A] aggregate_process_correct 直接聚合")
    _check("全 CORRECT → True", aggregate_process_correct(
        [StepJudgment(step_id=1, status="CORRECT", reason="r", confidence=0.9),
         StepJudgment(step_id=2, status="CORRECT", reason="r", confidence=0.9)]) is True)
    _check("含 INCORRECT → False", aggregate_process_correct(
        [StepJudgment(step_id=1, status="CORRECT", reason="r", confidence=0.9),
         StepJudgment(step_id=2, status="INCORRECT", reason="r", confidence=0.9)]) is False)
    _check("含 UNCERTAIN（无 INCORRECT）→ None", aggregate_process_correct(
        [StepJudgment(step_id=1, status="CORRECT", reason="r", confidence=0.9),
         StepJudgment(step_id=2, status="UNCERTAIN", reason="r", confidence=0.5)]) is None)


def test_case_a():
    print("[B] Case A：全部 CORRECT → process_correct=True")
    r = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                 client=FakeSolverClient(), judge_process=True,
                 judge_client=FakeJudgeClient(_payload(["CORRECT", "CORRECT", "CORRECT"])),
                 save=False)
    _check("step_judgments 长度=3", len(r.step_judgments) == 3)
    _check("process_correct=True", r.process_correct is True)
    _check("全部状态为 CORRECT", all(j.status == "CORRECT" for j in r.step_judgments))


def test_case_b():
    print("[C] Case B：中间一步 INCORRECT → process_correct=False，且被定位到 step 2")
    r = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                 client=FakeSolverClient(), judge_process=True,
                 judge_client=FakeJudgeClient(_payload(["CORRECT", "INCORRECT", "CORRECT"])),
                 save=False)
    _check("process_correct=False", r.process_correct is False)
    _check("第二个 step 为 INCORRECT", r.step_judgments[1].status == "INCORRECT")
    # Phase 2.3 Error Locator 已实现：首个 INCORRECT（其前无 UNCERTAIN）应被确定定位
    _check("localization_status == LOCATED", r.localization_status == "LOCATED")
    _check("first_error_step 定位到 2", r.first_error_step == 2)


def test_case_c():
    print("[D] Case C：含 UNCERTAIN → process_correct=None")
    r = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                 client=FakeSolverClient(), judge_process=True,
                 judge_client=FakeJudgeClient(_payload(["CORRECT", "UNCERTAIN", "CORRECT"])),
                 save=False)
    _check("process_correct=None", r.process_correct is None)
    _check("第二个 step 为 UNCERTAIN", r.step_judgments[1].status == "UNCERTAIN")


def test_case_d():
    print("[E] Case D：结果正确但过程错 → answer_correct=True & process_correct=False")
    r = evaluate("Solve x^2 - 5x + 6 = 0.", "2, 3",
                 client=FakeSolverClient(), judge_process=True,
                 judge_client=FakeJudgeClient(_payload(["CORRECT", "INCORRECT", "CORRECT"])),
                 save=False)
    _check("answer_correct=True（最终结果对）", r.answer_correct is True)
    _check("process_correct=False（过程无法支撑结论）", r.process_correct is False)


def test_retry_once():
    print("[F] 非法 JSON 重试一次后成功")
    judge = ProcessJudge(client=FakeJudgeClientBadThenGood(_payload(["CORRECT", "CORRECT", "CORRECT"])))
    js = judge.judge("Solve x^2 - 5x + 6 = 0.", "2, 3",
                     steps=[{"step_id": 1, "content": "a"}, {"step_id": 2, "content": "b"}, {"step_id": 3, "content": "c"}])
    _check("重试后成功返回 3 条判定", len(js) == 3)


def test_error_raises():
    print("[G] 结构错误必须抛异常（不静默接受）")
    # 1) 始终非法 JSON
    raised = False
    try:
        ProcessJudge(client=FakeJudgeClientAlwaysBad()).judge(
            "p", "g", steps=[{"step_id": 1, "content": "a"}, {"step_id": 2, "content": "b"}, {"step_id": 3, "content": "c"}])
    except ValueError:
        raised = True
    _check("始终非法 JSON → 抛 ValueError", raised)

    # 2) 合法 JSON 但非法 status
    bad_status = _payload(["CORRECT", "WRONG", "CORRECT"])
    raised = False
    try:
        ProcessJudge(client=FakeJudgeClient(bad_status)).judge(
            "p", "g", steps=[{"step_id": 1, "content": "a"}, {"step_id": 2, "content": "b"}, {"step_id": 3, "content": "c"}])
    except ValueError:
        raised = True
    _check("非法 status → 抛 ValueError", raised)

    # 3) confidence 越界
    oob = _payload(["CORRECT", "CORRECT", "CORRECT"])
    oob[0]["confidence"] = 1.5
    raised = False
    try:
        ProcessJudge(client=FakeJudgeClient(oob)).judge(
            "p", "g", steps=[{"step_id": 1, "content": "a"}, {"step_id": 2, "content": "b"}, {"step_id": 3, "content": "c"}])
    except ValueError:
        raised = True
    _check("confidence 越界 → 抛 ValueError", raised)

    # 4) 步数不符
    wrong_count = _payload(["CORRECT", "CORRECT"])
    raised = False
    try:
        ProcessJudge(client=FakeJudgeClient(wrong_count)).judge(
            "p", "g", steps=[{"step_id": 1, "content": "a"}, {"step_id": 2, "content": "b"}, {"step_id": 3, "content": "c"}])
    except ValueError:
        raised = True
    _check("步数不符 → 抛 ValueError", raised)


def main() -> int:
    print("[process_judge] 开始离线测试...\n")
    test_aggregation()
    print()
    test_case_a()
    print()
    test_case_b()
    print()
    test_case_c()
    print()
    test_case_d()
    print()
    test_retry_once()
    print()
    test_error_raises()

    passed = sum(1 for _, ok in _RESULTS if ok)
    total = len(_RESULTS)
    print(f"\n[process_judge] 结果：{passed}/{total} 通过")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
