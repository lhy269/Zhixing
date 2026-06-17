"""Repository for generic knowledge chunks."""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.knowledge_chunk import KnowledgeChunk


class KnowledgeChunkRepository:
    """Database operations for knowledge chunks."""

    def __init__(self, db: Session):
        self.db = db

    def create_batch(self, chunks_data: List[dict]) -> List[KnowledgeChunk]:
        chunks = [KnowledgeChunk(**data) for data in chunks_data]
        self.db.add_all(chunks)
        self.db.commit()
        return chunks

    def get_by_id(self, chunk_id: str) -> Optional[KnowledgeChunk]:
        return self.db.query(KnowledgeChunk).filter(KnowledgeChunk.id == chunk_id).first()

    def get_by_ids(self, chunk_ids: List[str]) -> List[KnowledgeChunk]:
        if not chunk_ids:
            return []
        return self.db.query(KnowledgeChunk).filter(KnowledgeChunk.id.in_(chunk_ids)).all()

    def get_by_version(self, version_id: str) -> List[KnowledgeChunk]:
        return (
            self.db.query(KnowledgeChunk)
            .filter(KnowledgeChunk.version_id == version_id)
            .order_by(KnowledgeChunk.chunk_index.asc())
            .all()
        )

    def get_by_source(self, source_id: str) -> List[KnowledgeChunk]:
        return (
            self.db.query(KnowledgeChunk)
            .filter(KnowledgeChunk.source_id == source_id)
            .order_by(KnowledgeChunk.chunk_index.asc())
            .all()
        )

    def delete_by_version(self, version_id: str) -> int:
        count = self.db.query(KnowledgeChunk).filter(KnowledgeChunk.version_id == version_id).delete()
        self.db.commit()
        return count
