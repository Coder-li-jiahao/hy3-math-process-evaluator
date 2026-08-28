"""Hy3 连通性检查脚本（Phase 3.3 配套工具，独立无评估逻辑）。

仅用于确认运行评估器前的环境与凭证是否就绪：
  1. 从 .env 读取 HY3_API_KEY / HY3_BASE_URL / HY3_MODEL；
  2. 缺少 Key 时给出明确错误并退出（不调用任何 API）；
  3. 调用 /v1/models 列出当前 Key 可访问的模型，确认配置的 HY3_MODEL 是否存在；
  4. 发送一个极短的 chat 请求，确认 chat completions 真正可用。

设计约束：
  - 绝不打印或泄露完整 API Key（仅显示末 4 位掩码）；
  - 网络错误 / 401 / 403 / 429 / 模型不存在 分别给出易懂提示；
  - 不依赖、不修改任何评估器 Prompt / taxonomy / 核心算法；
  - 本文件可被子测试以纯函数方式离线验证，不触发真实网络请求。

用法（需先配置 .env 中的 HY3_API_KEY）：
  python scripts/check_hy3_connection.py
"""

import os
import sys

from dotenv import load_dotenv
import openai
from openai import OpenAI

DEFAULT_BASE_URL = "https://tokenhub.tencentmaas.com/v1"
DEFAULT_MODEL = "hy3"


def mask_key(api_key: str) -> str:
    """只展示末 4 位掩码，绝不返回完整 Key。"""
    if not api_key:
        return "(未设置)"
    if len(api_key) <= 4:
        return "****"
    return "****" + api_key[-4:]


def load_config():
    """从 .env / 环境变量读取配置，缺省回退到与 src/hy3_client 一致的默认值。"""
    load_dotenv()
    api_key = os.getenv("HY3_API_KEY")
    base_url = os.getenv("HY3_BASE_URL", DEFAULT_BASE_URL)
    model = os.getenv("HY3_MODEL", DEFAULT_MODEL)
    return api_key, base_url, model


def validate_config(api_key, base_url, model):
    """返回 (ok, message)。缺少 Key 即失败，并给出明确指引。"""
    if not api_key:
        return False, (
            "未检测到 HY3_API_KEY。请复制 .env.example 为 .env 并填入真实 Key，"
            "或将环境变量导出后重试。"
        )
    if not base_url:
        return False, "HY3_BASE_URL 未配置。"
    if not model:
        return False, "HY3_MODEL 未配置。"
    return True, ""


def model_in_list(ids, model) -> bool:
    """纯函数：配置的模型名是否出现在可访问模型列表中。"""
    return model in ids


def _model_ids_from(models) -> list:
    """兼容 openai SDK 返回的 ModelList 对象与 {'data': [...]} 字典两种形态。"""
    if isinstance(models, dict) and "data" in models:
        data = models["data"]
    else:
        data = getattr(models, "data", models)
    ids = []
    for m in data:
        if isinstance(m, dict):
            ids.append(m.get("id"))
        else:
            ids.append(getattr(m, "id", None))
    return [i for i in ids if i]


def _api_error_kind(err) -> tuple:
    """把 openai 异常归类为 (类别码, 易懂信息)。"""
    if isinstance(err, getattr(openai, "AuthenticationError", Exception)):
        return "401", "API Key 无效或已过期，请检查 HY3_API_KEY 是否正确。"
    if isinstance(err, getattr(openai, "PermissionDeniedError", Exception)):
        return "403", "该 Key 无权访问此服务 / 模型，请确认权限范围。"
    if isinstance(err, getattr(openai, "RateLimitError", Exception)):
        return "429", "触发限流（429），请稍后重试或检查配额。"
    if isinstance(err, getattr(openai, "APIConnectionError", Exception)):
        return "NET", "无法连接到接口，请检查网络与 HY3_BASE_URL 配置。"
    if isinstance(err, getattr(openai, "APIStatusError", Exception)):
        code = getattr(err, "status_code", "?")
        return str(code), f"接口返回异常状态 {code}。"
    return "ERR", f"未知错误：{err}"


def check_models(client: OpenAI, model: str) -> dict:
    """调用 /v1/models，确认 HY3_MODEL 是否可访问。"""
    try:
        models = client.models.list()
    except getattr(openai, "NotFoundError", Exception):
        return {
            "ok": None,
            "status": "MODELS_404",
            "message": "模型列表接口不可用（404），跳过模型存在性校验，继续 chat 测试。",
        }
    except Exception as e:  # noqa: BLE001 - 统一归类后给出易懂提示
        kind, msg = _api_error_kind(e)
        return {"ok": False, "status": kind, "message": msg}

    ids = _model_ids_from(models)
    found = model_in_list(ids, model)
    if found:
        return {"ok": True, "status": "OK", "ids": ids,
                "message": f"配置的 HY3_MODEL='{model}' 存在且可访问。"}
    return {"ok": False, "status": "MODEL_NOT_FOUND", "ids": ids,
            "message": f"配置的 HY3_MODEL='{model}' 不在可访问列表；可用模型：{ids[:20]}"}


def check_chat(client: OpenAI, model: str) -> dict:
    """发送极短请求，确认 chat completions 真正可用。"""
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with a single word: OK"}],
            max_tokens=8,
            temperature=0,
        )
        content = resp.choices[0].message.content
    except Exception as e:  # noqa: BLE001
        kind, msg = _api_error_kind(e)
        return {"ok": False, "status": kind, "message": msg}

    if content and content.strip():
        return {"ok": True, "status": "OK",
                "message": "chat completions 正常。",
                "sample": content.strip()[:40]}
    return {"ok": False, "status": "EMPTY", "message": "接口返回内容为空。"}


def main() -> int:
    api_key, base_url, model = load_config()
    ok, msg = validate_config(api_key, base_url, model)
    if not ok:
        print("✗", msg)
        return 2

    print(f"HY3_API_KEY : {mask_key(api_key)}")
    print(f"HY3_BASE_URL: {base_url}")
    print(f"HY3_MODEL   : {model}")
    print("-" * 48)

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=20)

    mres = check_models(client, model)
    if mres.get("ok") is True:
        print(f"✓ 模型列表：{mres['message']}")
    elif mres.get("ok") is None:
        print(f"· 模型列表：{mres['message']}")
    else:
        print(f"✗ 模型列表：{mres['message']}")

    cres = check_chat(client, model)
    if cres.get("ok"):
        sample = cres.get("sample", "")
        extra = f"（返回示例：{sample!r}）" if sample else ""
        print(f"✓ chat 测试：{cres['message']}{extra}")
    else:
        print(f"✗ chat 测试：{cres['message']}")

    if mres.get("ok") is not False and cres.get("ok"):
        print("-" * 48)
        print("✓ 连通性检查通过，可以运行真实 Pilot。")
        return 0
    print("-" * 48)
    print("✗ 连通性检查未通过，请根据上述提示排查。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
