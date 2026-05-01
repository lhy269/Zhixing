"""
Workspace Pydantic Schema

定义 Workspace 的输入输出结构。
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class WorkspaceCreate(BaseModel):
    """创建工作区请求"""
    name: str = Field(..., min_length=1, max_length=100, description="工作区名称")
    description: Optional[str] = Field(None, description="工作区描述")
    goal: Optional[str] = Field(None, description="当前项目目标")
    current_progress: List[str] = Field(default_factory=list, description="已完成事项")
    constraints: List[str] = Field(default_factory=list, description="限制条件")
    next_plan: List[str] = Field(default_factory=list, description="下一步计划")


class WorkspaceUpdate(BaseModel):
    """更新工作区请求"""
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="工作区名称")
    description: Optional[str] = Field(None, description="工作区描述")
    goal: Optional[str] = Field(None, description="当前项目目标")
    current_progress: Optional[List[str]] = Field(None, description="已完成事项")
    constraints: Optional[List[str]] = Field(None, description="限制条件")
    next_plan: Optional[List[str]] = Field(None, description="下一步计划")


class WorkspaceResponse(BaseModel):
    """工作区响应"""
    id: str = Field(..., description="工作区 ID")
    name: str = Field(..., description="工作区名称")
    description: Optional[str] = Field(None, description="工作区描述")
    goal: Optional[str] = Field(None, description="当前项目目标")
    current_progress: List[str] = Field(default_factory=list, description="已完成事项")
    constraints: List[str] = Field(default_factory=list, description="限制条件")
    next_plan: List[str] = Field(default_factory=list, description="下一步计划")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


class WorkspaceListResponse(BaseModel):
    """工作区列表响应"""
    total: int = Field(..., description="总数")
    items: List[WorkspaceResponse] = Field(..., description="工作区列表")
