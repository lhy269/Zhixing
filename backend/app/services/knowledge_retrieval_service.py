"""
Knowledge Retrieval Service

从向量库检索相关 chunks，构建 evidence pack。
"""

import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..repositories.knowledge_chunk_repo import KnowledgeChunkRepository
from .evidence_service import build_evidence_pack

logger = logging.getLogger(__name__)


def _get_embedding_client():
    """延迟导入 embedding_client，避免模块级别初始化。"""
    from ..core.llm import embedding_client
    return embedding_client


class KnowledgeRetrievalService:
    """从向量库检索相关 chunks，构建 evidence pack。"""

    def __init__(self, vector_store, db: Session):
        """
        初始化检索服务。

        Args:
            vector_store: VectorStore 实现
            db: 数据库会话
        """
        self.vector_store = vector_store
        self.chunk_repo = KnowledgeChunkRepository(db)

    def retrieve(
        self,
        query: str,
        workspace_id: str,
        source_ids: Optional[List[str]] = None,
        top_k: int = 10,
        collection_name: str = "knowledge_chunks",
        include_references: bool = False,
        include_image_descriptions: bool = False,
        use_hybrid: bool = False,
        use_hierarchical: bool = False,
    ) -> Dict[str, Any]:
        """
        检索相关 chunks。

        Args:
            query: 查询文本
            workspace_id: 工作区 ID
            source_ids: 限定知识源 ID 列表（可选）
            top_k: 返回数量
            collection_name: 向量库集合名
            include_references: 是否包含参考文献（默认 False）
            include_image_descriptions: 是否包含图像描述（默认 False）
            use_hybrid: 是否启用 hybrid+rerank 管道
            use_hierarchical: 是否启用三段式 hierarchical retrieval（doc→section→chunk）

        Returns:
            evidence_pack 格式的检索结果
        """
        logger.info(
            f"开始检索: query='{query}', workspace={workspace_id}, "
            f"top_k={top_k}, hybrid={use_hybrid}, hierarchical={use_hierarchical}"
        )

        # === Hierarchical Pipeline ===
        if use_hierarchical:
            from .rag_pipeline_service import RAGPipelineService
            pipeline = RAGPipelineService(self.vector_store, self.chunk_repo.db)
            return pipeline.retrieve(
                query=query,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=top_k,
                collection_name=collection_name,
                include_references=include_references,
                include_image_descriptions=include_image_descriptions,
                use_hierarchical=True,
            )

        # === Hybrid Pipeline ===
        if use_hybrid:
            from .rag_pipeline_service import RAGPipelineService
            pipeline = RAGPipelineService(self.vector_store, self.chunk_repo.db)
            return pipeline.retrieve(
                query=query,
                workspace_id=workspace_id,
                source_ids=source_ids,
                top_k=top_k,
                collection_name=collection_name,
                include_references=include_references,
                include_image_descriptions=include_image_descriptions,
            )

        # === 原 Dense-only 逻辑（向后兼容） ===
        logger.info(f"开始 dense 检索: query='{query}', workspace={workspace_id}, top_k={top_k}")

        # 1. 构建 filters
        filters = {
            "workspace_id": workspace_id,
            "is_active": True,
        }
        if source_ids:
            filters["source_id"] = source_ids
        if not include_references:
            filters["is_reference"] = False
        if not include_image_descriptions:
            filters["contains_image_description"] = False

        # 2. 生成查询向量
        try:
            query_vector = _get_embedding_client().embed(query)
        except Exception as e:
            logger.error(f"Embedding 失败: {e}")
            raise

        # 3. 向量检索
        try:
            results = self.vector_store.search(
                collection_name=collection_name,
                query_vector=query_vector,
                filters=filters,
                top_k=top_k,
            )
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            raise

        logger.info(f"检索到 {len(results)} 条结果")

        # 4. 补充 chunk 的 text 字段（如果 payload 中缺少）
        enriched_results = self._enrich_results(results)

        # 5. 构建 evidence pack
        evidence_pack = build_evidence_pack(
            query=query,
            filters=filters,
            results=enriched_results,
        )

        return evidence_pack

    def _enrich_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        补充结果中的缺失字段。

        从 KnowledgeChunk 表中获取 text、source_title 等信息。
        """
        enriched = []

        for result in results:
            payload = result.get("payload", {})

            # 如果 text 为空，尝试从数据库获取
            text = result.get("text", "")
            if not text and payload.get("chunk_id"):
                chunk = self.chunk_repo.get_by_id(payload["chunk_id"])
                if chunk:
                    text = chunk.text
                    # 补充其他字段
                    if not payload.get("section_title"):
                        payload["section_title"] = chunk.section_title
                    if not payload.get("page_start"):
                        payload["page_start"] = chunk.page_start
                    if not payload.get("page_end"):
                        payload["page_end"] = chunk.page_end

            enriched.append({
                "chunk_id": payload.get("chunk_id", ""),
                "source_id": payload.get("source_id", ""),
                "version_id": payload.get("version_id", ""),
                "source_title": payload.get("source_title", ""),
                "section_title": payload.get("section_title", ""),
                "page_start": payload.get("page_start"),
                "page_end": payload.get("page_end"),
                "score": result.get("score", 0),
                "text": text,
            })

        return enriched


# 全局实例（需要在运行时注入 vector_store 和 db）
# knowledge_retrieval_service = KnowledgeRetrievalService(vector_store, db)
