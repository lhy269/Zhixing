"""
Vector Index Service

封装向量嵌入和向量库写入，记录 VectorIndexRecord。
"""

import uuid
import logging
from typing import List, Dict, Any, Optional

from sqlalchemy.orm import Session

from ..core.config import settings
from ..repositories.vector_index_record_repo import VectorIndexRecordRepository

logger = logging.getLogger(__name__)


def _get_embedding_client():
    """延迟导入 embedding_client，避免模块级别初始化。"""
    from ..core.llm import embedding_client
    return embedding_client


class VectorIndexService:
    """将 chunks 嵌入并写入向量库，记录 VectorIndexRecord。"""

    def __init__(self, vector_store, db: Session):
        """
        初始化向量索引服务。

        Args:
            vector_store: VectorStore 实现（InMemoryVectorStore / QdrantVectorStore / ChromaVectorStore）
            db: 数据库会话
        """
        self.vector_store = vector_store
        self.record_repo = VectorIndexRecordRepository(db)

    def index_chunks(
        self,
        chunks: List[Dict[str, Any]],
        version_id: str,
        source_id: str,
        workspace_id: str,
        source_title: str = "",
        collection_name: str = "knowledge_chunks",
        embedding_model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        将 chunks 嵌入并写入向量库。

        Args:
            chunks: chunk 列表，每个 chunk 包含：
                - chunk_index: int
                - text: str
                - section_title: str | None
                - page_start: int | None
                - page_end: int | None
                - token_count: int
            version_id: 版本 ID
            source_id: 知识源 ID
            workspace_id: 工作区 ID
            source_title: 知识源标题（用于 payload）
            collection_name: 向量库集合名
            embedding_model: 嵌入模型名称

        Returns:
            {
                "indexed_count": int,
                "point_ids": list[str],
            }
        """
        if not chunks:
            return {"indexed_count": 0, "point_ids": []}

        if embedding_model is None:
            embedding_model = settings.EMBEDDING_MODEL

        # 1. 批量嵌入
        texts = [chunk["text"] for chunk in chunks]
        logger.info(f"开始嵌入 {len(texts)} 个 chunks")

        try:
            embeddings = _get_embedding_client().embed_batch(texts)
        except Exception as e:
            logger.error(f"嵌入失败: {e}")
            raise

        # 2. 构建 points
        points = []
        point_ids = []
        records = []

        for i, chunk in enumerate(chunks):
            point_id = f"{version_id}:{chunk['chunk_index']}"
            point_ids.append(point_id)

            points.append({
                "point_id": point_id,
                "vector": embeddings[i],
                "text": chunk["text"],
                "payload": {
                    "workspace_id": workspace_id,
                    "source_id": source_id,
                    "version_id": version_id,
                    "chunk_id": f"{version_id}:{chunk['chunk_index']}",
                    "source_title": source_title,
                    "section_title": chunk.get("section_title", ""),
                    "page_start": chunk.get("page_start"),
                    "page_end": chunk.get("page_end"),
                    "is_active": True,
                    "is_reference": chunk.get("is_reference", False),
                    "contains_image_description": chunk.get("is_figure_caption", False),
                    "contains_table": chunk.get("is_table", False),
                },
            })

            records.append({
                "id": str(uuid.uuid4()),
                "chunk_id": f"{version_id}:{chunk['chunk_index']}",
                "workspace_id": workspace_id,
                "source_id": source_id,
                "version_id": version_id,
                "collection_name": collection_name,
                "point_id": point_id,
                "vector_name": "dense",
                "embedding_model": embedding_model,
                "status": "active",
            })

        # 3. 写入向量库
        logger.info(f"写入 {len(points)} 个向量到 {collection_name}")
        try:
            result = self.vector_store.upsert_chunks(
                collection_name=collection_name,
                points=points,
            )
            logger.info(f"向量库写入完成: {result}")
        except Exception as e:
            logger.error(f"向量库写入失败: {e}")
            raise

        # 4. 记录 VectorIndexRecord
        try:
            self.record_repo.create_batch(records)
            logger.info(f"创建 {len(records)} 条 VectorIndexRecord")
        except Exception as e:
            logger.error(f"VectorIndexRecord 创建失败: {e}")
            raise

        return {
            "indexed_count": len(points),
            "point_ids": point_ids,
        }

    def deactivate_version(
        self,
        collection_name: str,
        source_id: str,
        version_id: str,
    ) -> Dict[str, Any]:
        """
        标记指定版本的向量为 inactive。

        Args:
            collection_name: 向量库集合名
            source_id: 知识源 ID
            version_id: 版本 ID

        Returns:
            {
                "updated": int,
            }
        """
        # 1. 更新向量库
        result = self.vector_store.mark_inactive_by_source_version(
            collection_name=collection_name,
            source_id=source_id,
            version_id=version_id,
        )

        # 2. 更新 VectorIndexRecord 状态
        self.record_repo.mark_stale_by_version(version_id)

        logger.info(f"已标记版本 {version_id} 的向量为 inactive")
        return result


# 全局实例（需要在运行时注入 vector_store 和 db）
# vector_index_service = VectorIndexService(vector_store, db)
