"""
CodeContext Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class KeyFileInput(BaseModel):
    """关键文件输入"""
    path: str = Field(..., description="文件路径")
    content: str = Field(..., description="文件内容")


class CodeContextCreateRequest(BaseModel):
    """代码上下文创建请求"""
    title: str = Field(..., min_length=1, max_length=200, description="上下文标题")
    directory_tree: str = Field(..., description="目录树")
    key_files: List[KeyFileInput] = Field(default=[], description="关键文件列表")
    description: str = Field(default="", description="用户描述")


class AnalysisResult(BaseModel):
    """分析结果"""
    architecture: str = ""  # 架构分析
    modules: List[Dict[str, str]] = []  # 模块职责
    dependencies: List[str] = []  # 依赖关系
    key_patterns: List[str] = []  # 关键模式
    suggestions: List[str] = []  # 建议


class CodeContextResponse(BaseModel):
    """代码上下文响应"""
    id: str
    workspace_id: str
    title: str
    directory_tree: Optional[str] = None
    key_files: Optional[List[Dict[str, str]]] = None
    description: Optional[str] = None
    analysis_result: Optional[AnalysisResult] = None
    model_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CodeContextListResponse(BaseModel):
    """代码上下文列表响应"""
    contexts: List[CodeContextResponse]
    total: int
