"""
ProjectAlignment API Routes

项目状态对齐相关的 HTTP 接口。
"""

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.project_alignment_service import ProjectAlignmentService
from ...schemas.project_alignment_schema import (
    ProjectAlignmentResponse,
    ProjectAlignmentListResponse,
)
from ...models.agent_run import AgentRun
from ...repositories.agent_run_repo import AgentRunRepository

router = APIRouter(prefix="/api/workspaces", tags=["alignment"])


@router.post("/{workspace_id}/alignment", response_model=ProjectAlignmentResponse)
async def create_alignment(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    """
    执行项目状态对齐

    - **workspace_id**: 工作区 ID
    """
    agent_run_id = None

    try:
        # 1. 创建 AgentRun 记录
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            stage="planning",
            input_message="项目状态对齐",
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        agent_run_id = agent_run.id
        db.commit()

        # 2. 执行项目状态对齐
        alignment_service = ProjectAlignmentService(db)
        result = alignment_service.align(workspace_id)

        # 3. 更新 AgentRun 记录
        if result["success"]:
            agent_run_repo.complete(
                agent_run_id,
                output_response=result["overall_summary"],
                tool_called=["project_alignment"],
                reasoning_summary=f"分析了 {result['paper_count']} 篇论文",
            )
        else:
            agent_run_repo.fail(agent_run_id, result.get("error", "Unknown error"))

        db.commit()

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            }

        return ProjectAlignmentResponse(**result)

    except HTTPException:
        if agent_run_id:
            agent_run_repo.fail(agent_run_id, "HTTP Exception")
            db.commit()
        raise
    except Exception as e:
        if agent_run_id:
            agent_run_repo.fail(agent_run_id, str(e))
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Project alignment failed: {str(e)}"
        )


@router.get("/{workspace_id}/alignment", response_model=ProjectAlignmentListResponse)
async def list_alignments(
    workspace_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取工作区的对齐记录

    - **workspace_id**: 工作区 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        alignment_service = ProjectAlignmentService(db)
        result = alignment_service.get_alignments(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        return ProjectAlignmentListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list alignments: {str(e)}"
        )


@router.get("/{workspace_id}/alignment/{alignment_id}", response_model=ProjectAlignmentResponse)
async def get_alignment(
    workspace_id: str,
    alignment_id: str,
    db: Session = Depends(get_db),
):
    """
    获取对齐记录详情

    - **workspace_id**: 工作区 ID
    - **alignment_id**: 对齐记录 ID
    """
    try:
        alignment_service = ProjectAlignmentService(db)
        result = alignment_service.get_alignment_by_id(alignment_id)

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"],
            )

        return ProjectAlignmentResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get alignment: {str(e)}"
        )
