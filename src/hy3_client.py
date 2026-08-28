"""Hy3 API 客户端封装。

Hy3 提供兼容 OpenAI 的 /v1/chat/completions 接口，本项目统一通过本模块发起调用。
所有配置（API Key / Base URL / 模型名）均从环境变量读取，真实密钥不进入代码。
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

# 调用前加载 .env（若存在），不影响已通过真实环境变量注入的情况
load_dotenv()

DEFAULT_BASE_URL = "https://tokenhub.tencentmaas.com/v1"
DEFAULT_MODEL = "hy3"


class Hy3Client:
    """对 Hy3 兼容 OpenAI 接口的轻量封装。

    设计上支持依赖注入：测试时可传入一个实现了 `chat(messages, **kwargs)`
    方法的替身对象（fake / mock），从而无需真实 API Key 即可验证整条调用链。
    """

    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 model: str | None = None, timeout: float = 60.0):
        self.api_key = api_key or os.getenv("HY3_API_KEY")
        self.base_url = base_url or os.getenv("HY3_BASE_URL", DEFAULT_BASE_URL)
        self.model = model or os.getenv("HY3_MODEL", DEFAULT_MODEL)
        self.timeout = timeout

        if not self.api_key:
            raise ValueError(
                "未找到 HY3_API_KEY。请复制 .env.example 为 .env 并填入真实 Key，"
                "或将环境变量导出后再运行。"
            )

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=timeout)

    def chat(self, messages: list[dict], *, temperature: float = 0.3,
             max_tokens: int = 2048, **kwargs) -> str:
        """发送一次对话补全请求，返回模型文本回复。

        Args:
            messages: OpenAI 格式的对话消息列表。
            temperature: 采样温度，解题任务偏低以减少随机性。
            max_tokens: 单次生成最大 token 数。

        Returns:
            模型生成的文本内容（str）。
        """
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        )
        return response.choices[0].message.content

    def __repr__(self) -> str:
        # 不泄露密钥，仅展示模型与接口地址
        return f"<Hy3Client model={self.model} base_url={self.base_url}>"
