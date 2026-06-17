"""Version model for a knowledge source."""

from datetime import datetime
from sqlalchemy import Boolean, Column, String, Text, DateTime, JSON, ForeignKey
from ..db.base import Base


class KnowledgeSourceVersion(Base):
    """A parsed/indexed version of a knowledge source."""

    __tablename__ = "knowledge_source_versions"

    id = Column(String(36), primary_key=True, index=True)
    source_id = Column(String(36), ForeignKey("knowledge_sources.id"), nullable=False, index=True)

    file_path = Column(String(500), nullable=True)
    content_hash = Column(String(128), nullable=False, index=True)
    parser_name = Column(String(100), nullable=False)
    parser_version = Column(String(50), nullable=False, default="1")
    chunker_config_json = Column(JSON, default=dict)
    embedding_model = Column(String(100), nullable=False)
    index_status = Column(String(30), default="pending", index=True)
    error_message = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, index=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<KnowledgeSourceVersion(id={self.id}, source_id={self.source_id}, active={self.is_active})>"
