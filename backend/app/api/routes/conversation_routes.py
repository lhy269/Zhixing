"""
Conversation API Routes

对话记录相关的 HTTP 接口。
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...schemas.conversation_turn_schema import (
    ConversationTurnResponse,
    ConversationTurnListResponse,
)
from ...repositories.conversation_turn_repo import ConversationTurnRepository

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=ConversationTurnListResponse)
async def list_conversations(
    workspace_id: Optional[str] = Query(None, description="工作区 ID"),
    paper_id: Optional[str] = Query(None, description="论文 ID"),
    role: Optional[str] = Query(None, description="角色：user/assistant"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    查询对话记录

    - **workspace_id**: 工作区 ID（可选）
    - **paper_id**: 论文 ID（可选）
    - **role**: 角色（可选）
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 50）
    """
    try:
        turn_repo = ConversationTurnRepository(db)

        if paper_id:
            turns = turn_repo.get_by_paper(
                paper_id=paper_id,
                page=page,
                page_size=page_size,
            )
            total = len(turns)  # 简化统计
        else:
            turns = turn_repo.get_by_workspace(
                workspace_id=workspace_id or "default",
                page=page,
                page_size=page_size,
                role=role,
            )
            total = turn_repo.count_by_workspace(
                workspace_id=workspace_id or "default",
                role=role,
            )

        return ConversationTurnListResponse(
            turns=[ConversationTurnResponse.from_orm(turn) for turn in turns],
            total=total,
            page=page,
            page_size=page_size,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list conversations: {str(e)}"
        )


@router.get("/{turn_id}", response_model=ConversationTurnResponse)
async def get_conversation(
    turn_id: str,
    db: Session = Depends(get_db),
):
    """
    获取对话记录详情

    - **turn_id**: 对话记录 ID
    """
    try:
        turn_repo = ConversationTurnRepository(db)
        turn = turn_repo.get_by_id(turn_id)

        if not turn:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation turn not found: {turn_id}"
            )

        return ConversationTurnResponse.from_orm(turn)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get conversation: {str(e)}"
        )


@router.get("/paper/{paper_id}", response_model=ConversationTurnListResponse)
async def get_paper_conversations(
    paper_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取论文的对话记录

    - **paper_id**: 论文 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 50）
    """
    try:
        turn_repo = ConversationTurnRepository(db)
        turns = turn_repo.get_by_paper(
            paper_id=paper_id,
            page=page,
            page_size=page_size,
        )

        return ConversationTurnListResponse(
            turns=[ConversationTurnResponse.from_orm(turn) for turn in turns],
            total=len(turns),
            page=page,
            page_size=page_size,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get paper conversations: {str(e)}"
        )
