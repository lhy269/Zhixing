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
    # 文本默认使用 DeepSeek，多模态默认使用 MiniMax。
    LLM_PROVIDER: str = "deepseek"
    VISION_PROVIDER: str = "minimax"

    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-v4-flash"

    MINIMAX_API_KEY: str = ""
    MINIMAX_BASE_URL: str = "https://api.minimaxi.com/v1"
    MINIMAX_MODEL: str = "MiniMax-M3"

    # 兼容旧配置：mimo 已不作为默认 provider。
    MIMO_API_KEY: str = ""
    MIMO_BASE_URL: str = "https://token-plan-cn.xiaomimimo.com/v1"
    MIMO_MODEL: str = "mimo-v2.5-pro"

    # 备用：OpenAI 中转站
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.gptsapi.net/v1"
    OPENAI_MODEL: str = "gpt-4o"

    # Embedding 配置
    EMBEDDING_API_KEY: str
    EMBEDDING_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    EMBEDDING_MODEL: str = "qwen3-vl-embedding"

    # ============== 数据库配置 ==============
    DATABASE_URL: str = "sqlite:///./zhixing.db"

    # PostgreSQL 连接（生产/简历部署推荐）
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "zhixing"
    POSTGRES_PASSWORD: str = "zhixing123"
    POSTGRES_DATABASE: str = "zhixing"

    # MySQL 连接（兼容旧 docker-compose）
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "zhixing"
    MYSQL_PASSWORD: str = "zhixing123"
    MYSQL_DATABASE: str = "zhixing"

    # ============== Redis / Celery 配置 ==============
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    INGESTION_ASYNC_DEFAULT: bool = True

    # ============== 文件存储配置 ==============
    UPLOAD_DIR: str = "./uploads"
    PDF_DIR: str = "./uploads/pdfs"
    TEMPLATE_DIR: str = "./uploads/templates"
    EXPORT_DIR: str = "./exports"
    STORAGE_DIR: str = "./storage"
    CHROMA_DIR: str = "./storage/chroma"  # 已弃用，保留兼容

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
    MIMO_VISION_MODEL: str = "mimo-v2.5"  # 兼容旧字段

    class Config:
        """配置类设置"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

    def get_llm_config(self, provider: str | None = None) -> dict:
        """
        获取 LLM 配置

        Args:
            provider: 提供商名称，可选 "deepseek"、"minimax"、"mimo" 或 "openai"

        Returns:
            dict: 包含 api_key, base_url, model 的配置字典
        """
        provider = provider or self.LLM_PROVIDER
        provider = provider.lower()

        if provider == "deepseek":
            return {
                "provider": "deepseek",
                "api_key": self.DEEPSEEK_API_KEY,
                "base_url": self.DEEPSEEK_BASE_URL,
                "model": self.DEEPSEEK_MODEL,
            }
        elif provider == "minimax":
            return {
                "provider": "minimax",
                "api_key": self.MINIMAX_API_KEY,
                "base_url": self.MINIMAX_BASE_URL,
                "model": self.MINIMAX_MODEL,
            }
        elif provider == "mimo":
            return {
                "provider": "mimo",
                "api_key": self.MIMO_API_KEY,
                "base_url": self.MIMO_BASE_URL,
                "model": self.MIMO_MODEL,
            }
        elif provider == "openai":
            return {
                "provider": "openai",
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
            self.CHROMA_DIR,
        ]
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)


# 创建全局配置实例
settings = Settings()

# 确保目录存在
settings.ensure_directories()
