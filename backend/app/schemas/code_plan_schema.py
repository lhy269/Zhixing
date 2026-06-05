"""
CodePlan Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class FileSuggestion(BaseModel):
    """文件级修改建议"""
    file_path: str
    action: str  # create / modify / delete
    description: str
    key_changes: List[str] = []


class ImplementationStep(BaseModel):
    """实现步骤"""
    step_number: int
    title: str
    description: str
    files_involved: List[str] = []


class CodePlanCreateRequest(BaseModel):
    """代码规划创建请求"""
    task_plan_id: Optional[str] = Field(None, description="关联的任务计划 ID")
    code_context_id: Optional[str] = Field(None, description="关联的代码上下文 ID")
    requirements: str = Field(default="", description="额外需求描述")


class CodePlanResponse(BaseModel):
    """代码规划响应"""
    id: str
    workspace_id: str
    task_plan_id: Optional[str] = None
    code_context_id: Optional[str] = None
    title: str
    description: Optional[str] = None
    file_suggestions: List[FileSuggestion] = []
    implementation_steps: List[ImplementationStep] = []
    claude_code_prompt: Optional[str] = None
    cursor_prompt: Optional[str] = None
    model_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CodePlanListResponse(BaseModel):
    """代码规划列表响应"""
    plans: List[CodePlanResponse]
    total: int
