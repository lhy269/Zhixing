"""Generic knowledge source model."""

from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, ForeignKey
from ..db.base import Base


class KnowledgeSource(Base):
    """A source document or knowledge artifact inside a workspace."""

    __tablename__ = "knowledge_sources"

    id = Column(String(36), primary_key=True, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)

    type = Column(String(50), nullable=False, index=True, comment="paper/meeting_note/project_doc/policy_doc")
    title = Column(String(500), nullable=False)
    origin = Column(String(50), default="upload", comment="upload/web/manual")
    current_version_id = Column(String(36), nullable=True, index=True)
    status = Column(String(30), default="pending", index=True, comment="pending/parsing/indexed/failed")
    metadata_json = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<KnowledgeSource(id={self.id}, type={self.type}, title={self.title[:30]}...)>"
