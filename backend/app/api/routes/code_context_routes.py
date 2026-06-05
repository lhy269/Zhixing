"""
CodeContext API Routes

代码上下文相关的 HTTP 接口。
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.code_context_service import CodeContextService
from ...schemas.code_context_schema import (
    CodeContextCreateRequest,
    CodeContextResponse,
    CodeContextListResponse,
)
from ...models.agent_run import AgentRun
from ...repositories.agent_run_repo import AgentRunRepository

router = APIRouter(prefix="/api/workspaces", tags=["code-context"])


@router.post("/{workspace_id}/code-context", response_model=CodeContextResponse)
async def create_code_context(
    workspace_id: str,
    request: CodeContextCreateRequest,
    db: Session = Depends(get_db),
):
    """
    分析代码上下文

    - **workspace_id**: 工作区 ID
    - **title**: 上下文标题
    - **directory_tree**: 目录树
    - **key_files**: 关键文件列表
    - **description**: 用户描述
    """
    agent_run_id = None

    try:
        # 1. 创建 AgentRun 记录
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            stage="planning",
            input_message=f"代码上下文分析: {request.title}",
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        agent_run_id = agent_run.id
        db.commit()

        # 2. 执行代码上下文分析
        context_service = CodeContextService(db)
        result = context_service.analyze(
            workspace_id=workspace_id,
            title=request.title,
            directory_tree=request.directory_tree,
            key_files=[f.dict() for f in request.key_files],
            description=request.description,
        )

        # 3. 更新 AgentRun 记录
        if result["success"]:
            agent_run_repo.complete(
                agent_run_id,
                output_response=f"代码上下文分析完成: {request.title}",
                tool_called=["code_context_analysis"],
                reasoning_summary="代码上下文分析完成",
            )
        else:
            agent_run_repo.fail(agent_run_id, result.get("error", "Unknown error"))

        db.commit()

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        return CodeContextResponse(**result)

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
            detail=f"Code context analysis failed: {str(e)}"
        )


@router.get("/{workspace_id}/code-context", response_model=CodeContextListResponse)
async def list_code_contexts(
    workspace_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取工作区的代码上下文列表

    - **workspace_id**: 工作区 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        context_service = CodeContextService(db)
        result = context_service.get_contexts(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        return CodeContextListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list code contexts: {str(e)}"
        )


@router.get("/{workspace_id}/code-context/{context_id}", response_model=CodeContextResponse)
async def get_code_context(
    workspace_id: str,
    context_id: str,
    db: Session = Depends(get_db),
):
    """
    获取代码上下文详情

    - **workspace_id**: 工作区 ID
    - **context_id**: 代码上下文 ID
    """
    try:
        context_service = CodeContextService(db)
        result = context_service.get_context_by_id(context_id)

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"],
            )

        return CodeContextResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get code context: {str(e)}"
        )
