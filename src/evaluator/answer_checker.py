"""最终答案验证器（Answer Checker，Phase 2）。

设计原则：尽量采用【确定性】方法验证最终答案，不调用 LLM。

支持的第一版答案形式：
  - 整数（精确比较）
  - 浮点数（可配置容差）
  - 简单分数（如 1/2）
  - 简单代数表达式（用 SymPy 判断数学等价，如 x^2-1 与 (x-1)(x+1)）
  - 多答案集合（如 "2, 3" 与 "3, 2" 等价）

暂不（可靠）支持：
  - 含隐式乘法且未写运算符的表达式（如 2x，请写为 2*x）
  - 不等式 / 区间 / 矩阵 / 向量
  - 带单位或量纲的答案（如 "5 cm"）
  - 自然语言描述的答案（如 "the answer is five"）
  - 多变量且需考虑顺序约束的复杂表达式
"""

import re
from fractions import Fraction

from sympy import simplify
from sympy.parsing.sympy_parser import (
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)


_VAR_EQ_RE = re.compile(r"^\s*[A-Za-z]\s*=\s*(.+)$", re.IGNORECASE)


def _normalize(text: str) -> str:
    """去除首尾空白与结尾句号（中英文）。"""
    text = (text or "").strip()
    return text.rstrip(".。").strip()


def _strip_eq(part: str) -> str:
    """若答案为 'x = 2' 形式，取其右侧值 '2'。"""
    m = _VAR_EQ_RE.match(part.strip())
    if m:
        return m.group(1).strip()
    return part.strip()


def _split_answers(text: str) -> list:
    """按逗号 / 分号 / 换行 / and / or 切分为多个答案。"""
    parts = re.split(r"[,;\n]|\s+(?:and|or)\s+", text, flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def _to_fraction(text: str):
    """尝试将纯数字 / 分数解析为 Fraction；含字母则视为表达式返回 None。"""
    s = text.strip()
    if not s or re.search(r"[A-Za-z]", s):
        return None
    try:
        if "/" in s:
            num, den = s.split("/", 1)
            return Fraction(num.strip()) / Fraction(den.strip())
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        try:
            return Fraction(float(s))
        except ValueError:
            return None


def _to_sympy(expr: str):
    """将常见写法（如 x^2）转换为 SymPy 表达式。

    - `^` 转为 `**`（幂运算）
    - 启用隐式乘法（如 `(x-1)(x+1)` 视为 `(x-1)*(x+1)`）
    """
    return parse_expr(
        expr.replace("^", "**"),
        transformations=standard_transformations + (implicit_multiplication_application,),
    )


def _compare_single(gold: str, model: str, tol: float) -> bool:
    g = _strip_eq(gold)
    m = _strip_eq(model)

    gf, mf = _to_fraction(g), _to_fraction(m)
    if gf is not None and mf is not None:
        return abs(float(gf) - float(mf)) <= tol

    try:
        gs, ms = _to_sympy(g), _to_sympy(m)
        return simplify(gs - ms) == 0
    except Exception:
        pass

    # 兜底：忽略空白后字符串相等
    return g == m


def _compare_set(gold_parts, model_parts, tol: float) -> bool:
    if len(gold_parts) != len(model_parts):
        return False
    used = [False] * len(model_parts)
    for gp in gold_parts:
        matched = False
        for i, mp in enumerate(model_parts):
            if not used[i] and _compare_single(gp, mp, tol):
                used[i] = True
                matched = True
                break
        if not matched:
            return False
    return all(used)


class AnswerChecker:
    """确定性最终答案验证器。"""

    def __init__(self, tolerance: float = 1e-6):
        self.tolerance = tolerance

    def check(self, gold: str, model: str, tolerance: float | None = None) -> bool:
        """判断模型答案 model 是否与标准答案 gold 等价。

        Args:
            gold: 标准答案字符串。
            model: 模型给出的答案字符串。
            tolerance: 浮点比较容差；默认使用构造时的 tolerance。
        """
        tol = self.tolerance if tolerance is None else tolerance
        g, m = _normalize(gold), _normalize(model)
        g_parts, m_parts = _split_answers(g), _split_answers(m)
        if len(g_parts) > 1 or len(m_parts) > 1:
            return _compare_set(g_parts, m_parts, tol)
        return _compare_single(g, m, tol)

    def explain(self, gold: str, model: str, tolerance: float | None = None) -> dict:
        """返回结构化判断结果，便于调试 / 后续报告。"""
        correct = self.check(gold, model, tolerance)
        return {
            "gold_answer": gold,
            "model_answer": model,
            "answer_correct": correct,
            "tolerance": self.tolerance if tolerance is None else tolerance,
        }
