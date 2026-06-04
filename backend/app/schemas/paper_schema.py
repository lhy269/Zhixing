"""
Paper Pydantic Schema

定义 Paper 的输入输出结构。
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PaperCreate(BaseModel):
    """保存论文元数据请求"""
    title: str = Field(..., min_length=1, max_length=500, description="论文标题")
    authors: List[str] = Field(default_factory=list, description="作者列表")
    published_date: Optional[str] = Field(None, description="发布日期")
    source: Optional[str] = Field(None, description="来源: local_pdf/arxiv/semantic_scholar/crossref")
    abstract: Optional[str] = Field(None, description="摘要")
    url: Optional[str] = Field(None, description="论文链接")
    pdf_path: Optional[str] = Field(None, description="本地 PDF 路径")
    doi: Optional[str] = Field(None, description="DOI")
    citation_count: int = Field(0, description="引用数量")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    is_selected: bool = Field(False, description="是否标记为重点文献")
    relevance: Optional[str] = Field(None, description="与当前工作区的相关性说明")


class PaperUpdate(BaseModel):
    """更新论文请求"""
    title: Optional[str] = Field(None, min_length=1, max_length=500, description="论文标题")
    authors: Optional[List[str]] = Field(None, description="作者列表")
    published_date: Optional[str] = Field(None, description="发布日期")
    source: Optional[str] = Field(None, description="来源")
    abstract: Optional[str] = Field(None, description="摘要")
    url: Optional[str] = Field(None, description="论文链接")
    pdf_path: Optional[str] = Field(None, description="本地 PDF 路径")
    doi: Optional[str] = Field(None, description="DOI")
    citation_count: Optional[int] = Field(None, description="引用数量")
    tags: Optional[List[str]] = Field(None, description="标签列表")
    is_selected: Optional[bool] = Field(None, description="是否标记为重点文献")
    relevance: Optional[str] = Field(None, description="与当前工作区的相关性说明")


class PaperResponse(BaseModel):
    """论文响应"""
    id: str = Field(..., description="论文 ID")
    workspace_id: str = Field(..., description="工作区 ID")
    title: str = Field(..., description="论文标题")
    authors: List[str] = Field(default_factory=list, description="作者列表")
    published_date: Optional[str] = Field(None, description="发布日期")
    source: Optional[str] = Field(None, description="来源")
    abstract: Optional[str] = Field(None, description="摘要")
    url: Optional[str] = Field(None, description="论文链接")
    pdf_path: Optional[str] = Field(None, description="本地 PDF 路径")
    doi: Optional[str] = Field(None, description="DOI")
    citation_count: int = Field(0, description="引用数量")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    is_selected: bool = Field(False, description="是否标记为重点文献")
    relevance: Optional[str] = Field(None, description="与当前工作区的相关性说明")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


class PaperListResponse(BaseModel):
    """论文列表响应"""
    total: int = Field(..., description="总数")
    items: List[PaperResponse] = Field(..., description="论文列表")


class PaperUploadResponse(PaperResponse):
    """论文上传响应（包含工具调用信息）"""
    tool_called: List[str] = Field(default_factory=list, description="调用的工具列表")
    tool_results: List[Dict[str, Any]] = Field(default_factory=list, description="工具执行结果")


class PaperSearchRequest(BaseModel):
    """论文搜索请求"""
    query: str = Field(..., min_length=1, max_length=500, description="搜索关键词")
    max_results: int = Field(10, ge=1, le=50, description="最大返回数量")
    provider: str = Field(
        "openalex",
        description="搜索源: openalex / arxiv / crossref / semantic_scholar",
    )


class PaperSearchResult(BaseModel):
    """单篇搜索结果"""
    title: str = Field(..., description="论文标题")
    authors: List[str] = Field(default_factory=list, description="作者列表")
    abstract: Optional[str] = Field(None, description="摘要")
    doi: Optional[str] = Field(None, description="DOI")
    url: Optional[str] = Field(None, description="论文链接")
    pdf_url: Optional[str] = Field(None, description="PDF 链接")
    published_date: Optional[str] = Field(None, description="发布日期")
    source: Optional[str] = Field(None, description="来源")
    citation_count: Optional[int] = Field(None, description="引用数量")
    open_access: Optional[bool] = Field(None, description="是否开放获取")
    tags: List[str] = Field(default_factory=list, description="标签/概念")
    provider: str = Field(..., description="搜索源")
    external_ids: Dict[str, str] = Field(default_factory=dict, description="外部ID")


class PaperSearchResponse(BaseModel):
    """论文搜索响应"""
    total: int = Field(..., description="返回数量")
    provider: str = Field(..., description="搜索源")
    papers: List[PaperSearchResult] = Field(..., description="论文列表")
    tool_called: List[str] = Field(default_factory=list, description="调用的工具列表")
