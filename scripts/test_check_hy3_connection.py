"""check_hy3_connection.py 的最小离线测试（Phase 3.3）。

只验证纯函数逻辑，绝不调用真实 API / 网络。
运行：python scripts/test_check_hy3_connection.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_hy3_connection as m  # noqa: E402


def test_mask_key():
    assert m.mask_key("") == "(未设置)"
    assert m.mask_key("ab") == "****"
    k = "sk-abcdefghijklmnopqrstuvwxyz"
    masked = m.mask_key(k)
    assert masked == "****" + k[-4:]
    # 关键：掩码中绝不能出现完整 Key
    assert k not in masked
    assert "sk-abc" not in masked
    print("test_mask_key PASS")


def test_model_in_list():
    ids = ["hy3", "gpt-4o", "some-model"]
    assert m.model_in_list(ids, "hy3") is True
    assert m.model_in_list(ids, "HY3") is False  # 大小写敏感，符合精确匹配语义
    assert m.model_in_list(ids, "missing") is False
    print("test_model_in_list PASS")


def test_validate_config():
    ok, msg = m.validate_config("", "https://x/v1", "hy3")
    assert ok is False and "HY3_API_KEY" in msg
    ok, msg = m.validate_config("sk-xyz", "", "hy3")
    assert ok is False and "HY3_BASE_URL" in msg
    ok, msg = m.validate_config("sk-xyz", "https://x/v1", "hy3")
    assert ok is True and msg == ""
    print("test_validate_config PASS")


def test_model_ids_from():
    # 字典形态
    fake = {"data": [{"id": "hy3"}, {"id": "a"}]}
    assert m._model_ids_from(fake) == ["hy3", "a"]
    # 对象形态（仅 id 属性）
    class _M:
        def __init__(self, i):
            self.id = i
    fake2 = type("ML", (), {"data": [_M("hy3"), _M("b")]})()
    assert m._model_ids_from(fake2) == ["hy3", "b"]
    print("test_model_ids_from PASS")


if __name__ == "__main__":
    test_mask_key()
    test_model_in_list()
    test_validate_config()
    test_model_ids_from()
    print("ALL PASS")
