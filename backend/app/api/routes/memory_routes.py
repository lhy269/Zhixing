"""
Memory API Routes

记忆相关的 HTTP 接口。
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.memory_service import MemoryService
from ...schemas.memory_schema import (
    MemoryEventResponse,
    UserMemoryResponse,
    MemoryEventListResponse,
    UserMemoryListResponse,
)

router = APIRouter(prefix="/api/workspaces", tags=["memory"])


@router.post("/{workspace_id}/memory/extract")
async def extract_memory(
    workspace_id: str,
    conversation_limit: int = Query(20, ge=1, le=100, description="处理的对话数量限制"),
    db: Session = Depends(get_db),
):
    """
    从对话和任务中提取记忆

    - **workspace_id**: 工作区 ID
    - **conversation_limit**: 处理的对话数量限制（默认 20）
    """
    try:
        memory_service = MemoryService(db)
        result = memory_service.extract(
            workspace_id=workspace_id,
            conversation_limit=conversation_limit,
        )

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Memory extraction failed: {str(e)}"
        )


@router.get("/{workspace_id}/memory/events", response_model=MemoryEventListResponse)
async def list_memory_events(
    workspace_id: str,
    event_type: Optional[str] = Query(None, description="事件类型：decision/insight/issue/milestone"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取记忆事件列表

    - **workspace_id**: 工作区 ID
    - **event_type**: 事件类型（可选）
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 50）
    """
    try:
        memory_service = MemoryService(db)
        result = memory_service.get_events(
            workspace_id=workspace_id,
            event_type=event_type,
            page=page,
            page_size=page_size,
        )

        return MemoryEventListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list memory events: {str(e)}"
        )


@router.get("/{workspace_id}/memory/user", response_model=UserMemoryListResponse)
async def list_user_memories(
    workspace_id: str,
    memory_type: Optional[str] = Query(None, description="记忆类型：preference/style/habit/expertise"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取用户记忆列表

    - **workspace_id**: 工作区 ID
    - **memory_type**: 记忆类型（可选）
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 50）
    """
    try:
        memory_service = MemoryService(db)
        result = memory_service.get_memories(
            workspace_id=workspace_id,
            memory_type=memory_type,
            page=page,
            page_size=page_size,
        )

        return UserMemoryListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list user memories: {str(e)}"
        )
