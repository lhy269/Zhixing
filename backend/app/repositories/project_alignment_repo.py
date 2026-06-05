"""
ProjectAlignment Repository

项目状态对齐数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.project_alignment import ProjectAlignment


class ProjectAlignmentRepository:
    """项目状态对齐仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, alignment: ProjectAlignment) -> ProjectAlignment:
        """创建对齐记录"""
        self.db.add(alignment)
        self.db.flush()
        return alignment

    def get_by_id(self, alignment_id: str) -> Optional[ProjectAlignment]:
        """根据 ID 获取对齐记录"""
        return self.db.query(ProjectAlignment).filter(
            ProjectAlignment.id == alignment_id
        ).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[ProjectAlignment]:
        """获取工作区的对齐记录"""
        return (
            self.db.query(ProjectAlignment)
            .filter(ProjectAlignment.workspace_id == workspace_id)
            .order_by(ProjectAlignment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def get_latest_by_workspace(self, workspace_id: str) -> Optional[ProjectAlignment]:
        """获取工作区最新的对齐记录"""
        return (
            self.db.query(ProjectAlignment)
            .filter(ProjectAlignment.workspace_id == workspace_id)
            .order_by(ProjectAlignment.created_at.desc())
            .first()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """统计工作区的对齐记录数"""
        return self.db.query(ProjectAlignment).filter(
            ProjectAlignment.workspace_id == workspace_id
        ).count()
