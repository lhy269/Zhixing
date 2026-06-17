"""
ChunkProvider

为 BM25/hybrid retriever 提供统一的 chunk 加载接口。
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

from sqlalchemy.orm import Session


class ChunkProvider(ABC):
    """抽象 chunk 提供者。"""

    @abstractmethod
    def load_chunks(
        self,
        workspace_id: str,
        source_ids: Optional[List[str]] = None,
        include_references: bool = False,
        include_image_descriptions: bool = False,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        """
        加载用于 BM25 索引的 chunk 列表。

        Returns:
            [
                {
                    "chunk_id": str,
                    "text": str,
                    "section_title": str,
                    "page_start": int | None,
                    "page_end": int | None,
                },
                ...
            ]
        """
        ...


class SQLAlchemyChunkProvider(ChunkProvider):
    """
    基于 SQLAlchemy 的 chunk 提供者。

    通过 KnowledgeSource → KnowledgeVersion → KnowledgeChunk 链路加载。
    """

    def __init__(self, db: Session):
        self.db = db

    def load_chunks(
        self,
        workspace_id: str,
        source_ids: Optional[List[str]] = None,
        include_references: bool = False,
        include_image_descriptions: bool = False,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        from ...repositories.knowledge_source_repo import (
            KnowledgeSourceRepository,
            KnowledgeSourceVersionRepository,
        )
        from ...repositories.knowledge_chunk_repo import KnowledgeChunkRepository

        source_repo = KnowledgeSourceRepository(self.db)
        version_repo = KnowledgeSourceVersionRepository(self.db)
        chunk_repo = KnowledgeChunkRepository(self.db)

        chunks = []
        sources = source_repo.get_by_workspace(workspace_id)
        if source_ids:
            sources = [s for s in sources if s.id in source_ids]

        for source in sources[:50]:
            versions = version_repo.get_by_source(source.id)
            for version in versions[:5]:
                if not version.is_active:
                    continue
                try:
                    version_chunks = chunk_repo.get_by_source(version.source_id)
                except Exception:
                    continue

                for chunk in version_chunks[:100]:
                    meta = chunk.metadata_json or {}
                    if not include_references and meta.get("is_reference"):
                        continue
                    if not include_image_descriptions and meta.get("contains_image_description"):
                        continue

                    chunks.append({
                        "chunk_id": chunk.id,
                        "text": chunk.text or "",
                        "section_title": chunk.section_title or "",
                        "page_start": chunk.page_start,
                        "page_end": chunk.page_end,
                    })

                if len(chunks) >= limit:
                    break
            if len(chunks) >= limit:
                break

        return chunks


class DictChunkProvider(ChunkProvider):
    """基于内存 dict 的 chunk 提供者（用于测试）。"""

    def __init__(self, chunks: List[Dict[str, Any]]):
        self._chunks = chunks

    def load_chunks(self, **kwargs) -> List[Dict[str, Any]]:
        return self._chunks
