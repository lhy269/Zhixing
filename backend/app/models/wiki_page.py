"""Wiki-like generated knowledge page model."""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey
from ..db.base import Base


class WikiPage(Base):
    """A structured knowledge page generated from workspace sources."""

    __tablename__ = "wiki_pages"

    id = Column(String(36), primary_key=True, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)
    page_type = Column(String(50), nullable=False, index=True, comment="risk_register/decision_log/action_items/etc")
    title = Column(String(300), nullable=False)
    summary = Column(Text, nullable=True)
    status = Column(String(30), default="active", index=True)
    metadata_json = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<WikiPage(id={self.id}, type={self.page_type}, title={self.title})>"
