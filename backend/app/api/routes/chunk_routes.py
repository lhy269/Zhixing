"""
Chunk API Routes

论文片段相关的 HTTP 接口。
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.paper_index_service import PaperIndexService
from ...services.paper_chunk_service import PaperChunkService
from ...schemas.paper_chunk_schema import (
    PaperChunkListResponse,
    RetrieveRequest,
    RetrieveResponse,
    RetrieveResult,
)
from ...core.exceptions import NotFoundException

router = APIRouter(tags=["chunks"])


@router.post("/api/papers/{paper_id}/index")
def index_paper(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """
    索引论文

    - **paper_id**: 论文 ID

    将论文文本切分为 chunks，向量化并写入 ChromaDB。
    """
    service = PaperIndexService(db)
    try:
        result = service.index_paper(paper_id)
        return result
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.get("/api/papers/{paper_id}/chunks", response_model=PaperChunkListResponse)
def get_paper_chunks(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """
    获取论文的所有 chunks

    - **paper_id**: 论文 ID
    """
    service = PaperChunkService(db)
    try:
        chunks = service.get_paper_chunks(paper_id)
        return PaperChunkListResponse(
            total=len(chunks),
            items=chunks,
        )
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.post("/api/papers/{paper_id}/retrieve", response_model=RetrieveResponse)
def retrieve_chunks(
    paper_id: str,
    request: RetrieveRequest,
    db: Session = Depends(get_db),
):
    """
    检索相关片段

    - **paper_id**: 论文 ID
    - **query**: 查询文本
    - **top_k**: 返回数量（默认 5）
    """
    service = PaperChunkService(db)
    try:
        result = service.retrieve_chunks(
            paper_id=paper_id,
            query=request.query,
            top_k=request.top_k,
        )

        if not result.get("success"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Retrieval failed"),
            )

        # 构建返回结果
        retrieve_results = [
            RetrieveResult(**item)
            for item in result.get("results", [])
        ]

        return RetrieveResponse(
            paper_id=paper_id,
            query=request.query,
            results=retrieve_results,
            tool_called=result.get("tool_called", []),
        )

    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)
