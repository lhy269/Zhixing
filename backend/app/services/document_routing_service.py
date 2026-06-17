"""
Document Routing Service

多文档场景下，query 先决定查哪些文档，避免对所有 chunk 平铺检索。
通过 document summary 向量检索选文档。
"""

import uuid
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy.orm import Session

from ..repositories.knowledge_source_repo import KnowledgeSourceRepository

logger = logging.getLogger(__name__)

DOC_SUMMARIES_COLLECTION = "doc_summaries"


def _get_embedding_client():
    from ..core.llm import embedding_client
    return embedding_client


def _build_doc_summary(source_type: str, title: str, text: str, chunk_count: int) -> str:
    """
    构建文档摘要（模板型，不调 LLM）。

    文档摘要由标题 + 前 300 字正文 + chunk 数构成，
    足够让 embedding 区分不同文档。
    """
    preview = text[:300].replace("\n", " ").strip()
    return f"[{source_type}] {title}. {preview}. ({chunk_count} chunks)"


class DocumentRoutingService:
    """
    多文档路由。

    为每个文档生成摘要并嵌入到 doc_summaries collection，
    查询时检索相关文档，返回 source_ids 列表。
    """

    def __init__(self, vector_store, db: Session):
        self.vector_store = vector_store
        self.source_repo = KnowledgeSourceRepository(db)

    def index_summary(
        self,
        source_id: str,
        workspace_id: str,
        source_type: str,
        title: str,
        text_preview: str,
        chunk_count: int,
    ) -> Optional[str]:
        """
        为文档生成并索引摘要。

        Returns:
            point_id 或 None（失败时）
        """
        try:
            summary = _build_doc_summary(source_type, title, text_preview, chunk_count)
            embedding = _get_embedding_client().embed(summary)
            point_id = f"doc_summary:{source_id}"

            self.vector_store.upsert_chunks(
                collection_name=DOC_SUMMARIES_COLLECTION,
                points=[{
                    "point_id": point_id,
                    "vector": embedding,
                    "text": summary,
                    "payload": {
                        "source_id": source_id,
                        "workspace_id": workspace_id,
                        "source_type": source_type,
                        "title": title,
                        "chunk_count": chunk_count,
                        "is_active": True,
                    },
                }],
            )
            logger.info(f"Document summary indexed: {source_id} ({chunk_count} chunks)")
            return point_id
        except Exception as e:
            logger.warning(f"Document summary indexing failed for {source_id}: {e}")
            return None

    def route(
        self,
        query: str,
        workspace_id: str,
        top_n: int = 5,
    ) -> Dict[str, Any]:
        """
        查询时路由到相关文档。

        Returns:
            {
                "source_ids": list[str],
                "scores": list[dict],
                "total_docs": int,
            }
        """
        try:
            query_vector = _get_embedding_client().embed(query)

            results = self.vector_store.search(
                collection_name=DOC_SUMMARIES_COLLECTION,
                query_vector=query_vector,
                filters={"workspace_id": workspace_id, "is_active": True},
                top_k=min(top_n * 2, 20),
            )

            # 去重（同一 source 可能有多个版本）
            seen = set()
            ranked = []
            for r in results:
                payload = r.get("payload", {})
                sid = payload.get("source_id", "")
                if sid and sid not in seen:
                    seen.add(sid)
                    ranked.append({
                        "source_id": sid,
                        "title": payload.get("title", ""),
                        "score": r.get("score", 0),
                        "chunk_count": payload.get("chunk_count", 0),
                    })
                if len(ranked) >= top_n:
                    break

            source_ids = [r["source_id"] for r in ranked]

            logger.info(
                f"Document routing: query='{query[:50]}', "
                f"matched={len(source_ids)}/{len(results)}"
            )

            return {
                "source_ids": source_ids,
                "scores": ranked,
                "total_docs": len(source_ids),
            }

        except Exception as e:
            logger.warning(f"Document routing failed, returning all: {e}")
            # 降级：返回 workspace 下所有活跃文档
            sources = self.source_repo.get_by_workspace(workspace_id)
            return {
                "source_ids": [s.id for s in sources[:top_n]],
                "scores": [],
                "total_docs": len(sources),
                "fallback": True,
            }
