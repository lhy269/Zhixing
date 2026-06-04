"""
PaperChunk Schema

定义 PaperChunk 的输入输出结构。
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class PaperChunkResponse(BaseModel):
    """论文片段响应"""
    id: str = Field(..., description="片段 ID")
    paper_id: str = Field(..., description="论文 ID")
    workspace_id: str = Field(..., description="工作区 ID")
    chunk_index: int = Field(..., description="片段序号")
    section_title: Optional[str] = Field(None, description="章节标题")
    page_start: Optional[int] = Field(None, description="起始页码")
    page_end: Optional[int] = Field(None, description="结束页码")
    text: str = Field(..., description="片段文本")
    token_count: Optional[int] = Field(None, description="token 数量")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class PaperChunkListResponse(BaseModel):
    """论文片段列表响应"""
    total: int = Field(..., description="总数")
    items: List[PaperChunkResponse] = Field(..., description="片段列表")


class RetrieveRequest(BaseModel):
    """检索请求"""
    query: str = Field(..., min_length=1, max_length=1000, description="查询文本")
    top_k: int = Field(default=5, ge=1, le=20, description="返回数量")


class RetrieveResult(BaseModel):
    """检索结果"""
    chunk_id: str = Field(..., description="片段 ID")
    text: str = Field(..., description="片段文本")
    page_start: Optional[int] = Field(None, description="起始页码")
    page_end: Optional[int] = Field(None, description="结束页码")
    section_title: Optional[str] = Field(None, description="章节标题")
    score: float = Field(..., description="相似度分数")


class RetrieveResponse(BaseModel):
    """检索响应"""
    paper_id: str = Field(..., description="论文 ID")
    query: str = Field(..., description="查询文本")
    results: List[RetrieveResult] = Field(..., description="检索结果")
    tool_called: List[str] = Field(default_factory=list, description="调用的工具")
