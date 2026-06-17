"""Mapping between SQL chunks and vector database points."""

from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey
from ..db.base import Base


class VectorIndexRecord(Base):
    """Vector point lifecycle record for one chunk."""

    __tablename__ = "vector_index_records"

    id = Column(String(36), primary_key=True, index=True)
    chunk_id = Column(String(36), ForeignKey("knowledge_chunks.id"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)
    source_id = Column(String(36), ForeignKey("knowledge_sources.id"), nullable=False, index=True)
    version_id = Column(String(36), ForeignKey("knowledge_source_versions.id"), nullable=False, index=True)

    collection_name = Column(String(100), nullable=False)
    point_id = Column(String(128), nullable=False, index=True)
    vector_name = Column(String(50), default="dense")
    embedding_model = Column(String(100), nullable=False)
    status = Column(String(30), default="active", index=True, comment="active/stale/failed")

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<VectorIndexRecord(chunk_id={self.chunk_id}, point_id={self.point_id}, status={self.status})>"
