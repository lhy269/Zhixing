"""
Workflow API Routes

工作流会话相关的 HTTP 接口。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...schemas.workflow_session_schema import (
    WorkflowSessionResponse,
    WorkflowSessionUpdateRequest,
    PaperActionRequest,
)
from ...repositories.workflow_session_repo import WorkflowSessionRepository

router = APIRouter(prefix="/api/workflow", tags=["workflow"])


@router.get("/{workspace_id}", response_model=WorkflowSessionResponse)
async def get_workflow_session(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    """
    获取工作区的会话状态

    - **workspace_id**: 工作区 ID
    """
    try:
        repo = WorkflowSessionRepository(db)
        session = repo.get_or_create(workspace_id)
        db.commit()

        return WorkflowSessionResponse.from_orm(session)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get workflow session: {str(e)}"
        )


@router.put("/{workspace_id}", response_model=WorkflowSessionResponse)
async def update_workflow_session(
    workspace_id: str,
    request: WorkflowSessionUpdateRequest,
    db: Session = Depends(get_db),
):
    """
    更新工作区的会话状态

    - **workspace_id**: 工作区 ID
    - **current_stage**: 当前阶段（可选）
    - **last_user_intent**: 最近用户意图（可选）
    - **temporary_context**: 临时上下文（可选）
    """
    try:
        repo = WorkflowSessionRepository(db)
        session = repo.get_or_create(workspace_id)

        # 更新字段
        update_data = request.dict(exclude_unset=True)
        if update_data:
            repo.update(session.id, **update_data)

        db.commit()

        return WorkflowSessionResponse.from_orm(session)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update workflow session: {str(e)}"
        )


@router.post("/{workspace_id}/papers", response_model=WorkflowSessionResponse)
async def add_paper_to_session(
    workspace_id: str,
    request: PaperActionRequest,
    db: Session = Depends(get_db),
):
    """
    添加选中的论文

    - **workspace_id**: 工作区 ID
    - **paper_id**: 论文 ID
    """
    try:
        repo = WorkflowSessionRepository(db)
        session = repo.get_or_create(workspace_id)
        repo.add_paper(session.id, request.paper_id)
        db.commit()

        return WorkflowSessionResponse.from_orm(session)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add paper: {str(e)}"
        )


@router.delete("/{workspace_id}/papers/{paper_id}", response_model=WorkflowSessionResponse)
async def remove_paper_from_session(
    workspace_id: str,
    paper_id: str,
    db: Session = Depends(get_db),
):
    """
    移除选中的论文

    - **workspace_id**: 工作区 ID
    - **paper_id**: 论文 ID
    """
    try:
        repo = WorkflowSessionRepository(db)
        session = repo.get_or_create(workspace_id)
        repo.remove_paper(session.id, paper_id)
        db.commit()

        return WorkflowSessionResponse.from_orm(session)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to remove paper: {str(e)}"
        )
