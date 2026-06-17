"""
Knowledge QA Schema

定义知识问答请求和响应的 Pydantic 模型。
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class KnowledgeQARequest(BaseModel):
    """知识问答请求体"""
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="用户问题"
    )
    source_ids: Optional[List[str]] = Field(
        default=None,
        description="限定知识源 ID 列表"
    )
    top_k: int = Field(
        default=10,
        ge=1,
        le=50,
        description="检索数量"
    )


class KnowledgeQAResponse(BaseModel):
    """知识问答响应"""
    success: bool
    agent_run_id: Optional[str] = None
    question: str
    answer: str
    evidence_pack: Dict[str, Any] = {}
    citation_map: Dict[str, List[str]] = {}
    retrieved_chunks: int = 0
    error: Optional[str] = None
