"""
Vector Store Factory

应用级向量库单例工厂。
确保入库和查询使用同一个向量库实例。
"""

import os
import logging
from typing import Optional

from ..tools.vector_store.base import VectorStore
from ..core.config import settings

logger = logging.getLogger(__name__)

# 全局单例
_vector_store_instance: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    """
    获取向量库单例。

    首次调用时创建实例，后续调用返回同一个实例。
    确保入库和查询使用同一个向量库。

    Returns:
        VectorStore 实例
    """
    global _vector_store_instance

    if _vector_store_instance is None:
        # 优先 Qdrant（本地模式，全平台稳定）
        # 环境变量 FORCE_INMEMORY_VECTOR=1 强制 InMemory
        force_inmem = os.environ.get("FORCE_INMEMORY_VECTOR") == "1"
        if force_inmem:
            from ..tools.vector_store.in_memory_store import InMemoryVectorStore
            _vector_store_instance = InMemoryVectorStore()
            logger.info("FORCE_INMEMORY_VECTOR=1: 使用 InMemoryVectorStore")
            return _vector_store_instance

        try:
            from ..tools.vector_store.qdrant_store import QdrantVectorStore
            _vector_store_instance = QdrantVectorStore()
            _vector_store_instance.client  # eager init
            logger.info(f"使用 QdrantVectorStore (local mode)")
        except Exception as e:
            logger.warning(f"Qdrant 不可用（{e}），回退到 InMemoryVectorStore")
            from ..tools.vector_store.in_memory_store import InMemoryVectorStore
            _vector_store_instance = InMemoryVectorStore()
            logger.info("使用 InMemoryVectorStore")

    return _vector_store_instance


def reset_vector_store():
    """
    重置向量库单例（仅用于测试）。
    """
    global _vector_store_instance
    _vector_store_instance = None
