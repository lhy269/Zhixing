"""
知行工作台配置管理模块

使用 pydantic-settings 管理所有配置，支持从 .env 文件加载。
"""

import os
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """应用配置"""

    # ============== 应用配置 ==============
    APP_NAME: str = "知行工作台"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # ============== LLM API 配置 ==============
    # 主选：mimo-v2.5-pro
    MIMO_API_KEY: str
    MIMO_BASE_URL: str
    MIMO_MODEL: str = "mimo-v2.5-pro"

    # 备用：OpenAI 中转站
    OPENAI_API_KEY: str
    OPENAI_BASE_URL: str
    OPENAI_MODEL: str = "gpt-4o"

    # Embedding 配置
    EMBEDDING_API_KEY: str
    EMBEDDING_BASE_URL: str
    EMBEDDING_MODEL: str = "text-embedding-3-small"

    # ============== 数据库配置 ==============
    DATABASE_URL: str = "sqlite:///./zhixing.db"

    # ============== 文件存储配置 ==============
    UPLOAD_DIR: str = "./uploads"
    PDF_DIR: str = "./uploads/pdfs"
    TEMPLATE_DIR: str = "./uploads/templates"
    EXPORT_DIR: str = "./exports"

    # ============== 论文搜索配置 ==============
    OPENALEX_API_KEY: str = ""
    PAPER_SEARCH_DEFAULT_PROVIDER: str = "openalex"
    CONTACT_EMAIL: str = "lhy020699@gmail.com"

    # ============== PDF 索引安全阈值 ==============
    MAX_PDF_SIZE_MB: int = 30
    MAX_PAGES_PER_INDEX: int = 1000  # 单篇最大页数
    MAX_CHUNKS_PER_PAPER: int = 300
    CHUNK_BATCH_SIZE: int = 20
    EMBEDDING_BATCH_SIZE: int = 16
    MAX_CHARS_PER_CHUNK: int = 2400  # 600 tokens × 4 字符/token
    CHUNK_OVERLAP_CHARS: int = 400   # 100 tokens × 4 字符/token
    MAX_CHARS_PER_PAGE: int = 8000   # 单页最大字符数

    # ============== 多模态配置 ==============
    USE_MULTIMODAL: bool = True
    MIMO_VISION_MODEL: str = "mimo-v2.5"  # 视觉模型

    class Config:
        """配置类设置"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

    def get_llm_config(self, provider: str = "mimo") -> dict:
        """
        获取 LLM 配置

        Args:
            provider: 提供商名称，可选 "mimo" 或 "openai"

        Returns:
            dict: 包含 api_key, base_url, model 的配置字典
        """
        if provider == "mimo":
            return {
                "api_key": self.MIMO_API_KEY,
                "base_url": self.MIMO_BASE_URL,
                "model": self.MIMO_MODEL,
            }
        elif provider == "openai":
            return {
                "api_key": self.OPENAI_API_KEY,
                "base_url": self.OPENAI_BASE_URL,
                "model": self.OPENAI_MODEL,
            }
        else:
            raise ValueError(f"不支持的 LLM 提供商: {provider}")

    def get_embedding_config(self) -> dict:
        """
        获取 Embedding 配置

        Returns:
            dict: 包含 api_key, base_url, model 的配置字典
        """
        return {
            "api_key": self.EMBEDDING_API_KEY,
            "base_url": self.EMBEDDING_BASE_URL,
            "model": self.EMBEDDING_MODEL,
        }

    def ensure_directories(self):
        """确保所有必要的目录存在"""
        directories = [
            self.UPLOAD_DIR,
            self.PDF_DIR,
            self.TEMPLATE_DIR,
            self.EXPORT_DIR,
        ]
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)


# 创建全局配置实例
settings = Settings()

# 确保目录存在
settings.ensure_directories()
