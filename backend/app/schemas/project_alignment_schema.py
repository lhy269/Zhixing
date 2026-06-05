"""
ProjectAlignment Pydantic Schema
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class AlignmentItem(BaseModel):
    """对齐项"""
    title: str
    description: str
    source_papers: List[str] = []


class ProjectAlignmentResponse(BaseModel):
    """项目状态对齐响应"""
    id: str
    workspace_id: str
    reference_points: List[AlignmentItem] = []
    non_applicable: List[AlignmentItem] = []
    extension_directions: List[AlignmentItem] = []
    risks: List[AlignmentItem] = []
    priorities: List[AlignmentItem] = []
    overall_summary: str
    model_name: Optional[str] = None
    paper_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class ProjectAlignmentListResponse(BaseModel):
    """项目状态对齐列表响应"""
    alignments: List[ProjectAlignmentResponse]
    total: int
