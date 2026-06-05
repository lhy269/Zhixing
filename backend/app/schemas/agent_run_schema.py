"""
AgentRun / ToolCall Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class ToolCallResponse(BaseModel):
    """工具调用响应"""
    id: str
    agent_run_id: str
    tool_name: str
    tool_input: Optional[Dict[str, Any]] = None
    tool_output: Optional[Dict[str, Any]] = None
    status: str
    error_message: Optional[str] = None
    latency_ms: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AgentRunResponse(BaseModel):
    """Agent 运行记录响应"""
    id: str
    workspace_id: str
    stage: str
    intent: Optional[str] = None
    input_message: Optional[str] = None
    output_response: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    reasoning_summary: Optional[str] = None
    consistency_score: Optional[float] = None
    tool_called: Optional[List[str]] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    created_at: datetime
    tool_calls: Optional[List[ToolCallResponse]] = None

    class Config:
        from_attributes = True


class AgentRunListResponse(BaseModel):
    """Agent 运行记录列表响应"""
    runs: List[AgentRunResponse]
    total: int
    page: int
    page_size: int


class AgentRunQueryRequest(BaseModel):
    """Agent 运行记录查询请求"""
    workspace_id: Optional[str] = None
    stage: Optional[str] = None
    status: Optional[str] = None
    page: int = 1
    page_size: int = 20
