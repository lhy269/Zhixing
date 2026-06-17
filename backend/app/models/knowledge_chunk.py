"""Generic chunk model for indexed knowledge."""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Integer, JSON, ForeignKey
from ..db.base import Base


class KnowledgeChunk(Base):
    """Text chunk tied to a concrete source version."""

    __tablename__ = "knowledge_chunks"

    id = Column(String(36), primary_key=True, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)
    source_id = Column(String(36), ForeignKey("knowledge_sources.id"), nullable=False, index=True)
    version_id = Column(String(36), ForeignKey("knowledge_source_versions.id"), nullable=False, index=True)

    chunk_index = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)
    section_title = Column(String(300), nullable=True)
    page_start = Column(Integer, nullable=True)
    page_end = Column(Integer, nullable=True)
    token_count = Column(Integer, nullable=True)
    parent_chunk_id = Column(String(36), nullable=True, index=True, comment="父级 section chunk ID，用于 parent-child 上下文扩展")
    metadata_json = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<KnowledgeChunk(id={self.id}, source_id={self.source_id}, index={self.chunk_index})>"
