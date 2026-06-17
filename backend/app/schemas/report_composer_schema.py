"""
Report Composer Schema

定义汇报生成请求和响应的 Pydantic 模型。
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class ReportComposeRequest(BaseModel):
    """汇报生成请求体"""
    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="汇报标题"
    )
    report_type: str = Field(
        default="auto",
        description="汇报类型：auto/material/work_notes/fusion"
    )
    source_ids: Optional[List[str]] = Field(
        default=None,
        description="材料知识源 ID 列表"
    )
    work_notes: Optional[str] = Field(
        default=None,
        description="用户工作描述"
    )
    requirements: str = Field(
        default="",
        description="汇报要求"
    )


class ReportComposeResponse(BaseModel):
    """汇报生成响应"""
    success: bool
    agent_run_id: Optional[str] = None
    document_id: Optional[str] = None
    title: str = ""
    content: str = ""
    report_type: str = ""
    citation_map: Dict[str, List[str]] = {}
    evidence_pack: Dict[str, Any] = {}
    work_summary: str = ""
    critic_result: Dict[str, Any] = {}
    document_saved: bool = False
    error: Optional[str] = None
