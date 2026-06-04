"""
PaperNote Schema

定义 PaperNote 的输入输出结构。
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class FieldNote(BaseModel):
    """字段级笔记"""
    summary: str = Field(..., description="总结")
    evidence_chunk_ids: List[str] = Field(default_factory=list, description="证据 chunk ID 列表")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="置信度")


class PaperNoteResponse(BaseModel):
    """论文笔记响应"""
    id: str = Field(..., description="笔记 ID")
    paper_id: str = Field(..., description="论文 ID")
    workspace_id: str = Field(..., description="工作区 ID")

    problem: Optional[FieldNote] = Field(None, description="解决问题")
    method: Optional[FieldNote] = Field(None, description="核心方法")
    contribution: Optional[FieldNote] = Field(None, description="主要贡献")
    experiment: Optional[FieldNote] = Field(None, description="实验设置")
    results: Optional[FieldNote] = Field(None, description="主要结果")
    limitations: Optional[FieldNote] = Field(None, description="局限性")
    relevance: Optional[FieldNote] = Field(None, description="与工作区相关性")

    overall_summary: Optional[str] = Field(None, description="整体总结")
    read_priority: str = Field(default="medium", description="阅读优先级")

    source_chunk_ids: List[str] = Field(default_factory=list, description="来源 chunk ID 列表")
    model_name: Optional[str] = Field(None, description="使用的模型")
    prompt_version: Optional[str] = Field(None, description="Prompt 版本")
    status: str = Field(default="pending", description="状态")
    error_message: Optional[str] = Field(None, description="错误信息")

    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    generated_at: Optional[datetime] = Field(None, description="生成时间")

    class Config:
        from_attributes = True


class PaperNoteGenerateRequest(BaseModel):
    """生成笔记请求"""
    regenerate: bool = Field(default=False, description="是否重新生成")
    workspace_goal: Optional[str] = Field(None, description="工作区目标")


class PaperNoteUpdateRequest(BaseModel):
    """更新笔记请求"""
    problem: Optional[FieldNote] = Field(None, description="解决问题")
    method: Optional[FieldNote] = Field(None, description="核心方法")
    contribution: Optional[FieldNote] = Field(None, description="主要贡献")
    experiment: Optional[FieldNote] = Field(None, description="实验设置")
    results: Optional[FieldNote] = Field(None, description="主要结果")
    limitations: Optional[FieldNote] = Field(None, description="局限性")
    relevance: Optional[FieldNote] = Field(None, description="与工作区相关性")
    overall_summary: Optional[str] = Field(None, description="整体总结")
    read_priority: Optional[str] = Field(None, description="阅读优先级")


class PaperNoteGenerateResponse(BaseModel):
    """生成笔记响应"""
    success: bool = Field(..., description="是否成功")
    paper_id: str = Field(..., description="论文 ID")
    note: Optional[PaperNoteResponse] = Field(None, description="笔记")
    tool_called: List[str] = Field(default_factory=list, description="调用的工具")
    error_type: Optional[str] = Field(None, description="错误类型")
    message: Optional[str] = Field(None, description="消息")
