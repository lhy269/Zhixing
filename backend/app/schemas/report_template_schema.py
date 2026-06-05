"""
ReportTemplate Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class HeadingItem(BaseModel):
    """标题项"""
    level: int  # 1=一级标题, 2=二级标题
    text: str
    children: List["HeadingItem"] = []


class ReportTemplateResponse(BaseModel):
    """汇报模板响应"""
    id: str
    workspace_id: str
    name: str
    file_path: str
    headings: List[HeadingItem] = []
    created_at: datetime

    class Config:
        from_attributes = True


class ReportTemplateListResponse(BaseModel):
    """汇报模板列表响应"""
    templates: List[ReportTemplateResponse]
    total: int
