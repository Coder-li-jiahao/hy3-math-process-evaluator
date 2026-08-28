"""Hy3 数学过程评估器 - 第一阶段 MVP CLI 入口。

用法：
    python app.py
随后按提示输入一道数学题，程序调用 Hy3 生成完整分步骤解答并打印。

说明：本阶段仅完成「数学题 -> Hy3 分步骤解答」这一段链路，
过程评估、错误定位、错误分类等功能将在后续阶段实现。
"""

import os
import sys

# 确保能从项目根目录导入 src 包
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.solver import Solver  # noqa: E402


def main() -> None:
    print("=" * 60)
    print("Hy3 数学分步骤解答器  (Phase 1 MVP)")
    print("=" * 60)
    print("输入一道数学题，回车后将由 Hy3 生成完整分步骤解答。")
    print("（Ctrl+C 退出）")
    print("-" * 60)

    try:
        problem = input("请输入数学题: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n已退出。")
        return

    if not problem:
        print("未输入题目，已退出。")
        return

    print("\n正在调用 Hy3 生成解答，请稍候...\n")

    try:
        solver = Solver()
        solution = solver.solve(problem)
    except Exception as exc:  # 网络/密钥/限流等异常统一兜底
        print(f"[调用失败] {exc}")
        print("请检查：1) .env 中 HY3_API_KEY 是否正确；2) 网络是否可达；3) 依赖是否已安装。")
        return

    print("=" * 60)
    print("解答结果")
    print("=" * 60)
    print(solution)
    print("=" * 60)


if __name__ == "__main__":
    main()
