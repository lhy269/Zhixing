"""
Knowledge Routes

知识源管理 API 路由。
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...schemas.knowledge_ingestion_schema import (
    KnowledgeIngestRequest,
    KnowledgeIngestResponse,
    KnowledgeSourceDetailResponse,
    KnowledgeSourceListResponse,
    KnowledgeChunkListResponse,
)
from ...schemas.knowledge_qa_schema import (
    KnowledgeQARequest,
    KnowledgeQAResponse,
)
from ...services.knowledge_ingestion_service import KnowledgeIngestionService
from ...services.progress_service import ProgressService
from ...tasks.knowledge_tasks import ingest_knowledge_task, reindex_knowledge_task
from ...services.knowledge_qa_service import KnowledgeQAService
from ...core.vector_store_factory import get_vector_store
from ...repositories.knowledge_source_repo import (
    KnowledgeSourceRepository,
    KnowledgeSourceVersionRepository,
)
from ...repositories.knowledge_chunk_repo import KnowledgeChunkRepository

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/workspaces/{workspace_id}/knowledge",
    tags=["knowledge"],
)


@router.post("/sources", response_model=KnowledgeIngestResponse)
def create_knowledge_source(
    workspace_id: str,
    request: KnowledgeIngestRequest,
    sync: bool = Query(default=False, description="true 时同步执行；默认进入 Celery 异步队列"),
    db: Session = Depends(get_db),
):
    """
    创建知识源并触发入库流程。

    默认通过 Celery + Redis 异步执行解析、分块、Embedding 和向量入库；
    传入 sync=true 可保留本地调试/测试的同步行为。
    """
    if not request.file_path and not request.text_content:
        raise HTTPException(
            status_code=400,
            detail="必须提供 file_path 或 text_content 之一"
        )

    if not sync:
        task_id = ProgressService.create_task("knowledge_ingestion", {
            "workspace_id": workspace_id,
            "source_type": request.source_type,
            "title": request.title,
            "origin": request.origin,
        })
        ingest_knowledge_task.delay(
            task_id=task_id,
            workspace_id=workspace_id,
            source_type=request.source_type,
            title=request.title,
            file_path=request.file_path,
            text_content=request.text_content,
            origin=request.origin,
            metadata=request.metadata_json,
        )
        return KnowledgeIngestResponse(
            success=True,
            task_id=task_id,
            chunks_count=0,
            index_status="queued",
        )

    vector_store = get_vector_store()
    service = KnowledgeIngestionService(db, vector_store)

    try:
        task_id = ProgressService.create_task("knowledge_ingestion", {
            "workspace_id": workspace_id,
            "source_type": request.source_type,
            "title": request.title,
            "origin": request.origin,
            "mode": "sync",
        })
        result = service.ingest(
            workspace_id=workspace_id,
            source_type=request.source_type,
            title=request.title,
            file_path=request.file_path,
            text_content=request.text_content,
            origin=request.origin,
            metadata=request.metadata_json,
            task_id=task_id,
        )

        return KnowledgeIngestResponse(
            success=result.get("index_status") == "indexed",
            source_id=result.get("source_id"),
            version_id=result.get("version_id"),
            task_id=result.get("task_id"),
            chunks_count=result.get("chunks_count", 0),
            index_status=result.get("index_status", "failed"),
            error=result.get("error"),
        )
    except Exception as e:
        logger.error(f"入库失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sources", response_model=KnowledgeSourceListResponse)
def list_knowledge_sources(
    workspace_id: str,
    source_type: Optional[str] = Query(default=None, description="按类型过滤"),
    status: Optional[str] = Query(default=None, description="按状态过滤"),
    db: Session = Depends(get_db),
):
    """列出工作区下的知识源。"""
    repo = KnowledgeSourceRepository(db)

    sources = repo.get_by_workspace(
        workspace_id=workspace_id,
        source_type=source_type,
        status=status,
    )

    items = []
    for source in sources:
        items.append({
            "id": source.id,
            "workspace_id": source.workspace_id,
            "type": source.type,
            "title": source.title,
            "origin": source.origin,
            "current_version_id": source.current_version_id,
            "status": source.status,
            "metadata_json": source.metadata_json or {},
            "created_at": str(source.created_at) if source.created_at else None,
            "updated_at": str(source.updated_at) if source.updated_at else None,
        })

    return KnowledgeSourceListResponse(total=len(items), items=items)


@router.get("/sources/{source_id}")
def get_knowledge_source(
    workspace_id: str,
    source_id: str,
    db: Session = Depends(get_db),
):
    """获取知识源详情（含版本列表）。"""
    source_repo = KnowledgeSourceRepository(db)
    version_repo = KnowledgeSourceVersionRepository(db)

    source = source_repo.get_by_id(source_id)
    if not source:
        raise HTTPException(status_code=404, detail=f"知识源不存在: {source_id}")

    versions = version_repo.get_by_source(source_id)
    versions_data = []
    for v in versions:
        versions_data.append({
            "id": v.id,
            "source_id": v.source_id,
            "file_path": v.file_path,
            "content_hash": v.content_hash,
            "parser_name": v.parser_name,
            "parser_version": v.parser_version,
            "embedding_model": v.embedding_model,
            "index_status": v.index_status,
            "error_message": v.error_message,
            "is_active": v.is_active,
            "created_at": str(v.created_at) if v.created_at else None,
        })

    return {
        "id": source.id,
        "workspace_id": source.workspace_id,
        "type": source.type,
        "title": source.title,
        "origin": source.origin,
        "current_version_id": source.current_version_id,
        "status": source.status,
        "metadata_json": source.metadata_json or {},
        "created_at": str(source.created_at) if source.created_at else None,
        "updated_at": str(source.updated_at) if source.updated_at else None,
        "versions": versions_data,
    }


@router.post("/sources/{source_id}/reindex", response_model=KnowledgeIngestResponse)
def reindex_knowledge_source(
    workspace_id: str,
    source_id: str,
    sync: bool = Query(default=False, description="true 时同步执行；默认进入 Celery 异步队列"),
    db: Session = Depends(get_db),
):
    """重新索引知识源。"""
    if not sync:
        task_id = ProgressService.create_task("knowledge_reindex", {
            "workspace_id": workspace_id,
            "source_id": source_id,
        })
        reindex_knowledge_task.delay(task_id=task_id, source_id=source_id)
        return KnowledgeIngestResponse(
            success=True,
            source_id=source_id,
            task_id=task_id,
            chunks_count=0,
            index_status="queued",
        )

    vector_store = get_vector_store()
    service = KnowledgeIngestionService(db, vector_store)

    try:
        task_id = ProgressService.create_task("knowledge_reindex", {
            "workspace_id": workspace_id,
            "source_id": source_id,
            "mode": "sync",
        })
        result = service.reindex(source_id, task_id=task_id)

        return KnowledgeIngestResponse(
            success=result.get("index_status") == "indexed",
            source_id=result.get("source_id"),
            version_id=result.get("version_id"),
            task_id=result.get("task_id"),
            chunks_count=result.get("chunks_count", 0),
            index_status=result.get("index_status", "failed"),
            error=result.get("error"),
        )
    except Exception as e:
        logger.error(f"重新索引失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sources/{source_id}/versions/{version_id}/chunks")
def get_version_chunks(
    workspace_id: str,
    source_id: str,
    version_id: str,
    db: Session = Depends(get_db),
):
    """获取版本的 chunks。"""
    chunk_repo = KnowledgeChunkRepository(db)

    chunks = chunk_repo.get_by_version(version_id)

    items = []
    for chunk in chunks:
        items.append({
            "id": chunk.id,
            "workspace_id": chunk.workspace_id,
            "source_id": chunk.source_id,
            "version_id": chunk.version_id,
            "chunk_index": chunk.chunk_index,
            "text": chunk.text,
            "section_title": chunk.section_title,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "token_count": chunk.token_count,
            "metadata_json": chunk.metadata_json or {},
            "created_at": str(chunk.created_at) if chunk.created_at else None,
        })

    return {"total": len(items), "items": items}


@router.get("/tasks/{task_id}")
def get_knowledge_task_status(workspace_id: str, task_id: str):
    """查询知识入库/重建索引任务状态。"""
    task = ProgressService.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在或已过期: {task_id}")
    return task


@router.post("/qa", response_model=KnowledgeQAResponse)
def knowledge_qa(
    workspace_id: str,
    request: KnowledgeQARequest,
    db: Session = Depends(get_db),
):
    """
    知识问答。

    基于知识源进行问答，返回带引用的回答。
    """
    vector_store = get_vector_store()
    service = KnowledgeQAService(db, vector_store)

    try:
        result = service.ask(
            workspace_id=workspace_id,
            question=request.question,
            source_ids=request.source_ids,
            top_k=request.top_k,
        )

        return KnowledgeQAResponse(
            success=result.get("success", False),
            agent_run_id=result.get("agent_run_id"),
            question=result.get("question", ""),
            answer=result.get("answer", ""),
            evidence_pack=result.get("evidence_pack", {}),
            citation_map=result.get("citation_map", {}),
            retrieved_chunks=result.get("retrieved_chunks", 0),
            error=result.get("error"),
        )
    except Exception as e:
        logger.error(f"问答失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
