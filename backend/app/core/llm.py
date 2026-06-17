"""
知行工作台 LLM API 封装模块

统一封装 LLM API 调用，支持 DeepSeek、MiniMax、mimo 和 OpenAI-compatible 接口。
"""

from typing import List, Dict, Any, Optional
import httpx
from openai import OpenAI
from .config import settings


class LLMClient:
    """LLM API 客户端"""

    def __init__(self, provider: Optional[str] = None):
        """
        初始化 LLM 客户端

        Args:
            provider: 提供商名称，可选 "deepseek"、"minimax"、"mimo" 或 "openai"；为空时使用 settings.LLM_PROVIDER。
        """
        config = settings.get_llm_config(provider)
        self.provider = config["provider"]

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
            message = response.choices[0].message
            content = message.content or getattr(message, "reasoning_content", None)
            return content or ""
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
        self.api_key = config["api_key"]
        self.base_url = config["base_url"].rstrip("/")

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
            if self.model == "qwen3-vl-embedding":
                return self._embed_qwen3_vl(text)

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
            if self.model == "qwen3-vl-embedding":
                return [self._embed_qwen3_vl(text) for text in texts]

            response = self.client.embeddings.create(
                model=self.model,
                input=texts,
            )
            return [item.embedding for item in response.data]
        except Exception as e:
            raise Exception(f"Embedding API 批量调用失败: {str(e)}")

    def _embed_qwen3_vl(self, text: str) -> List[float]:
        """Call DashScope's native multimodal embedding endpoint for qwen3-vl-embedding."""
        url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/multimodal-embedding/multimodal-embedding"
        response = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "input": {"contents": [{"text": text}]},
                "parameters": {"enable_fusion": True},
            },
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        embeddings = data.get("output", {}).get("embeddings", [])
        if not embeddings:
            raise Exception(f"DashScope qwen3-vl-embedding 返回空向量: {data}")
        embedding = embeddings[0].get("embedding")
        if not embedding:
            raise Exception(f"DashScope qwen3-vl-embedding 响应缺少 embedding: {data}")
        return embedding


class VisionClient:
    """视觉模型客户端，用于处理图片/图表"""

    def __init__(self):
        """初始化视觉模型客户端"""
        config = settings.get_llm_config(settings.VISION_PROVIDER)
        self.provider = config["provider"]
        self.client = OpenAI(
            api_key=config["api_key"],
            base_url=config["base_url"],
        )
        self.model = config["model"]

    def describe_image(self, image_path: str, prompt: str = None) -> str:
        """
        描述图片内容

        Args:
            image_path: 图片路径
            prompt: 自定义提示词

        Returns:
            str: 图片描述
        """
        import base64

        try:
            # 读取图片并转为 base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # 构建消息
            if prompt is None:
                prompt = "请详细描述这张图片/图表的内容，包括：1) 图表类型；2) 主要数据/趋势；3) 关键发现。用中文回答。"

            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_data}"
                            },
                        },
                    ],
                }
            ]

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1000,
            )
            return response.choices[0].message.content

        except Exception as e:
            return f"[图片描述失败: {str(e)}]"

    def describe_image_from_bytes(self, image_bytes: bytes, prompt: str = None) -> str:
        """
        从字节数据描述图片

        Args:
            image_bytes: 图片字节数据
            prompt: 自定义提示词

        Returns:
            str: 图片描述
        """
        import base64

        try:
            image_data = base64.b64encode(image_bytes).decode("utf-8")

            if prompt is None:
                prompt = "请详细描述这张图片/图表的内容，包括：1) 图表类型；2) 主要数据/趋势；3) 关键发现。用中文回答。"

            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_data}"
                            },
                        },
                    ],
                }
            ]

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1000,
            )
            return response.choices[0].message.content

        except Exception as e:
            return f"[图片描述失败: {str(e)}]"


# 创建全局客户端实例
llm_client = LLMClient()
embedding_client = EmbeddingClient()
vision_client = VisionClient()
