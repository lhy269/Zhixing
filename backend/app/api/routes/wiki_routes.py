"""
Wiki Routes

Wiki 页面管理 API 路由。
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...services.wiki_extraction_service import WikiExtractionService
from ...services.wiki_retrieval_service import WikiRetrievalService
from ...core.vector_store_factory import get_vector_store

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/workspaces/{workspace_id}/wiki",
    tags=["wiki"],
)


@router.post("/extract")
def extract_wiki(
    workspace_id: str,
    page_type: str = Query(..., description="页面类型：risk_register/decision_log/action_items/glossary/insights"),
    page_title: str = Query(..., description="页面标题"),
    source_ids: Optional[str] = Query(default=None, description="限定知识源 ID，逗号分隔"),
    top_k: int = Query(default=20, ge=1, le=100, description="检索数量"),
    db: Session = Depends(get_db),
):
    """
    从知识源提取结构化信息并更新 Wiki 页面。
    """
    vector_store = get_vector_store()
    service = WikiExtractionService(db, vector_store)

    # 解析 source_ids
    source_id_list = None
    if source_ids:
        source_id_list = [s.strip() for s in source_ids.split(",") if s.strip()]

    try:
        result = service.extract_and_update(
            workspace_id=workspace_id,
            page_type=page_type,
            page_title=page_title,
            source_ids=source_id_list,
            top_k=top_k,
        )

        page = result.get("page")
        items = result.get("items", [])

        return {
            "success": page is not None,
            "page_id": page.id if page else None,
            "page_type": page_type,
            "items_count": len(items),
            "error": result.get("error"),
        }
    except Exception as e:
        logger.error(f"Wiki 提取失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pages")
def list_wiki_pages(
    workspace_id: str,
    page_type: Optional[str] = Query(default=None, description="按页面类型过滤"),
    db: Session = Depends(get_db),
):
    """列出 Wiki 页面。"""
    service = WikiRetrievalService(db)

    result = service.search(
        workspace_id=workspace_id,
        page_type=page_type,
    )

    return {
        "total": len(result["pages"]),
        "items": result["pages"],
    }


@router.get("/pages/{page_id}")
def get_wiki_page(
    workspace_id: str,
    page_id: str,
    db: Session = Depends(get_db),
):
    """获取 Wiki 页面详情。"""
    service = WikiRetrievalService(db)

    page = service.get_page_detail(page_id)
    if not page:
        raise HTTPException(status_code=404, detail=f"Wiki 页面不存在: {page_id}")

    return page


@router.get("/search")
def search_wiki(
    workspace_id: str,
    query: Optional[str] = Query(default=None, description="搜索关键词"),
    page_type: Optional[str] = Query(default=None, description="页面类型过滤"),
    item_type: Optional[str] = Query(default=None, description="条目类型过滤"),
    db: Session = Depends(get_db),
):
    """搜索 Wiki 条目。"""
    service = WikiRetrievalService(db)

    result = service.search(
        workspace_id=workspace_id,
        query=query,
        page_type=page_type,
        item_type=item_type,
    )

    return {
        "total": result["total"],
        "items": result["items"],
    }


@router.get("/items/by-chunk/{chunk_id}")
def find_items_by_chunk(
    workspace_id: str,
    chunk_id: str,
    db: Session = Depends(get_db),
):
    """查找引用了指定 chunk 的 Wiki 条目。"""
    service = WikiRetrievalService(db)

    items = service.find_items_by_chunk_id(workspace_id, chunk_id)

    return {
        "total": len(items),
        "items": items,
    }
