"""
Replay Routes

Agent 运行轨迹回放 API 路由。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...services.replay_service import ReplayService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/workspaces/{workspace_id}/replay",
    tags=["replay"],
)


@router.get("/runs/{run_id}/trace")
def get_run_trace(
    workspace_id: str,
    run_id: str,
    db: Session = Depends(get_db),
):
    """
    获取运行轨迹。

    返回 Agent 运行的完整轨迹，包括步骤、检索追踪和时间线。
    """
    service = ReplayService(db)

    result = service.get_run_trace(run_id)

    if not result.get("run"):
        raise HTTPException(status_code=404, detail=result.get("error", "运行不存在"))

    return result


@router.post("/runs/{run_id_1}/compare/{run_id_2}")
def compare_runs(
    workspace_id: str,
    run_id_1: str,
    run_id_2: str,
    db: Session = Depends(get_db),
):
    """
    对比两次运行。

    返回两次运行的差异对比。
    """
    service = ReplayService(db)

    result = service.compare_runs(run_id_1, run_id_2)

    if result.get("error"):
        raise HTTPException(status_code=404, detail=result["error"])

    return result


@router.get("/runs")
def list_runs(
    workspace_id: str,
    stage: str = Query(default=None, description="按阶段过滤"),
    status: str = Query(default=None, description="按状态过滤"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    列出运行记录。

    返回指定工作区的 Agent 运行记录列表。
    """
    from ...repositories.agent_run_repo import AgentRunRepository

    repo = AgentRunRepository(db)

    runs = repo.get_by_workspace(
        workspace_id=workspace_id,
        page=page,
        page_size=page_size,
        stage=stage,
        status=status,
    )

    total = repo.count_by_workspace(
        workspace_id=workspace_id,
        stage=stage,
        status=status,
    )

    items = []
    for run in runs:
        items.append({
            "id": run.id,
            "workspace_id": run.workspace_id,
            "stage": run.stage,
            "intent": run.intent,
            "input_message": run.input_message,
            "output_response": run.output_response,
            "status": run.status,
            "started_at": str(run.started_at) if run.started_at else None,
            "ended_at": str(run.ended_at) if run.ended_at else None,
            "created_at": str(run.created_at) if run.created_at else None,
        })

    return {
        "total": total,
        "items": items,
        "page": page,
        "page_size": page_size,
    }
