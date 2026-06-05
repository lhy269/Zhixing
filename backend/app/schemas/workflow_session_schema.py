"""
WorkflowSession Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class WorkflowSessionResponse(BaseModel):
    """会话状态响应"""
    id: str
    workspace_id: str
    current_stage: str
    active_paper_ids: List[str] = []
    active_task_plan_id: Optional[str] = None
    active_code_context_id: Optional[str] = None
    last_user_intent: Optional[str] = None
    temporary_context: Dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkflowSessionUpdateRequest(BaseModel):
    """会话状态更新请求"""
    current_stage: Optional[str] = None
    last_user_intent: Optional[str] = None
    temporary_context: Optional[Dict[str, Any]] = None


class PaperActionRequest(BaseModel):
    """论文操作请求"""
    paper_id: str = Field(..., description="论文 ID")
