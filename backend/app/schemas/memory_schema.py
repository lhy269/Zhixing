"""
MemoryEvent / UserMemory Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class MemoryEventResponse(BaseModel):
    """记忆事件响应"""
    id: str
    workspace_id: str
    source_type: str
    source_id: Optional[str] = None
    event_type: str
    title: str
    content: str
    importance: float = 0.5
    confidence: float = 0.5
    tags: List[str] = []
    created_at: datetime

    class Config:
        from_attributes = True


class UserMemoryResponse(BaseModel):
    """用户记忆响应"""
    id: str
    workspace_id: str
    memory_type: str
    content: str
    evidence_source: Optional[str] = None
    evidence_id: Optional[str] = None
    confidence: float = 0.5
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MemoryEventListResponse(BaseModel):
    """记忆事件列表响应"""
    events: List[MemoryEventResponse]
    total: int


class UserMemoryListResponse(BaseModel):
    """用户记忆列表响应"""
    memories: List[UserMemoryResponse]
    total: int
