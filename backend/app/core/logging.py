"""
知行工作台日志配置模块

统一日志格式，避免打印敏感信息。
"""

import logging
import sys
from .config import settings


def setup_logging():
    """配置日志"""
    # 日志格式
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # 配置根日志
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL if hasattr(settings, 'LOG_LEVEL') else "INFO"),
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )

    # 返回 logger
    return logging.getLogger("zhixing")


# 创建全局 logger
logger = setup_logging()


def mask_api_key(key: str) -> str:
    """
    脱敏 API Key

    Args:
        key: 原始 API Key

    Returns:
        str: 脱敏后的 Key，如 "sk-1234***5678"
    """
    if not key or len(key) < 10:
        return "***"
    return key[:6] + "***" + key[-4:]
