"""Pydantic schemas for generic knowledge sources."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class KnowledgeSourceCreate(BaseModel):
    type: str = Field(..., description="paper/meeting_note/project_doc/policy_doc")
    title: str = Field(..., min_length=1, max_length=500)
    origin: str = Field(default="upload", description="upload/web/manual")
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class KnowledgeSourceResponse(BaseModel):
    id: str
    workspace_id: str
    type: str
    title: str
    origin: str
    current_version_id: Optional[str] = None
    status: str
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeSourceListResponse(BaseModel):
    total: int
    items: List[KnowledgeSourceResponse]


class KnowledgeSourceVersionResponse(BaseModel):
    id: str
    source_id: str
    file_path: Optional[str] = None
    content_hash: str
    parser_name: str
    parser_version: str
    chunker_config_json: Dict[str, Any] = Field(default_factory=dict)
    embedding_model: str
    index_status: str
    error_message: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class KnowledgeChunkResponse(BaseModel):
    id: str
    workspace_id: str
    source_id: str
    version_id: str
    chunk_index: int
    text: str
    section_title: Optional[str] = None
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    token_count: Optional[int] = None
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    class Config:
        from_attributes = True
