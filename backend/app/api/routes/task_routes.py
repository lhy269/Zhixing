"""
TaskPlan API Routes

任务拆解相关的 HTTP 接口。
"""

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.task_plan_service import TaskPlanService
from ...schemas.task_plan_schema import (
    TaskPlanResponse,
    TaskPlanListResponse,
    TaskItemUpdateRequest,
)
from ...models.agent_run import AgentRun
from ...repositories.agent_run_repo import AgentRunRepository

router = APIRouter(prefix="/api/workspaces", tags=["tasks"])


@router.post("/{workspace_id}/tasks", response_model=TaskPlanResponse)
async def create_task_plan(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    """
    执行任务拆解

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
            input_message="任务拆解",
        )
        agent_run_repo.create(agent_run)
        agent_run_repo.started(agent_run.id)
        agent_run_id = agent_run.id
        db.commit()

        # 2. 执行任务拆解
        task_service = TaskPlanService(db)
        result = task_service.plan(workspace_id)

        # 3. 更新 AgentRun 记录
        if result["success"]:
            agent_run_repo.complete(
                agent_run_id,
                output_response=f"生成了 {len(result['items'])} 个任务",
                tool_called=["task_planning"],
                reasoning_summary=f"任务拆解完成，共 {len(result['items'])} 个任务",
            )
        else:
            agent_run_repo.fail(agent_run_id, result.get("error", "Unknown error"))

        db.commit()

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"],
            )

        return TaskPlanResponse(**result)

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
            detail=f"Task planning failed: {str(e)}"
        )


@router.get("/{workspace_id}/tasks", response_model=TaskPlanListResponse)
async def list_task_plans(
    workspace_id: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取工作区的任务计划列表

    - **workspace_id**: 工作区 ID
    - **page**: 页码（默认 1）
    - **page_size**: 每页数量（默认 20）
    """
    try:
        task_service = TaskPlanService(db)
        result = task_service.get_plans(
            workspace_id=workspace_id,
            page=page,
            page_size=page_size,
        )

        return TaskPlanListResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list task plans: {str(e)}"
        )


@router.get("/{workspace_id}/tasks/{plan_id}", response_model=TaskPlanResponse)
async def get_task_plan(
    workspace_id: str,
    plan_id: str,
    db: Session = Depends(get_db),
):
    """
    获取任务计划详情

    - **workspace_id**: 工作区 ID
    - **plan_id**: 任务计划 ID
    """
    try:
        task_service = TaskPlanService(db)
        result = task_service.get_plan_by_id(plan_id)

        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=result["error"],
            )

        return TaskPlanResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get task plan: {str(e)}"
        )


@router.put("/{workspace_id}/tasks/{plan_id}/items/{item_id}")
async def update_task_item_status(
    workspace_id: str,
    plan_id: str,
    item_id: str,
    request: TaskItemUpdateRequest,
    db: Session = Depends(get_db),
):
    """
    更新任务项状态

    - **workspace_id**: 工作区 ID
    - **plan_id**: 任务计划 ID
    - **item_id**: 任务项 ID
    - **status**: 新状态（pending/in_progress/completed）
    """
    try:
        task_service = TaskPlanService(db)
        result = task_service.update_task_status(
            plan_id=plan_id,
            item_id=item_id,
            status=request.status,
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
            detail=f"Failed to update task item: {str(e)}"
        )
