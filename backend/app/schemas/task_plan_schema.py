"""
TaskPlan Pydantic Schema
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class TaskItemResponse(BaseModel):
    """任务项响应"""
    id: str
    task_plan_id: str
    title: str
    description: Optional[str] = None
    input_info: Optional[str] = None
    output_info: Optional[str] = None
    risks: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    priority: str = "medium"
    status: str = "pending"
    order_index: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class TaskPlanResponse(BaseModel):
    """任务计划响应"""
    id: str
    workspace_id: str
    title: str
    description: Optional[str] = None
    status: str = "pending"
    model_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[TaskItemResponse] = []

    class Config:
        from_attributes = True


class TaskPlanListResponse(BaseModel):
    """任务计划列表响应"""
    plans: List[TaskPlanResponse]
    total: int


class TaskItemUpdateRequest(BaseModel):
    """任务项更新请求"""
    status: Optional[str] = Field(None, description="状态：pending/in_progress/completed")
    priority: Optional[str] = Field(None, description="优先级：high/medium/low")
