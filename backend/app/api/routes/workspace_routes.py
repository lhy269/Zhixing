"""
Workspace API Routes

HTTP 接口，只处理请求和响应。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ...db.session import get_db
from ...services.workspace_service import WorkspaceService
from ...schemas.workspace_schema import (
    WorkspaceCreate,
    WorkspaceUpdate,
    WorkspaceResponse,
    WorkspaceListResponse,
)
from ...core.exceptions import NotFoundException

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
def create_workspace(
    data: WorkspaceCreate,
    db: Session = Depends(get_db),
):
    """
    创建工作区

    - **name**: 工作区名称（必填）
    - **description**: 工作区描述
    - **goal**: 当前项目目标
    - **current_progress**: 已完成事项列表
    - **constraints**: 限制条件列表
    - **next_plan**: 下一步计划列表
    """
    service = WorkspaceService(db)
    return service.create_workspace(data)


@router.get("", response_model=WorkspaceListResponse)
def list_workspaces(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    查询工作区列表

    - **skip**: 跳过数量
    - **limit**: 限制数量
    """
    service = WorkspaceService(db)
    return service.list_workspaces(skip, limit)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    """
    查询工作区详情

    - **workspace_id**: 工作区 ID
    """
    service = WorkspaceService(db)
    try:
        return service.get_workspace(workspace_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
def update_workspace(
    workspace_id: str,
    data: WorkspaceUpdate,
    db: Session = Depends(get_db),
):
    """
    更新工作区

    - **workspace_id**: 工作区 ID
    - **name**: 工作区名称
    - **description**: 工作区描述
    - **goal**: 当前项目目标
    - **current_progress**: 已完成事项列表
    - **constraints**: 限制条件列表
    - **next_plan**: 下一步计划列表
    """
    service = WorkspaceService(db)
    try:
        return service.update_workspace(workspace_id, data)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: str,
    db: Session = Depends(get_db),
):
    """
    删除工作区

    - **workspace_id**: 工作区 ID
    """
    service = WorkspaceService(db)
    try:
        service.delete_workspace(workspace_id)
    except NotFoundException as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=e.message)
