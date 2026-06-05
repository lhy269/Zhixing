"""
CodePlan API Routes

代码规划相关的 HTTP 接口。
"""

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.code_plan_service import CodePlanService
from ...schemas.code_plan_schema import (
    CodePlanCreateRequest,
    CodePlanResponse,
    CodePlanListResponse,
)
from ...models.agent_run import AgentRun
from ...repositories.agent_run_repo import AgentRunRepository

router = APIRouter(prefix="/api/workspaces", tags=["code-plan"])


@router.post("/{workspace_id}/code-plan", response_model=CodePlanResponse)
async def create_code_plan(
    workspace_id: str,
    request: CodePlanCreateRequest,
    db: Session = Depends(get_db),
):
    """
    生成代码规划

    - **workspace_id**: 工作区 ID
    - **task_plan_id**: 任务计划 ID（可选）
    - **code_context_id**: 代码上下文 ID（可选）
    - **requirements**: 额外需求描述
    """
    agent_run_id = None

    try:
        # 1. 创建 AgentRun 记录
        agent_run_repo = AgentRunRepository(db)
        agent_run = AgentRun(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            stage="planning",
            input_message="代码规划",
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        agent_run_id = agent_run.id
        db.commit()

        # 2. 执行代码规划
        plan_service = CodePlanService(db)
        result = plan_service.plan(
            workspace_id=workspace_id,
            task_plan_id=request.task_plan_id,
            code_context_id=request.code_context_id,
            requirements=request.requirements,
        )

        # 3. 更新 AgentRun 记录
        if result["success"]:
            agent_run_repo.complete(
                agent_run_id,
                output_response=f"代码规划完成: {result['title']}",
                tool_called=["code_planning"],
                reasoning_summary=f"生成了 {len(result['file_suggestions'])} 个文件建议",
            )
        else:
            agent_run_repo.fail(agent_run_id, result.get("error", "Unknown error"))

        db.commit()

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        return CodePlanResponse(**result)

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
            detail=f"Code planning failed: {str(e)}"
        )


@router.get("/{workspace_id}/code-plan", response_model=CodePlanListResponse)
async def list_code_plans(
    workspace_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取工作区的代码规划列表

    - **workspace_id**: 工作区 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        plan_service = CodePlanService(db)
        result = plan_service.get_plans(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        return CodePlanListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list code plans: {str(e)}"
        )


@router.get("/{workspace_id}/code-plan/{plan_id}", response_model=CodePlanResponse)
async def get_code_plan(
    workspace_id: str,
    plan_id: str,
    db: Session = Depends(get_db),
):
    """
    获取代码规划详情

    - **workspace_id**: 工作区 ID
    - **plan_id**: 代码规划 ID
    """
    try:
        plan_service = CodePlanService(db)
        result = plan_service.get_plan_by_id(plan_id)

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"],
            )

        return CodePlanResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get code plan: {str(e)}"
        )
