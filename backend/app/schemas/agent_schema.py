"""
Agent Schema

定义 Agent 相关的请求/响应结构。
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    """Agent 聊天请求"""
    message: str = Field(..., min_length=1, max_length=2000, description="用户输入")
    workspace_id: str = Field(default="default", description="工作区 ID")


class AgentChatResponse(BaseModel):
    """Agent 聊天响应"""
    success: bool = Field(..., description="是否成功")
    response: str = Field(..., description="回复内容")
    intent: str = Field(..., description="识别的意图")
    tool_called: List[str] = Field(default_factory=list, description="调用的工具列表")
    tool_results: List[Dict[str, Any]] = Field(default_factory=list, description="工具执行结果")
    reasoning_summary: str = Field(default="", description="推理摘要")
    consistency_score: float = Field(default=1.0, description="一致性分数")
    agent_run_id: Optional[str] = Field(default=None, description="Agent 运行 ID")


class AgentToolListResponse(BaseModel):
    """工具列表响应"""
    tools: List[Dict[str, Any]] = Field(..., description="工具列表")
    total: int = Field(..., description="工具总数")
