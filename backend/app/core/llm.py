"""
知行工作台 LLM API 封装模块

统一封装 LLM API 调用，支持 mimo-v2.5-pro 和 OpenAI 切换。
"""

from typing import List, Dict, Any, Optional
from openai import OpenAI
from .config import settings


class LLMClient:
    """LLM API 客户端"""

    def __init__(self, provider: str = "mimo"):
        """
        初始化 LLM 客户端

        Args:
            provider: 提供商名称，可选 "mimo" 或 "openai"
        """
        self.provider = provider
        config = settings.get_llm_config(provider)

        self.client = OpenAI(
            api_key=config["api_key"],
            base_url=config["base_url"],
        )
        self.model = config["model"]

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
        **kwargs
    ) -> str:
        """
        发送对话请求

        Args:
            messages: 消息列表，格式为 [{"role": "user", "content": "..."}]
            temperature: 温度参数，控制随机性
            max_tokens: 最大生成 token 数
            **kwargs: 其他参数

        Returns:
            str: 模型回复内容
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            return response.choices[0].message.content
        except Exception as e:
            raise Exception(f"LLM API 调用失败 ({self.provider}): {str(e)}")

    def chat_with_reasoning(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
        **kwargs
    ) -> Dict[str, str]:
        """
        发送对话请求，返回推理过程和最终回答

        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大生成 token 数
            **kwargs: 其他参数

        Returns:
            dict: 包含 reasoning 和 content 的字典
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )

            message = response.choices[0].message
            return {
                "reasoning": getattr(message, "reasoning_content", None),
                "content": message.content,
            }
        except Exception as e:
            raise Exception(f"LLM API 调用失败 ({self.provider}): {str(e)}")


class EmbeddingClient:
    """Embedding API 客户端"""

    def __init__(self):
        """初始化 Embedding 客户端"""
        config = settings.get_embedding_config()

        self.client = OpenAI(
            api_key=config["api_key"],
            base_url=config["base_url"],
        )
        self.model = config["model"]

    def embed(self, text: str) -> List[float]:
        """
        获取文本的向量表示

        Args:
            text: 输入文本

        Returns:
            List[float]: 向量列表
        """
        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=text,
            )
            return response.data[0].embedding
        except Exception as e:
            raise Exception(f"Embedding API 调用失败: {str(e)}")

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        批量获取文本的向量表示

        Args:
            texts: 文本列表

        Returns:
            List[List[float]]: 向量列表的列表
        """
        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=texts,
            )
            return [item.embedding for item in response.data]
        except Exception as e:
            raise Exception(f"Embedding API 批量调用失败: {str(e)}")


# 创建全局客户端实例
llm_client = LLMClient(provider="mimo")
embedding_client = EmbeddingClient()
