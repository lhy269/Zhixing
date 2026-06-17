"""Schemas for wiki-like generated knowledge pages."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class WikiPageResponse(BaseModel):
    id: str
    workspace_id: str
    page_type: str
    title: str
    summary: Optional[str] = None
    status: str
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WikiItemResponse(BaseModel):
    id: str
    page_id: str
    workspace_id: str
    item_type: str
    title: str
    content_json: Dict[str, Any] = Field(default_factory=dict)
    source_ids_json: List[str] = Field(default_factory=list)
    chunk_ids_json: List[str] = Field(default_factory=list)
    confidence: Optional[float] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WikiPageWithItemsResponse(WikiPageResponse):
    items: List[WikiItemResponse] = Field(default_factory=list)
