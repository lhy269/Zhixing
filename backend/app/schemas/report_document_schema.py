"""
ReportDocument Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class SectionContent(BaseModel):
    """章节内容"""
    heading: str
    content: str


class ReportDocumentCreateRequest(BaseModel):
    """汇报文档创建请求"""
    template_id: Optional[str] = Field(None, description="模板 ID")
    title: str = Field(default="项目汇报", description="文档标题")
    requirements: str = Field(default="", description="额外需求")
    work_summary: str = Field(default="", description="用户补充的本阶段工作说明")
    use_writing_style: bool = Field(default=True, description="是否使用写作风格画像")


class ReportDocumentResponse(BaseModel):
    """汇报文档响应"""
    id: str
    workspace_id: str
    template_id: Optional[str] = None
    title: str
    content: List[SectionContent] = []
    file_path: Optional[str] = None
    model_name: Optional[str] = None
    paper_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class ReportDocumentListResponse(BaseModel):
    """汇报文档列表响应"""
    documents: List[ReportDocumentResponse]
    total: int
