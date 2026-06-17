"""Structured item inside a wiki-like knowledge page."""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Float, ForeignKey
from ..db.base import Base


class WikiItem(Base):
    """A structured knowledge item with evidence back-links."""

    __tablename__ = "wiki_items"

    id = Column(String(36), primary_key=True, index=True)
    page_id = Column(String(36), ForeignKey("wiki_pages.id"), nullable=False, index=True)
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False, index=True)

    item_type = Column(String(50), nullable=False, index=True, comment="risk/decision/action_item/term/insight")
    title = Column(String(300), nullable=False)
    content_json = Column(JSON, default=dict)
    source_ids_json = Column(JSON, default=list)
    chunk_ids_json = Column(JSON, default=list)
    confidence = Column(Float, nullable=True)
    status = Column(String(30), default="active", index=True)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<WikiItem(id={self.id}, type={self.item_type}, title={self.title})>"
