"""
CodePlan Repository

代码规划数据库操作。
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from ..models.code_plan import CodePlan


class CodePlanRepository:
    """代码规划仓库"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, plan: CodePlan) -> CodePlan:
        """创建代码规划"""
        self.db.add(plan)
        self.db.flush()
        return plan

    def get_by_id(self, plan_id: str) -> Optional[CodePlan]:
        """根据 ID 获取代码规划"""
        return self.db.query(CodePlan).filter(CodePlan.id == plan_id).first()

    def get_by_workspace(
        self,
        workspace_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[CodePlan]:
        """获取工作区的代码规划"""
        return (
            self.db.query(CodePlan)
            .filter(CodePlan.workspace_id == workspace_id)
            .order_by(CodePlan.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

    def get_latest_by_workspace(self, workspace_id: str) -> Optional[CodePlan]:
        """获取工作区最新的代码规划"""
        return (
            self.db.query(CodePlan)
            .filter(CodePlan.workspace_id == workspace_id)
            .order_by(CodePlan.created_at.desc())
            .first()
        )

    def count_by_workspace(self, workspace_id: str) -> int:
        """统计工作区的代码规划数"""
        return self.db.query(CodePlan).filter(
            CodePlan.workspace_id == workspace_id
        ).count()
