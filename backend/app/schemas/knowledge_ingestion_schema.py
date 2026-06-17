"""
Knowledge Ingestion Schema

定义入库请求和响应的 Pydantic 模型。
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class KnowledgeIngestRequest(BaseModel):
    """入库请求体"""
    source_type: str = Field(
        ...,
        description="知识源类型：paper/meeting_note/project_doc/policy_doc"
    )
    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="知识源标题"
    )
    file_path: Optional[str] = Field(
        default=None,
        description="服务器端文件路径"
    )
    text_content: Optional[str] = Field(
        default=None,
        description="直接传入文本内容"
    )
    origin: str = Field(
        default="upload",
        description="来源：upload/web/manual"
    )
    metadata_json: Dict[str, Any] = Field(
        default_factory=dict,
        description="额外元数据"
    )


class KnowledgeIngestResponse(BaseModel):
    """入库响应"""
    success: bool
    source_id: Optional[str] = None
    version_id: Optional[str] = None
    task_id: Optional[str] = None
    chunks_count: int = 0
    index_status: str = "pending"
    error: Optional[str] = None


class KnowledgeSourceDetailResponse(BaseModel):
    """知识源详情响应"""
    id: str
    workspace_id: str
    type: str
    title: str
    origin: str
    current_version_id: Optional[str] = None
    status: str
    metadata_json: Dict[str, Any] = {}
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    versions: List[Dict[str, Any]] = []


class KnowledgeSourceListResponse(BaseModel):
    """知识源列表响应"""
    total: int
    items: List[Dict[str, Any]]


class KnowledgeChunkResponse(BaseModel):
    """Chunk 响应"""
    id: str
    workspace_id: str
    source_id: str
    version_id: str
    chunk_index: int
    text: str
    section_title: Optional[str] = None
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    token_count: Optional[int] = None
    metadata_json: Dict[str, Any] = {}
    created_at: Optional[str] = None


class KnowledgeChunkListResponse(BaseModel):
    """Chunk 列表响应"""
    total: int
    items: List[KnowledgeChunkResponse]
