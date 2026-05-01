"""
Workspace Service

业务逻辑编排，调用 repository 完成业务。
"""

import uuid
from typing import List, Optional
from sqlalchemy.orm import Session
from ..repositories.workspace_repo import WorkspaceRepository
from ..schemas.workspace_schema import (
    WorkspaceCreate,
    WorkspaceUpdate,
    WorkspaceResponse,
    WorkspaceListResponse,
)
from ..core.exceptions import NotFoundException


class WorkspaceService:
    """工作区服务"""

    def __init__(self, db: Session):
        self.repo = WorkspaceRepository(db)

    def create_workspace(self, data: WorkspaceCreate) -> WorkspaceResponse:
        """
        创建工作区

        Args:
            data: 工作区数据

        Returns:
            WorkspaceResponse: 创建的工作区
        """
        workspace_id = str(uuid.uuid4())
        workspace = self.repo.create(data, workspace_id)
        return WorkspaceResponse.model_validate(workspace)

    def get_workspace(self, workspace_id: str) -> WorkspaceResponse:
        """
        查询工作区详情

        Args:
            workspace_id: 工作区 ID

        Returns:
            WorkspaceResponse: 工作区详情

        Raises:
            NotFoundException: 工作区不存在
        """
        workspace = self.repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundException("Workspace", workspace_id)
        return WorkspaceResponse.model_validate(workspace)

    def list_workspaces(self, skip: int = 0, limit: int = 100) -> WorkspaceListResponse:
        """
        查询工作区列表

        Args:
            skip: 跳过数量
            limit: 限制数量

        Returns:
            WorkspaceListResponse: 工作区列表
        """
        workspaces = self.repo.get_list(skip, limit)
        total = self.repo.count()
        return WorkspaceListResponse(
            total=total,
            items=[WorkspaceResponse.model_validate(w) for w in workspaces],
        )

    def update_workspace(self, workspace_id: str, data: WorkspaceUpdate) -> WorkspaceResponse:
        """
        更新工作区

        Args:
            workspace_id: 工作区 ID
            data: 更新数据

        Returns:
            WorkspaceResponse: 更新后的工作区

        Raises:
            NotFoundException: 工作区不存在
        """
        workspace = self.repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundException("Workspace", workspace_id)
        updated = self.repo.update(workspace, data)
        return WorkspaceResponse.model_validate(updated)

    def delete_workspace(self, workspace_id: str) -> None:
        """
        删除工作区

        Args:
            workspace_id: 工作区 ID

        Raises:
            NotFoundException: 工作区不存在
        """
        workspace = self.repo.get_by_id(workspace_id)
        if not workspace:
            raise NotFoundException("Workspace", workspace_id)
        self.repo.delete(workspace)
