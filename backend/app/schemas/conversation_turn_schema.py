"""
ConversationTurn Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class ConversationTurnResponse(BaseModel):
    """对话记录响应"""
    id: str
    workspace_id: str
    paper_id: Optional[str] = None
    agent_run_id: Optional[str] = None
    role: str
    content: str
    stage: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationTurnListResponse(BaseModel):
    """对话记录列表响应"""
    turns: List[ConversationTurnResponse]
    total: int
    page: int
    page_size: int


class ConversationTurnQueryRequest(BaseModel):
    """对话记录查询请求"""
    workspace_id: Optional[str] = None
    paper_id: Optional[str] = None
    role: Optional[str] = None
    page: int = 1
    page_size: int = 50
