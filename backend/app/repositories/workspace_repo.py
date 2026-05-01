"""
Workspace Repository

封装 Workspace 的数据库读写操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.workspace import Workspace
from ..schemas.workspace_schema import WorkspaceCreate, WorkspaceUpdate


class WorkspaceRepository:
    """工作区仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: WorkspaceCreate, workspace_id: str) -> Workspace:
        """
        创建工作区

        Args:
            data: 工作区数据
            workspace_id: 工作区 ID

        Returns:
            Workspace: 创建的工作区
        """
        workspace = Workspace(
            id=workspace_id,
            name=data.name,
            description=data.description,
            goal=data.goal,
            current_progress=data.current_progress,
            constraints=data.constraints,
            next_plan=data.next_plan,
        )
        self.db.add(workspace)
        self.db.commit()
        self.db.refresh(workspace)
        return workspace

    def get_by_id(self, workspace_id: str) -> Optional[Workspace]:
        """
        根据 ID 查询工作区

        Args:
            workspace_id: 工作区 ID

        Returns:
            Optional[Workspace]: 工作区或 None
        """
        return self.db.query(Workspace).filter(Workspace.id == workspace_id).first()

    def get_list(self, skip: int = 0, limit: int = 100) -> List[Workspace]:
        """
        查询工作区列表

        Args:
            skip: 跳过数量
            limit: 限制数量

        Returns:
            List[Workspace]: 工作区列表
        """
        return self.db.query(Workspace).order_by(Workspace.created_at.desc()).offset(skip).limit(limit).all()

    def count(self) -> int:
        """
        统计工作区总数

        Returns:
            int: 工作区总数
        """
        return self.db.query(Workspace).count()

    def update(self, workspace: Workspace, data: WorkspaceUpdate) -> Workspace:
        """
        更新工作区

        Args:
            workspace: 工作区对象
            data: 更新数据

        Returns:
            Workspace: 更新后的工作区
        """
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(workspace, key, value)
        self.db.commit()
        self.db.refresh(workspace)
        return workspace

    def delete(self, workspace: Workspace) -> None:
        """
        删除工作区

        Args:
            workspace: 工作区对象
        """
        self.db.delete(workspace)
        self.db.commit()
